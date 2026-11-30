"""参考图库脚本。

用法：
    python figlib.py add <PDF或目录...> [--lib 图库目录] [--dpi 200]
    python figlib.py list [--type 类型] [--domain 领域] [--q 关键词] [--quality 好] [--untagged]
    python figlib.py tag <id...> [--type ...] [--domain a,b] [--quality 好|一般|差] [--notes "..."]
    python figlib.py tag --paper <bibkey或文件名...> --domain a,b      # 给整篇文献的图批量标注
    python figlib.py remove <id...>
    python figlib.py sheet <id...> [--out 文件] [--cols 3]
    python figlib.py stats

图库目录依次取 --lib、环境变量 FIGLIB、技能根目录 config/profile.md 中的 figure_library。
add 的抽图是启发式的：按图题（Fig./Figure/图 开头）定位，裁取图题上方（找不到时下方）同栏内的图形区域。
add 按文件内容、首页 DOI、首页题名判重，同一文献的不同文件或版本只收一次；处理记录存 sources.json。
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pymupdf

def profile_value(key):
    """只读 config/profile.md 的 ini 代码块；无文件或无值时返回 None。"""
    p = Path(__file__).resolve().parents[2] / 'config' / 'profile.md'
    try:
        text = p.read_text(encoding='utf-8')
    except OSError:
        return None
    fence, ini = '', False
    for line in text.splitlines():
        marker = re.fullmatch(r' {0,3}(`{3,}|~{3,})(.*)', line)
        if marker:
            run, label = marker[1], marker[2].strip()
            if not fence:
                fence, ini = run, run[0] == '`' and label.lower() == 'ini'
            elif run.startswith(fence) and not label:
                fence, ini = '', False
            continue
        if not ini:
            continue
        m = re.match(rf'\s*{re.escape(key)}\s*=([^#]*)', line)
        if m and m.group(1).strip():
            return m.group(1).strip()
    return None


DEFAULT_LIB = os.environ.get('FIGLIB') or profile_value('figure_library')
CAP_RX = re.compile(r'^\s*(Fig\.|Figure|FIGURE|FIG\.|图)\s*(S?\d+)\s*[.:：．、]?', re.I)  # S1 为补充材料编号
TAB_RX = re.compile(r'^\s*(TABLE|Table|表)\s*[\dIVX]+')


# ---------------- 图库读写 ----------------

def lib_paths(lib):
    lib = Path(lib)
    (lib / 'images').mkdir(parents=True, exist_ok=True)
    (lib / 'sheets').mkdir(exist_ok=True)
    (lib / 'style-guides').mkdir(exist_ok=True)
    return lib, lib / 'index.json'


def load_index(lib):
    _, idx = lib_paths(lib)
    return json.loads(idx.read_text(encoding='utf-8')) if idx.exists() else {}


def save_index(lib, data):
    lib, idx = lib_paths(lib)
    idx.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    rows = ['# 参考图库目录', '', f'共 {len(data)} 张。由 figlib.py 生成，请勿手改。', '',
            '| id | 类型 | 领域 | 质量 | 图题 |', '|---|---|---|---|---|']
    for k, v in sorted(data.items()):
        cap = v.get('caption', '').replace('|', '／').replace('\n', ' ')[:80]
        rows.append(f"| [{k}](images/{k}.png) | {v.get('type', '')} | {'、'.join(v.get('domain', []))} | "
                    f"{v.get('quality', '')} | {cap} |")
    (lib / 'catalog.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


# ---------------- 抽图 ----------------

def is_body_block(b, col_w=None):
    """正文段落：够宽且字数够多（中文按字数、英文按字符数估计）。"""
    text = b[4].strip()
    r = pymupdf.Rect(b[:4])
    cjk = len(re.findall(r'[一-鿿]', text))
    dense = cjk * 2 + len(text) - cjk  # 中文字按两个字符计
    lines = text.count('\n') + 1
    wide = col_w is None or r.width > 0.6 * col_w
    if lines >= 2 and cjk / lines >= 15:  # 中文成行的文字：图中标签很少一行超过 15 字
        return True
    if lines >= 4 and dense / lines > 35:  # 多行成段的文字，窄栏（三栏版式）也算正文
        return True
    return wide and (dense > 160 or (lines >= 2 and dense / lines > 55))


def figure_region(page, cap_rect, blocks, below=False):
    """图题上方的图形区域；below=True 时找图题下方（图题在图上方的版式，如 SAE）。"""
    W, H = page.rect.width, page.rect.height
    full = cap_rect.width > 0.55 * W or (cap_rect.x0 < 0.3 * W and cap_rect.x1 > 0.7 * W)
    if full:
        x0, x1 = 0.05 * W, 0.95 * W
    elif cap_rect.x0 < 0.5 * W:
        x0, x1 = 0.04 * W, 0.51 * W
    else:
        x0, x1 = 0.49 * W, 0.96 * W
    col_w = x1 - x0
    # 边界：同栏内、图题上方（下方）最近的正文段落或其他图题／表题
    top, bot = 0.04 * H, 0.96 * H
    tab_caps = []
    def in_col(r):  # 文字块的一半以上宽度落在本栏内
        return min(r.x1, x1) - max(r.x0, x0) > 0.5 * max(r.width, 1)

    for b in blocks:
        r = pymupdf.Rect(b[:4])
        if not in_col(r):
            continue
        t = b[4].strip()
        stop = is_body_block(b, col_w) or CAP_RX.match(t) or TAB_RX.match(t)
        if r.y1 <= cap_rect.y0 - 2:
            if stop:
                top = max(top, r.y1 + 2)
            if TAB_RX.match(t):
                tab_caps.append(r)
        elif r.y0 >= cap_rect.y1 + 2 and stop:
            bot = min(bot, r.y0 - 2)
    drawings = [pymupdf.Rect(d['rect']) for d in page.get_drawings()]
    # 上方有表题的：表格在表题之下，以表格最下一条横线为上边界
    for tr in ([] if below else tab_caps):
        rules = [r for r in drawings if r.width > 0.6 * col_w and r.height < 2.5 and r.x0 >= x0 - 5 and r.x1 <= x1 + 5
                 and tr.y1 < r.y0 < cap_rect.y0 - 30]
        if rules:
            top = max(top, max(r.y1 for r in rules) + 1)
    # 候选元素：图像、矢量绘图、短文字（图中标签），落在 [top, 图题上沿]（或 [图题下沿, bot]）与栏内
    if below:
        top, lim = cap_rect.y1 - 1, bot
    else:
        lim = cap_rect.y0 + 1
    items = list(drawings)
    for info in page.get_image_info():  # 含嵌在表单对象（XObject）里的图像
        items.append(pymupdf.Rect(info['bbox']) & page.rect)
    graphics = [r for r in items if not r.is_empty and r.y1 >= top and r.y0 <= lim
                and r.x1 >= x0 and r.x0 <= x1 and not (r.width > 0.98 * W and r.height < 3)]
    labels = [pymupdf.Rect(b[:4]) for b in blocks
              if pymupdf.Rect(b[:4]).y0 >= top - 1 and pymupdf.Rect(b[:4]).y1 <= lim
              and not pymupdf.Rect(b[:4]).intersects(cap_rect)
              and pymupdf.Rect(b[:4]).x0 >= x0 - 2 and pymupdf.Rect(b[:4]).x1 <= x1 + 2
              and not is_body_block(b, col_w)
              and pymupdf.Rect(b[:4]).y0 > 0.065 * H]  # 页眉文字不算图中标签
    if not graphics:
        return None
    # 从紧贴图题的元素开始，反复吸收与当前区域相距不超过 GAP 的图形和标签，直到不再增长；
    # 遇到更大的空白即停，避免吞进上方的表格、页眉或正文
    GAP = 30
    if below:
        seed = [r for r in graphics if r.y0 >= cap_rect.y1 - 2 and r.y0 - cap_rect.y1 <= 60]
    else:
        seed = [r for r in graphics if cap_rect.y0 - r.y1 <= 60]
    if not seed:
        return None
    region = pymupdf.Rect(min(seed, key=lambda r: r.y0) if below else max(seed, key=lambda r: r.y1))
    pool = graphics + labels
    changed = True
    while changed:
        changed = False
        for r in pool:
            if region.contains(r):
                continue
            if r.intersects(region + (-GAP, -GAP, GAP, GAP)):
                region |= r
                changed = True
    if below:
        region.y0 = max(region.y0, cap_rect.y1 + 0.5)
        region.y1 = min(region.y1, bot)
    else:
        region.y0 = max(region.y0, top)
        region.y1 = min(region.y1, cap_rect.y0 - 0.5)
    if region.height < 30 or region.width < 50:  # 页码条、细线等碎片
        return None
    return region + (-3, -3, 3, 3)


TYPE_HINTS = [
    ('技术路线', r'technical route|roadmap|技术路线'),
    ('系统架构', r'architecture|framework|overview|system structure|架构|框架|总体'),
    ('流程或管线', r'pipeline|workflow|flow ?chart|procedure|process of|flow of|流程'),
    ('状态转移', r'state machine|state transition|automat|状态机|状态转移'),
    ('统计图', r'success rate|comparison of|results? of|performance|curve|histogram|distribution|box ?plot|'
             r'versus|vs\.|computation time|成功率|对比|曲线|分布|结果'),
    ('场景示意', r'scenario|scene|map of|layout|site|area|环境|场景|示意'),
    ('几何构造', r'geometr|construction|kinematic|arc|curvature|几何|运动学'),
]


def guess_type(caption):
    c = caption.lower()
    for t, rx in TYPE_HINTS:
        if re.search(rx, c):
            return t + '?'
    return ''


def first_mention(doc, num):
    rx = re.compile(r'(Fig\.|Figure|图)\s*' + str(num) + r'(?!\d)')
    for page in doc:
        for b in page.get_text('blocks'):
            t = b[4].strip()
            if CAP_RX.match(t) or not is_body_block(b):
                continue
            m = rx.search(t)
            if m:
                s = max(0, m.start() - 300)
                return re.sub(r'\s+', ' ', t[s:m.end() + 300])
    return ''


# DOI 前缀 → 出版社（用于按出版社筛选范例、归纳各家作图风格）
PUBLISHERS = {
    '10.1109': 'IEEE', '10.1016': 'Elsevier', '10.1007': 'Springer', '10.1038': 'Springer',
    '10.1080': 'Taylor & Francis', '10.1177': 'SAGE', '10.1002': 'Wiley', '10.1111': 'Wiley',
    '10.1049': 'IET', '10.3390': 'MDPI', '10.4271': 'SAE', '10.1145': 'ACM', '10.1061': 'ASCE',
    '10.1115': 'ASME', '10.1287': 'INFORMS', '10.1613': 'JAIR', '10.1609': 'AAAI', '10.24963': 'IJCAI',
    '10.15607': 'RSS', '10.13374': '工程科学学报', '10.19562': '汽车工程',
}


def publisher_of(identifier):
    if identifier.startswith('arxiv:'):
        return 'arXiv'
    return PUBLISHERS.get(identifier.split('/', 1)[0], '') if identifier.startswith('10.') else ''


DOI_RX = re.compile(r'\b(10\.\d{4,9}/[^\s"<>，。；]+)', re.I)
ARXIV_RX = re.compile(r'arXiv:\s*(\d{4}\.\d{4,5})', re.I)
PATENT_RX = re.compile(r'\b(CN|AU|US|WO|EP)\s?(\d{6,12})\s?([AB]\d?)?\b')


def page_title(page):
    """首页字号最大的文字（位于页面上部 60%），作为题名指纹。"""
    spans = [s for b in page.get_text('dict')['blocks'] if b['type'] == 0
             for l in b['lines'] if abs(l['dir'][1]) < 0.01  # 只取横排文字，排除 arXiv 侧边戳记
             for s in l['spans'] if s['text'].strip() and s['bbox'][1] < 0.6 * page.rect.height]
    if not spans:
        return ''
    # 从最大字号往下放宽，直到累计够 20 个字符（小型大写的标题首字母字号更大；首字下沉只有一个字母）
    for size in sorted({s['size'] for s in spans}, reverse=True):
        sel = [s for s in spans if s['size'] >= size - 0.3]
        if sum(len(s['text'].strip()) for s in sel) >= 20:
            break
    y0 = min(s['bbox'][1] for s in sel)
    text = ''.join(s['text'] for s in sel if s['bbox'][1] <= y0 + 120)
    key = re.sub(r'[^0-9a-z一-鿿]', '', text.lower())
    return key if len(key) >= 15 else ''


def fingerprint(pdf):
    """文件内容哈希、首页标识号（DOI，否则 arXiv 号或专利公布号）、首页题名，用于判断同一篇文献的不同文件与版本。"""
    raw = pdf.read_bytes()
    fp = {'md5': hashlib.md5(raw).hexdigest(), 'id': '', 'title': ''}
    try:
        doc = pymupdf.open(stream=raw, filetype='pdf')
        if len(doc):
            meta = ' '.join(str(v) for v in (doc.metadata or {}).values())
            text = meta + ' ' + doc[0].get_text()
            dois = [d.rstrip('.,;)]').lower() for d in DOI_RX.findall(text)]
            dois = [d for d in dois if re.search(r'\d', d.split('/', 1)[1])]  # 排除 10.1145/nnnnnnn 之类占位
            if dois:
                fp['id'] = dois[0]
            elif m := ARXIV_RX.search(text):
                fp['id'] = 'arxiv:' + m.group(1)
            elif m := PATENT_RX.search(text):
                fp['id'] = (m.group(1) + m.group(2)).lower()
            fp['title'] = page_title(doc[0])
    except Exception:
        pass
    return fp


def load_sources(lib, data):
    """sources.json：已处理过的 PDF 及其指纹（含抽出 0 张图的）。缺失时按图库条目补算。"""
    f = Path(lib) / 'sources.json'
    src = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    for s in {v['source'] for v in data.values()} - set(src):
        if Path(s).exists():
            src[s] = fingerprint(Path(s))
    return src


def id_kind(i):
    return 'doi' if i.startswith('10.') else 'arxiv' if i.startswith('arxiv:') else 'patent' if i else ''


def find_duplicate(fp, sources, banners):
    for s, o in sources.items():
        if fp['md5'] == o['md5'] or (fp['id'] and fp['id'] == o.get('id')):
            return s
        # 题名相同且标识号不冲突（同类标识号不同的必是不同文献；DOI 与 arXiv 号可以是同一篇的两个版本）
        # 只抽到题名第一行时，按前缀（不少于 25 字符）比较
        a, b = fp['id'], o.get('id', '')
        t, u = fp['title'], o['title']
        same = t and u and t not in banners and (t == u or (min(len(t), len(u)) >= 25 and (t.startswith(u) or u.startswith(t))))
        if same and not (a and b and id_kind(a) == id_kind(b)):
            return s
    return None


def add(args):
    data = load_index(args.lib)
    lib, _ = lib_paths(args.lib)
    pdfs = []
    for p in args.paths:
        p = Path(p)
        pdfs += sorted(p.rglob('*.pdf')) if p.is_dir() else [p]
    sources = load_sources(lib, data)
    fps = {}
    for pdf in pdfs:
        src = str(pdf.resolve())
        if src not in sources and src not in fps:
            try:
                fps[src] = fingerprint(pdf)
            except OSError as e:
                print(f'打不开：{pdf.name}（{e}）')
    # 同一「题名」对应两个以上不同 DOI 的，是期刊名等页眉大字，不作题名指纹
    by_title = {}
    for o in list(sources.values()) + list(fps.values()):
        if o['title'] and id_kind(o.get('id', '')) == 'doi':
            by_title.setdefault(o['title'], set()).add(o['id'])
    banners = {t for t, d in by_title.items() if len(d) > 1}
    used_stems = {re.sub(r'-figs?\d+$', '', k.casefold()): v['source'] for k, v in data.items()}
    n_new = n_dup = 0
    for pdf in pdfs:
        src = str(pdf.resolve())
        if src in sources or src not in fps:
            continue
        fp = fps[src]
        dup = find_duplicate(fp, sources, banners)
        if dup:
            print(f'跳过（与 {Path(dup).name} 重复）：{pdf.name}')
            n_dup += 1
            continue
        try:
            doc = pymupdf.open(pdf)
        except Exception as e:
            print(f'打不开：{pdf.name}（{e}）')
            continue
        stem = re.sub(r'[^A-Za-z0-9_\-]+', '_', pdf.stem)[:60]
        if len(re.sub(r'[^A-Za-z0-9]', '', stem)) < 3:  # 中文文件名：改用 DOI 或哈希
            stem = re.sub(r'[^A-Za-z0-9]+', '_', fp['id'])[:60] or 'doc_' + fp['md5'][:8]
        base, k = stem, 2
        while used_stems.get(stem.casefold(), src) != src:  # 不同文献同名时加序号
            stem, k = f'{base}_{k}', k + 1
        used_stems[stem.casefold()] = src
        seen, got = set(), 0
        for pno, page in enumerate(doc):
            blocks = page.get_text('blocks')
            for b in blocks:
                t = b[4].strip()
                m = CAP_RX.match(t)
                if not m or len(t) < 8:
                    continue
                num = m.group(2)
                if num in seen:
                    continue
                cap_rect = pymupdf.Rect(b[:4])
                reg = figure_region(page, cap_rect, blocks) or figure_region(page, cap_rect, blocks, below=True)
                if reg is None:
                    continue
                seen.add(num)
                fid = f'{stem}-fig{num}'
                page.get_pixmap(dpi=args.dpi, clip=reg).save(lib / 'images' / f'{fid}.png')
                data[fid] = {
                    'source': src, 'bibkey': pdf.stem if re.fullmatch(r'[a-z]+\d{4}[a-z0-9]*', pdf.stem) else '',
                    'page': pno + 1, 'caption': re.sub(r'\s+', ' ', t)[:600],
                    'context': first_mention(doc, num)[:700],
                    'type': guess_type(t), 'domain': [], 'quality': '', 'notes': '',
                    'publisher': publisher_of(fp['id']),
                }
                got += 1
        doc.close()
        sources[src] = fp  # 成功处理才登记；没有匹配图题也是有效结果
        print(f'{pdf.name}：{got} 张')
        n_new += got
    save_index(args.lib, data)
    (lib / 'sources.json').write_text(json.dumps(sources, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'新增 {n_new} 张，跳过重复文献 {n_dup} 篇，图库共 {len(data)} 张')


# ---------------- 检索与维护 ----------------

def list_cmd(args):
    data = load_index(args.lib)
    out = []
    for k, v in sorted(data.items()):
        if args.type and args.type not in v.get('type', ''):
            continue
        if args.domain and not any(args.domain in d for d in v.get('domain', [])):
            continue
        if args.quality and v.get('quality') != args.quality:
            continue
        if args.publisher and args.publisher.lower() not in v.get('publisher', '').lower():
            continue
        if args.untagged and v.get('type') and not v['type'].endswith('?'):
            continue
        if args.q and args.q.lower() not in (v.get('caption', '') + v.get('context', '') + v.get('notes', '')).lower():
            continue
        out.append(f"{k} | {v.get('type', '')} | {'、'.join(v.get('domain', []))} | {v.get('quality', '')} | "
                   f"{v.get('caption', '')[:100]}")
    print('\n'.join(out) if out else '无匹配条目')
    print(f'—— {len(out)} 条')


def tag(args):
    data = load_index(args.lib)
    ids = list(args.ids)
    for paper in args.paper or []:
        hit = [k for k, v in data.items() if v.get('bibkey') == paper or Path(v['source']).stem == paper]
        if not hit:
            print(f'无此文献：{paper}')
        ids += hit
    updated = 0
    for i in dict.fromkeys(ids):
        if i not in data:
            print(f'无此条目：{i}')
            continue
        if args.type is not None:
            data[i]['type'] = args.type
        if args.domain is not None:
            data[i]['domain'] = [d.strip() for d in re.split(r'[,，、]', args.domain) if d.strip()]
        if args.quality is not None:
            data[i]['quality'] = args.quality
        if args.notes is not None:
            data[i]['notes'] = args.notes
        updated += 1
    save_index(args.lib, data)
    print(f'已更新 {updated} 条')


def remove(args):
    data = load_index(args.lib)
    lib, _ = lib_paths(args.lib)
    removed = 0
    for i in args.ids:
        if data.pop(i, None) is not None:
            removed += 1
            f = lib / 'images' / f'{i}.png'
            if f.exists():
                f.unlink()
    save_index(args.lib, data)
    print(f'已删除 {removed} 条')


def sheet(args):
    lib, _ = lib_paths(args.lib)
    ids = [i for i in args.ids if (lib / 'images' / f'{i}.png').exists()]
    if not ids:
        print('没有可拼版的图')
        return
    cols, cw, ch, lab = args.cols, 520, 340, 22
    rows = (len(ids) + cols - 1) // cols
    out = pymupdf.open()
    pg = out.new_page(width=cols * cw, height=rows * (ch + lab))
    for n, i in enumerate(ids):
        r, c = divmod(n, cols)
        box = pymupdf.Rect(c * cw + 6, r * (ch + lab) + lab, (c + 1) * cw - 6, (r + 1) * (ch + lab) - 4)
        pg.insert_image(box, filename=str(lib / 'images' / f'{i}.png'), keep_proportion=True)
        pg.insert_text((c * cw + 8, r * (ch + lab) + 15), i[:70], fontsize=11)
        pg.draw_rect(box, color=(0.8, 0.8, 0.8), width=0.5)
    dest = Path(args.out) if args.out else lib / 'sheets' / 'sheet.png'
    pg.get_pixmap(dpi=72).save(dest)
    print(dest)


def stats(args):
    data = load_index(args.lib)
    from collections import Counter
    t = Counter(v.get('type') or '未标注' for v in data.values())
    d = Counter(x for v in data.values() for x in (v.get('domain') or ['未标注']))
    print(f'共 {len(data)} 张，来自 {len({v["source"] for v in data.values()})} 篇')
    print('类型：' + '；'.join(f'{k} {n}' for k, n in t.most_common()))
    print('领域：' + '；'.join(f'{k} {n}' for k, n in d.most_common()))
    pb = Counter(v.get('publisher') or '未知' for v in data.values())
    print('出版社：' + '；'.join(f'{k} {n}' for k, n in pb.most_common()))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--lib', default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(parents=[common])
    sp = ap.add_subparsers(dest='cmd', required=True)
    _add = sp.add_parser
    sp.add_parser = lambda name, **kw: _add(name, parents=[common], **kw)
    a = sp.add_parser('add'); a.add_argument('paths', nargs='+'); a.add_argument('--dpi', type=int, default=200)
    l = sp.add_parser('list')
    for f in ('--type', '--domain', '--q', '--quality', '--publisher'):
        l.add_argument(f)
    l.add_argument('--untagged', action='store_true')
    t = sp.add_parser('tag'); t.add_argument('ids', nargs='*'); t.add_argument('--paper', nargs='+')
    for f in ('--type', '--domain', '--quality', '--notes'):
        t.add_argument(f)
    r = sp.add_parser('remove'); r.add_argument('ids', nargs='+')
    s = sp.add_parser('sheet'); s.add_argument('ids', nargs='+'); s.add_argument('--out'); s.add_argument('--cols', type=int, default=3)
    sp.add_parser('stats')
    args = ap.parse_args()
    if not hasattr(args, 'lib'):
        if not DEFAULT_LIB:
            sys.exit('未配置参考图库：用 --lib 指定，或设环境变量 FIGLIB，或在技能根目录 config/profile.md 填写 figure_library')
        args.lib = DEFAULT_LIB
    {'add': add, 'list': list_cmd, 'tag': tag, 'remove': remove, 'sheet': sheet, 'stats': stats}[args.cmd](args)


if __name__ == '__main__':
    main()
