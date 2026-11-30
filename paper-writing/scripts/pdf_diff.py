"""在新版 PDF 上标注相对旧版的改动，供作者按 PDF 审读修改稿。

用法：
    python pdf_diff.py old.pdf new.pdf out.pdf [--baseline "对照基线说明"] [--top-margin 55]
                       [--stop-phrase "First A. Author received"] [--fig-note "图注片段=说明" ...]

- 正文按词比对：新增、改写为黄底高亮（批注里附原文）；纯删除为浅蓝批注图标与插入符（批注内为删除的原文）。
- 图注、表格等小字按 "Fig. N" / "TABLE N" 分组单独比对；内容相同的一删一增视为版面移动，不算改动。
- 参考文献按条目比对：新增条目整条高亮，删除条目汇总到标题旁（标题已删时取原位置）的批注；引文编号 [n] 归一化，重排不算改动。
- 页眉区域（--top-margin，单位 pt）不参与比对；--stop-phrase 之后的内容（如作者简介）不参与参考文献比对。
- --fig-note 给更换过的图加蓝框与说明（按图注开头片段定位，可重复）。
- 输出文件已存在且含作者手加的批注（标题不是「修改标注」）时，先另存备份并列出这些批注，再覆盖。
- 适用于英文、数字引文编号的期刊稿（如 IEEE 双栏）；中文 PDF 按词块比对，粒度较粗。

需要 PyMuPDF。
"""
import argparse
import datetime
import difflib
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import pymupdf

TITLE = '修改标注'
CIT = re.compile(r'^\[\d+\][\],;:.–\-]*$|^\[\d+\]–\[\d+\][,;:.]*$')
YELLOW, BLUE = (1, 0.93, 0.25), (0.3, 0.55, 1.0)
INFO = (0.72, 0.93, 0.72)
DEL = (0.62, 0.82, 1.0)
REF_HEAD = re.compile(r'^(REFERENCES|References|参考文献)$')
LABEL = re.compile(r'^(Fig\.|TABLE|Table|图|表)$')


def norm(w):
    # 不用兼容归一化或标点白名单：x²、x2、−5、5、.5 必须可区分。
    w = unicodedata.normalize('NFC', w)
    if CIT.fullmatch(w):
        return '[cit]'
    return re.sub(r'\[\d+\]', '[cit]', w).lower()


def span_sizes(page):
    out = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                if s['text'].strip():
                    out.append((pymupdf.Rect(s['bbox']), s['size']))
    return out


def size_of(rect, spans):
    c = (rect.tl + rect.br) / 2
    best = [s for r, s in spans if r.contains(c)]
    return max(best) if best else 10.0


def page_words(doc, top_margin):
    # 某些字体把可见的减号/连字符也映射为软连字符；在行中不能直接丢弃。
    return [[(*w[:4], w[4].replace('\N{SOFT HYPHEN}', '-'), *w[5:])
             for w in page.get_text('words', sort=False) if w[1] > top_margin] for page in doc]


def tokens(doc, pages, spellings):
    """同段相邻行中的连字符有歧义，只按两份文本中实际出现的完整拼写合并。"""
    out = []
    for pno, (page, words) in enumerate(zip(doc, pages)):
        spans = span_sizes(page)
        i = 0
        while i < len(words):
            x0, y0, x1, y1, t, b, l, _ = words[i]
            rects = [pymupdf.Rect(x0, y0, x1, y1)]
            raw = t
            nxt = words[i + 1] if i + 1 < len(words) else None
            if (len(t) > 1 and t[-1] == '-' and t[-2].isalpha() and nxt
                    and nxt[5:8] == (b, l + 1, 0) and nxt[1] > y0 and nxt[4][0].isalpha()
                    and abs(size_of(rects[0], spans) - size_of(pymupdf.Rect(*nxt[:4]), spans)) < 0.5):
                whole, compound = t[:-1] + nxt[4], t + nxt[4]
                if norm(compound) in spellings:
                    raw = compound
                elif len(t) > 2 and nxt[4][0].islower() and norm(whole) in spellings:
                    raw = whole
                if raw != t:
                    rects.append(pymupdf.Rect(*nxt[:4]))
                    i += 1
            n = norm(raw)
            if n:
                out.append((n, raw, pno, rects, size_of(rects[0], spans)))
            i += 1
    return out


def body_size(tok):
    sizes = [round(t[4]) for t in tok]
    return max(set(sizes), key=sizes.count) if sizes else 10


def split_floats(body, small_below):
    """正文中的小字（图注、表格、脚注）按 'Fig. N' / 'TABLE N' 分组单独比对。"""
    main, groups, cur = [], {}, None
    for k, t in enumerate(body):
        small = t[4] < small_below
        nxt = body[k + 1][1] if k + 1 < len(body) else ''
        if small and LABEL.match(t[1]) and re.fullmatch(r'(\d+[.:]?|[IVX]+)', nxt):
            cur = f'{t[1]} {nxt.rstrip(".:")}'
        elif not small:
            cur = None
        if cur and small:
            groups.setdefault(cur, []).append(t)
        else:
            main.append(t)
    return main, groups


def split_refs(tok, stop_phrase):
    """正文 / 参考文献两段；参考文献在 stop_phrase（如作者简介开头）处截止。"""
    heads = [i for i, t in enumerate(tok) if REF_HEAD.match(t[1])]
    if not heads:
        return tok, []
    idx = heads[-1]
    end = len(tok)
    if stop_phrase:
        words = [norm(w).strip('.,;:') for w in stop_phrase.split()]
        for i in range(idx, len(tok) - len(words) + 1):
            if [t[0].strip('.,;:') for t in tok[i:i + len(words)]] == words:
                end = i
                break
    return tok[:idx], tok[idx:end]


def ref_entries(seg):
    ents, cur = [], None
    for t in seg[1:]:
        if re.fullmatch(r'\[\d+\]', t[1]):
            cur = []
            ents.append(cur)
        elif cur is not None:
            cur.append(t)
    return ents


def ref_key(ent):
    return ''.join(t[0] for t in ent)[:70]


def add_highlight(doc, toks, note, color=YELLOW):
    by_page = {}
    for t in toks:
        for r in t[3]:
            by_page.setdefault(t[2], []).append(r)
    for pno, rects in by_page.items():
        rects.sort(key=lambda r: (round(r.y0), r.x0))
        merged = []
        for r in rects:  # 同一行相邻的词合并成一个矩形，减少批注数量
            if merged and abs(merged[-1].y0 - r.y0) < 2 and 0 <= r.x0 - merged[-1].x1 < 8:
                merged[-1] |= r
            else:
                merged.append(pymupdf.Rect(r))
        page = doc[pno]  # 保持页面对象存活，批注才绑定在页面上
        a = page.add_highlight_annot(merged)
        a.set_colors(stroke=color)
        a.set_info(content=note, title=TITLE)
        a.update()


def add_note(doc, pno, point, text, color=DEL, icon='Comment'):
    page = doc[pno]
    a = page.add_text_annot(point, text, icon=icon)
    a.set_colors(stroke=color)
    a.set_info(title=TITLE)
    a.update()


def protect_user_comments(out_p):
    """输出文件已有作者手加的批注时，先备份并列出，避免被覆盖。"""
    out_p = Path(out_p)
    if not out_p.exists():
        return
    with pymupdf.open(out_p) as doc:
        notes = [(pno + 1, a.info.get('title', ''), a.info.get('content', ''))
                 for pno, page in enumerate(doc) for a in page.annots() or []
                 if a.info.get('title', '') != TITLE]
    if notes:
        bak = out_p.with_name(f'{out_p.stem}_user_comments_{datetime.datetime.now():%Y%m%d_%H%M%S}.pdf')
        shutil.copyfile(out_p, bak)
        print(f'输出文件中有 {len(notes)} 条作者批注，已备份到 {bak}：')
        for pno, title, content in notes:
            print(f'  [p{pno}] {title}：{content[:100]}')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('old')
    ap.add_argument('new')
    ap.add_argument('out')
    ap.add_argument('--baseline', default='')
    ap.add_argument('--top-margin', type=float, default=55)
    ap.add_argument('--stop-phrase', default='')
    ap.add_argument('--fig-note', action='append', default=[])
    a = ap.parse_args()

    protect_user_comments(a.out)
    old, new = pymupdf.open(a.old), pymupdf.open(a.new)
    wo, wn = page_words(old, a.top_margin), page_words(new, a.top_margin)
    spellings = {norm(w[4]) for pages in (wo, wn) for words in pages for w in words}
    to, tn = tokens(old, wo, spellings), tokens(new, wn, spellings)
    ob, orf = split_refs(to, a.stop_phrase)
    nb, nrf = split_refs(tn, a.stop_phrase)
    small_below = body_size(nb or ob) - 1.5

    stats = {'insert': 0, 'replace': 0, 'delete': 0}
    log = []

    def anchor_on_new(token, right=False):
        # 整段被删时使用旧版位置；新版可能更短，页码与坐标均限制在可见范围。
        page = new[min(token[2], len(new) - 1)]
        r = token[3][0]
        x = r.x1 + 4 if right else r.x0
        return page, pymupdf.Point(max(4, min(x, page.rect.width - 24)),
                                   max(5, min(r.y0, page.rect.height - 24)))

    def diff_seq(x, y, tag):
        sm = difflib.SequenceMatcher(None, [t[0] for t in x], [t[0] for t in y], autojunk=False)
        ops = [o for o in sm.get_opcodes() if o[0] != 'equal']
        key = lambda seq: ' '.join(t[0] for t in seq)
        dels = {key(x[o[1]:o[2]]) for o in ops if o[0] == 'delete' and o[2] - o[1] >= 5}
        ins = {key(y[o[3]:o[4]]) for o in ops if o[0] == 'insert' and o[4] - o[3] >= 5}
        moved = dels & ins  # 内容相同的一删一增视为版面移动
        ops = [o for o in ops if not (o[0] == 'delete' and key(x[o[1]:o[2]]) in moved)
               and not (o[0] == 'insert' and key(y[o[3]:o[4]]) in moved)]
        for op, i1, i2, j1, j2 in ops:
            old_txt = ' '.join(t[1] for t in x[i1:i2])
            new_txt = ' '.join(t[1] for t in y[j1:j2])
            stats[op] += 1
            if op in ('insert', 'replace'):
                add_highlight(new, y[j1:j2], '新增' if op == 'insert' else '改写。原文：' + old_txt)
                log.append(f'[p{y[j1][2] + 1}]{tag} {op}: {new_txt[:110]}' + (f'  <= {old_txt[:80]}' if old_txt else ''))
            else:
                anchor = y[min(j1, len(y) - 1)] if y else x[i1]
                page, point = anchor_on_new(anchor)
                w = page.rect.width
                xpos = 6 if point.x < w / 2 else w - 24  # 放到该栏外侧页边距，不遮正文
                add_note(new, page.number, pymupdf.Point(xpos, point.y - 4), '删除：' + old_txt)
                ca = page.add_caret_annot(point + (-3, 2))
                ca.set_colors(stroke=DEL)
                ca.set_info(content='删除：' + old_txt, title=TITLE)
                ca.update()
                log.append(f'[p{page.number + 1}]{tag} delete: {old_txt[:110]}')

    om, og = split_floats(ob, small_below)
    nm, ng = split_floats(nb, small_below)
    diff_seq(om, nm, '')
    for k in sorted(set(og) | set(ng)):
        diff_seq(og.get(k, []), ng.get(k, []), f' <{k}>')

    added, removed = [], []
    if orf or nrf:
        oe, ne = ref_entries(orf), ref_entries(nrf)
        okeys, nkeys = {ref_key(e) for e in oe}, {ref_key(e) for e in ne}
        added = [e for e in ne if ref_key(e) not in okeys]
        removed = [e for e in oe if ref_key(e) not in nkeys]
        for e in added:
            add_highlight(new, e, '新增参考文献')
        if removed:
            page, point = anchor_on_new((nrf or orf)[0], right=True)
            add_note(new, page.number, point,
                     f'本轮删除的参考文献（{len(removed)} 条）：\n' +
                     '\n'.join('• ' + ' '.join(t[1] for t in e)[:120] for e in removed))

    for item in a.fig_note:
        phrase, _, note = item.partition('=')
        for page in new:
            hits = page.search_for(phrase.strip())
            if not hits:
                continue
            cap = hits[0]
            above = [pymupdf.Rect(i['bbox']) for i in page.get_image_info() if i['bbox'][3] <= cap.y0 + 5]
            if above:
                ann = page.add_rect_annot(max(above, key=lambda r: r.y1))
                ann.set_colors(stroke=BLUE)
                ann.set_border(width=1.5)
                ann.set_info(content=note.strip() or '图已更新', title=TITLE)
                ann.update()
            break

    add_note(new, 0, pymupdf.Point(new[0].rect.width - 30, 30),
             f'修改标注说明\n对照基线：{a.baseline or Path(a.old).name}\n黄底 = 新增或改写（点开批注可见原文）\n'
             '浅蓝图标与插入符 = 删除（批注内为删除的原文）\n蓝框 = 图已更新\n'
             '参考文献：新增条目整条黄底，删除条目见标题旁批注（标题已删时取原位置）\n引文编号因增删重排，不单独标注',
             color=INFO, icon='Note')
    new.save(a.out, garbage=3, deflate=True)
    print(f'正文改动：{stats}；参考文献新增 {len(added)}、删除 {len(removed)}')
    print('\n'.join(log))


if __name__ == '__main__':
    main()
