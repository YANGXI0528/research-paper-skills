"""幻灯片工具：分析模板、渲染、版面与排版检查、查重图、版本比较、导出讲稿、打交付包。

用法：
    python pptx_tool.py inspect <模板或幻灯片.pptx>            # 页面尺寸、主题色与字体、版式及占位符、各页概况
    python pptx_tool.py render  <幻灯片.pptx> [--out 目录] [--pages 3,7-9] [--pdf] [--sheet]
                                                               # 用本机 PowerPoint 把每页（或指定页）导出为 PNG（可另导 PDF、拼缩略图）
    python pptx_tool.py check   <幻灯片.pptx> [--lang zh|en] [--min-font 18]
                                                               # 每页字数、偏小字号、越界元素、空占位符、缺标题
    python pptx_tool.py audit   <幻灯片.pptx ...> [--latin "Times New Roman"] [--ea 微软雅黑] [--tol 3] [--json 报告.json]
                                                               # PowerPoint 实际排版下的文字溢出、表格撑高；西文与中文字体
    python pptx_tool.py reuse   <幻灯片.pptx ...> [--min-area 1.5] [--dist 6]
                                                               # 跨页、跨文件找相同或近似的图片，供逐组判断是否必要
    python pptx_tool.py diff    <旧.pptx> <新.pptx> [--expect 3,7-9]
                                                               # 逐页比较文字、图片、版面、备注、隐藏状态与链接，区分计划内与计划外的变动
    python pptx_tool.py notes   <幻灯片.pptx> [--out 讲稿.md]   # 导出备注（讲稿）与估计时长
    python pptx_tool.py pack    <幻灯片.pptx> [--add 文件或目录 ...] [--out 包.zip] [--no-notes-ok]
                                                               # 校验备注、链接的视频与文件、包内部件后，连同附带文件打成交付包

render 与 audit 需要 Windows 上装有 PowerPoint（通过 COM 调用），一次只运行一个；其余功能只用 python-pptx。
隐藏页（答疑备用页）在 inspect、notes 中标「隐藏」，估计时长不计入；逐页 PNG 包含隐藏页，PowerPoint 默认导出的 PDF 不含隐藏页。
"""
import argparse
import difflib
import hashlib
import io
import json
import posixpath
import re
import sys
import zipfile
import unicodedata
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import NamedTemporaryFile
from urllib.parse import unquote

from pptx.opc.constants import RELATIONSHIP_TYPE as RT

from pptx import Presentation
from pptx.util import Emu

EMU_PER_IN = 914400
A_NS = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def inch(v):
    return round(Emu(v).inches, 2) if v is not None else None


# ---------------- inspect ----------------

def theme_info(path):
    """读主题 XML：配色与主题字体（拉丁、东亚）。"""
    out = {'colors': {}, 'fonts': {}}
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.match(r'ppt/theme/theme\d+\.xml', n))
        if not names:
            return out
        xml = z.read(names[0]).decode('utf-8', 'ignore')
    for tag in ['dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6']:
        m = re.search(rf'<a:{tag}>.*?(?:srgbClr val="([0-9A-Fa-f]{{6}})"|sysClr[^>]*lastClr="([0-9A-Fa-f]{{6}})")', xml, re.S)
        if m:
            out['colors'][tag] = (m.group(1) or m.group(2)).upper()
    for kind in ['majorFont', 'minorFont']:
        m = re.search(rf'<a:{kind}>(.*?)</a:{kind}>', xml, re.S)
        if m:
            lat = re.search(r'<a:latin typeface="([^"]*)"', m.group(1))
            ea = re.search(r'<a:ea typeface="([^"]*)"', m.group(1))
            hans = re.search(r'<a:font script="Hans" typeface="([^"]*)"', m.group(1))
            out['fonts'][kind] = {'latin': lat.group(1) if lat else '', 'ea': (ea.group(1) if ea else '') or (hans.group(1) if hans else '')}
    return out


def shape_text(sh):
    return sh.text_frame.text.strip().replace('\n', ' / ') if sh.has_text_frame else ''


def inspect(args):
    prs = Presentation(args.file)
    W, H = prs.slide_width, prs.slide_height
    print(f'# {Path(args.file).name}')
    print(f'页面：{inch(W)} × {inch(H)} in（{round(W / H, 3)}，{"16:9" if abs(W / H - 16 / 9) < 0.02 else "4:3" if abs(W / H - 4 / 3) < 0.02 else "其他"}），共 {len(prs.slides)} 页')
    th = theme_info(args.file)
    print('主题色：' + '，'.join(f'{k} #{v}' for k, v in th['colors'].items()))
    for k, v in th['fonts'].items():
        print(f'主题字体 {"标题" if k == "majorFont" else "正文"}：拉丁 {v["latin"] or "—"}；东亚 {v["ea"] or "—"}')
    print('\n## 版式与占位符')
    for mi, master in enumerate(prs.slide_masters):
        for li, layout in enumerate(master.slide_layouts):
            used = sum(1 for s in prs.slides if s.slide_layout == layout)
            phs = [f'{ph.placeholder_format.idx}:{str(ph.placeholder_format.type).split(".")[-1].split(" ")[0]}'
                   f'({inch(ph.left)},{inch(ph.top)},{inch(ph.width)}×{inch(ph.height)})' for ph in layout.placeholders]
            print(f'- 母版{mi} 版式{li}「{layout.name}」 已用 {used} 页 | ' + '；'.join(phs))
    print('\n## 各页概况')
    for i, s in enumerate(prs.slides, 1):
        texts = [shape_text(sh) for sh in s.shapes if shape_text(sh)]
        pics = sum(1 for sh in s.shapes if sh.shape_type == 13)
        n = sum(len(t) for t in texts)
        notes = s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip()
        print(f'{i:3d}「{s.slide_layout.name}」 字 {n:4d} 图 {pics} {"备注" if notes else ""}{" 隐藏" if is_hidden(s) else ""} | '
              + ' ‖ '.join(texts[:3])[:140])


# ---------------- render ----------------

def parse_pages(spec):
    """'3,7-9' → {3, 7, 8, 9}；空值返回 None。"""
    if not spec:
        return None
    pages = set()
    for part in spec.split(','):
        a, _, b = part.strip().partition('-')
        pages.update(range(int(a), int(b or a) + 1))
    return pages


def quit_if_idle(app):
    """PowerPoint 全机只有一个进程：还开着别的演示文稿（用户正在用）时不退出。"""
    try:
        if app.Presentations.Count == 0:
            app.Quit()
    except Exception:
        pass


def is_hidden(slide):
    return slide._element.get('show') in ('0', 'false')


def render(args):
    import win32com.client  # pywin32
    src = Path(args.file).resolve()
    out = Path(args.out).resolve() if args.out else src.with_suffix('')
    out.mkdir(parents=True, exist_ok=True)
    want = parse_pages(args.pages)
    done = []
    app = win32com.client.DispatchEx('PowerPoint.Application')
    try:
        pres = app.Presentations.Open(str(src), True, False, False)  # 只读、无标题、无窗口
        try:
            h = int(args.width * pres.PageSetup.SlideHeight / pres.PageSetup.SlideWidth)
            for i in range(1, pres.Slides.Count + 1):
                if want and i not in want:
                    continue
                png = out / f'slide{i:02d}.png'
                pres.Slides(i).Export(str(png), 'PNG', args.width, h)
                done.append(png)
            if args.pdf:
                pres.SaveAs(str(out / (src.stem + '.pdf')), 32)  # ppSaveAsPDF
        finally:
            pres.Close()
    finally:
        quit_if_idle(app)
    print(f'已导出 {len(done)} 页 → {out}')
    if args.sheet:
        contact_sheet(done, out / ('sheet.png' if not want else f'sheet_{args.pages.replace(",", "_")}.png'))


def contact_sheet(pngs, dest, cols=4):
    import pymupdf
    if not pngs:
        return
    first = pymupdf.Pixmap(str(pngs[0]))
    cw, ch = 480, int(480 * first.height / first.width)
    rows = (len(pngs) + cols - 1) // cols
    doc = pymupdf.open()
    pg = doc.new_page(width=cols * cw, height=rows * (ch + 20))
    for n, p in enumerate(pngs):
        r, c = divmod(n, cols)
        box = pymupdf.Rect(c * cw + 4, r * (ch + 20) + 18, (c + 1) * cw - 4, (r + 1) * (ch + 20))
        pg.insert_image(box, filename=str(p), keep_proportion=True)
        pg.insert_text((c * cw + 6, r * (ch + 20) + 13), p.stem, fontsize=11)
        pg.draw_rect(box, color=(0.75, 0.75, 0.75), width=0.5)
    pg.get_pixmap(dpi=72).save(str(dest))
    print(f'缩略图拼版 → {dest}')


# ---------------- check ----------------

def run_sizes(shape):
    """形状中显式设置的字号（pt）。未显式设置的继承版式，不在此列。"""
    sizes = []
    if not shape.has_text_frame:
        return sizes
    for p in shape.text_frame.paragraphs:
        for r in p.runs:
            if r.font.size is not None and r.text.strip():
                sizes.append(r.font.size.pt)
    return sizes


def count_text(t, lang):
    if lang == 'zh':
        cjk = len(re.findall(r'[一-鿿]', t))
        words = len(re.findall(r'[A-Za-z]+', t))
        return cjk + words  # 汉字按字、英文按词
    return len(re.findall(r'\S+', t))


def find_title(slide, H):
    """标题占位符；没有时取页面上部 20% 内最靠上的文本框（很多模板用文本框做标题）。"""
    t = slide.shapes.title
    if t is not None and t.has_text_frame and t.text_frame.text.strip():
        return t, True
    tops = [sh for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip()
            and sh.top is not None and sh.top < 0.2 * H]
    return (min(tops, key=lambda sh: sh.top), False) if tops else (None, False)


def check(args):
    prs = Presentation(args.file)
    W, H = prs.slide_width, prs.slide_height
    budget = args.budget or (120 if args.lang == 'zh' else 40)
    unit = '字' if args.lang == 'zh' else '词'
    issues = textbox_titles = 0
    for i, s in enumerate(prs.slides, 1):
        msgs = []
        title, is_ph = find_title(s, H)
        if title is None:
            msgs.append('无标题')
        elif not is_ph:
            textbox_titles += 1
        body = sum(count_text(sh.text_frame.text, args.lang) for sh in s.shapes
                   if sh.has_text_frame and sh != title)
        if body > budget:
            msgs.append(f'正文 {body} {unit}，超过 {budget}')
        small = sorted({sz for sh in s.shapes for sz in run_sizes(sh) if sz < args.min_font})
        if small:
            msgs.append(f'显式字号小于 {args.min_font} pt：{small}')
        for sh in s.shapes:
            if sh.left is None or sh.width is None:
                continue
            if sh.left < -Emu(10000) or sh.top < -Emu(10000) or sh.left + sh.width > W + Emu(10000) or sh.top + sh.height > H + Emu(10000):
                msgs.append(f'「{sh.name}」超出页面')
            if sh.is_placeholder and sh.has_text_frame and not sh.text_frame.text.strip():
                msgs.append(f'空占位符「{sh.name}」')
        if msgs:
            issues += len(msgs)
            print(f'第 {i} 页：' + '；'.join(msgs))
    if textbox_titles:
        print(f'注：{textbox_titles} 页的标题是文本框而非标题占位符（大纲视图与无障碍阅读读不到标题；按模板习惯可保留）')
    print(f'—— 共 {len(prs.slides)} 页，{issues} 处提示（字号只查显式设置；文字溢出用 audit 查）')


# ---------------- 共用：遍历形状 ----------------

def iter_shapes(shapes):
    """展开组合形状。"""
    for sh in shapes:
        if sh.shape_type == 6:  # GROUP
            yield from iter_shapes(sh.shapes)
        else:
            yield sh


def text_frames(sh):
    if sh.has_text_frame:
        yield sh.text_frame
    if getattr(sh, 'has_table', False) and sh.has_table:
        for row in sh.table.rows:
            for cell in row.cells:
                yield cell.text_frame


def pictures(slide):
    for sh in iter_shapes(slide.shapes):
        if sh.shape_type == 13:  # PICTURE
            try:
                yield sh, sh.image.blob
            except (AttributeError, KeyError, ValueError):
                continue


# ---------------- audit ----------------

CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]')
LATIN = re.compile(r'[A-Za-z0-9]')


def run_face(run, tag, theme):
    """run 的实际字体：显式设置的取设置值；主题引用（+mj-lt 等）与未设置的取主题字体，无从得知时返回 None。"""
    from pptx.oxml.ns import qn
    rPr = run._r.find(qn('a:rPr'))
    el = rPr.find(qn(tag)) if rPr is not None else None
    v = el.get('typeface') if el is not None else None
    key = 'latin' if tag in ('a:latin', 'a:cs') else 'ea'
    if v and not v.startswith('+'):
        return v
    kind = 'majorFont' if v and v.startswith('+mj') else 'minorFont'
    return theme.get(kind, {}).get(key) or None


def font_issues(path, latin, ea):
    prs = Presentation(path)
    theme = theme_info(path)['fonts']
    out = []
    for i, s in enumerate(prs.slides, 1):
        for sh in iter_shapes(s.shapes):
            for tf in text_frames(sh):
                for p in tf.paragraphs:
                    for r in p.runs:
                        t = r.text
                        if not t.strip():
                            continue
                        if LATIN.search(t):
                            f = run_face(r, 'a:latin', theme)
                            if f and f != latin:
                                out.append({'page': i, 'text': t[:30], 'kind': '西文', 'font': f})
                        if CJK.search(t):
                            f = run_face(r, 'a:ea', theme)
                            if f and f != ea:
                                out.append({'page': i, 'text': t[:30], 'kind': '中文', 'font': f})
    return out


def com_shapes(shapes):
    for k in range(1, shapes.Count + 1):
        sh = shapes(k)
        if sh.Type == 6:  # msoGroup
            yield from com_shapes(sh.GroupItems)
        else:
            yield sh


def layout_issues(path, tol):
    """用 PowerPoint 排版后读文字实际边界；表格读实际高度与文件中声明的高度之差。"""
    import win32com.client
    declared = {}
    for i, s in enumerate(Presentation(path).slides, 1):
        for sh in s.shapes:
            if getattr(sh, 'has_table', False) and sh.has_table:
                declared[(i, sh.shape_id)] = Emu(sh.height).pt
    out = []
    app = win32com.client.DispatchEx('PowerPoint.Application')
    try:
        pres = app.Presentations.Open(str(Path(path).resolve()), True, False, False)
        try:
            for sl in pres.Slides:
                for sh in com_shapes(sl.Shapes):
                    if sh.HasTable:
                        d = declared.get((sl.SlideIndex, sh.Id))
                        if d is not None and float(sh.Height) - d > tol:
                            out.append({'page': sl.SlideIndex, 'kind': '表格撑高', 'text': sh.Name,
                                        'excess_pt': round(float(sh.Height) - d, 1)})
                        continue
                    if not (sh.HasTextFrame and sh.TextFrame2.HasText):
                        continue
                    tf = sh.TextFrame2
                    tr = tf.TextRange
                    dh = float(tr.BoundHeight) - (float(sh.Height) - float(tf.MarginTop) - float(tf.MarginBottom))
                    dw = float(tr.BoundWidth) - (float(sh.Width) - float(tf.MarginLeft) - float(tf.MarginRight))
                    if dh > tol or dw > tol:
                        out.append({'page': sl.SlideIndex, 'kind': '文字溢出', 'text': tr.Text.replace('\r', ' ')[:30],
                                    'excess_pt': round(max(dh, dw), 1), 'dir': '高' if dh >= dw else '宽'})
        finally:
            pres.Close()
    finally:
        quit_if_idle(app)
    return out


def audit(args):
    report = {}
    for f in args.files:
        items = layout_issues(f, args.tol) + font_issues(f, args.latin, args.ea)
        items.sort(key=lambda x: x['page'])
        report[f] = items
        print(f'# {Path(f).name}')
        for x in items:
            if x['kind'] in ('西文', '中文'):
                print(f"  第 {x['page']} 页 {x['kind']}字体为 {x['font']}：「{x['text']}」")
            elif x['kind'] == '表格撑高':
                print(f"  第 {x['page']} 页 表格「{x['text']}」实际比设定高 {x['excess_pt']} pt，检查下方元素是否被压住")
            else:
                print(f"  第 {x['page']} 页 文字超出框{x['dir']} {x['excess_pt']} pt：「{x['text']}」")
        n_lay = sum(x['kind'] in ('文字溢出', '表格撑高') for x in items)
        print(f'  —— 排版 {n_lay} 处，字体 {len(items) - n_lay} 处')
    if args.json:
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'→ {args.json}')


# ---------------- reuse ----------------

def dhash(blob, size=8):
    """差值哈希：缩放、裁切轻微不同的同一张图哈希距离很小。EMF 等 Pillow 打不开的格式返回 None。"""
    import warnings
    from PIL import Image
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            im = Image.open(io.BytesIO(blob)).convert('RGBA').convert('L').resize((size + 1, size))
    except Exception:
        return None
    px = list(im.getdata())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = bits << 1 | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return bits


def reuse(args):
    items, total = [], 0
    for f in args.files:
        prs = Presentation(f)
        total += len(prs.slides)
        for i, s in enumerate(prs.slides, 1):
            for sh, blob in pictures(s):
                area = Emu(sh.width).inches * Emu(sh.height).inches
                if area < args.min_area:
                    continue
                crop = any(abs(getattr(sh, a) or 0) > 0.01 for a in ('crop_left', 'crop_right', 'crop_top', 'crop_bottom'))
                items.append({'where': f'{Path(f).stem}:{i}', 'name': sh.name, 'crop': crop,
                              'sha': hashlib.sha1(blob).hexdigest(), 'dh': dhash(blob)})
    # 先按内容完全相同分组，再把感知哈希相近的组合并
    reps = {}
    for x in items:
        reps.setdefault(x['sha'], x['dh'])
    shas = list(reps)
    parent = {s: s for s in shas}

    def find(s):
        while parent[s] != s:
            parent[s] = parent[parent[s]]
            s = parent[s]
        return s
    for a in range(len(shas)):
        for b in range(a + 1, len(shas)):
            ha, hb = reps[shas[a]], reps[shas[b]]
            if ha is not None and hb is not None and bin(ha ^ hb).count('1') <= args.dist:
                parent[find(shas[a])] = find(shas[b])
    groups = {}
    for x in items:
        groups.setdefault(find(x['sha']), []).append(x)
    groups = [g for g in groups.values() if len({x['where'] for x in g}) > 1]
    groups.sort(key=lambda g: -len(g))
    deco = [g for g in groups if len({x['where'] for x in g}) >= max(3, total // 2)]
    n = 0
    for g in groups:
        if g in deco:
            continue
        n += 1
        same = len({x['sha'] for x in g}) == 1
        print(f'组 {n}（{"同一文件" if same else "近似"}，{len(g)} 处）：' +
              '，'.join(f"{x['where']}{'（裁切）' if x['crop'] else ''}" for x in g))
    for g in deco:
        print(f'疑似模板元素（出现在 {len({x["where"] for x in g})} 页）：{g[0]["name"]}，已略去')
    print(f'—— 共 {total} 页、{len(items)} 张图，{n} 组跨页重复；逐组判断每处是否服务于不同的教学目的')


# ---------------- diff ----------------

_STRIP = re.compile(r'\s(?:r:\w+="rId\d+"|id="\d+"|name="[^"]*")')


def slide_links(slide):
    # 关系编号会重排；比较实际目标与链接所在的形状/文字，而不是 rId。
    targets = {r.rId: (r.reltype, r.target_ref) for r in slide.part.rels.values()
               if r.is_external or r.reltype == RT.SLIDE}
    bindings = []
    tree = slide._element.getroottree()
    for el in slide._element.iter():
        for attr, rid in el.attrib.items():
            if attr.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}') and rid in targets:
                bindings.append((tree.getelementpath(el), attr, targets[rid]))
    return json.dumps([sorted(targets.values()), bindings], ensure_ascii=False)


def slide_sig(slide):
    texts = [tf.text for sh in iter_shapes(slide.shapes) for tf in text_frames(sh)]
    imgs = [hashlib.sha1(b).hexdigest() for _, b in pictures(slide)]
    xml = _STRIP.sub('', slide.shapes._spTree.xml)
    notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ''
    parts = {'文字': '\n'.join(texts), '图片': ','.join(imgs), '版面': xml, '备注': notes,
             '隐藏状态': str(is_hidden(slide)), '链接': slide_links(slide)}
    parts = {k: hashlib.sha1(v.encode('utf-8')).hexdigest() for k, v in parts.items()}
    return parts, '|'.join(parts.values())


def diff(args):
    old = [slide_sig(s) for s in Presentation(args.old).slides]
    new = [slide_sig(s) for s in Presentation(args.new).slides]
    expect = parse_pages(args.expect) or set()
    print(f'旧 {len(old)} 页，新 {len(new)} 页')
    changed, added, removed = {}, [], []
    sm = difflib.SequenceMatcher(None, [x[1] for x in old], [x[1] for x in new], autojunk=False)
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == 'equal':
            continue
        k = min(a1 - a0, b1 - b0) if op == 'replace' else 0
        for d in range(k):
            o, n = old[a0 + d][0], new[b0 + d][0]
            kinds = [x for x in ('文字', '图片', '备注', '隐藏状态', '链接') if o[x] != n[x]]
            changed[b0 + d + 1] = kinds or ['版面或样式']
        added += range(b0 + k + 1, b1 + 1)
        removed += range(a0 + k + 1, a1 + 1)
    for p in sorted(changed):
        print(f'  第 {p} 页：{"、".join(changed[p])}  {"计划内" if p in expect else "计划外"}')
    if added:
        print(f'  新增（新页码）：{added}')
    if removed:
        print(f'  删除（旧页码）：{removed}')
    if expect:
        extra = sorted(p for p in list(changed) + added if p not in expect)
        missing = sorted(expect - set(changed) - set(added))
        detail = f"（新页码 {extra}，删除旧页码 {removed}）" if removed else (str(extra) if extra else "")
        print(f'—— 计划外变动 {len(extra) + len(removed)} 页{detail}；计划内未见变动 {len(missing)} 页{missing if missing else ""}')
    else:
        print(f'—— 变动 {len(changed) + len(added) + len(removed)} 页')


# ---------------- notes ----------------

def notes(args):
    prs = Presentation(args.file)
    rate = 220 if args.lang == 'zh' else 130  # 每分钟字数（中文）或词数（英文）
    lines, total = [f'# 讲稿：{Path(args.file).name}', ''], 0
    for i, s in enumerate(prs.slides, 1):
        t, _ = find_title(s, prs.slide_height)
        title = t.text_frame.text.strip().replace('\n', ' ') if t is not None else ''
        n = s.notes_slide.notes_text_frame.text.strip() if s.has_notes_slide else ''
        k = count_text(n, args.lang)
        hid = is_hidden(s)
        total += 0 if hid else k
        lines += [f'## {i}. {title}{"（隐藏，备用）" if hid else ""}', '', n or '（无备注）', '', f'约 {k / rate * 60:.0f} 秒', '']
    lines.append(f'合计约 {total / rate:.1f} 分钟（按每分钟 {rate} {"字" if args.lang == "zh" else "词"}估计，不含隐藏页）')
    text = '\n'.join(lines)
    if args.out:
        Path(args.out).write_text(text, encoding='utf-8')
        print(f'→ {args.out}；合计约 {total / rate:.1f} 分钟')
    else:
        print(text)


# ---------------- pack ----------------

def arc_name(name):
    return posixpath.normpath(name.replace('\\', '/'))


def arc_key(name):
    # Windows 解压时不区分大小写，并会去掉路径分量末尾的空格和点。
    return '/'.join(unicodedata.normalize('NFC', p.rstrip(' .')).casefold()
                    for p in arc_name(name).split('/'))


def local_target(target):
    if target.lower().startswith('file:'):
        target = target[5:]  # 保留盘符、根斜杠或 UNC 前缀，交给 pack 判断可搬运性
    elif not PureWindowsPath(target).drive and re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target):
        return None  # 网页、邮箱等不随包，也不访问
    return unquote(target.partition('#')[0].partition('?')[0]) or None


def external_targets(path):
    """收集页面的本地文件关系；同时检查 .pptx 自身的重名部件。"""
    import xml.etree.ElementTree as ET
    out, seen, dup = [], set(), []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        for name in names:
            key = arc_key(name)
            if key in seen:
                dup.append(name)
            seen.add(key)
        for name in names:
            if name.startswith('ppt/slides/_rels/') and name.endswith('.rels'):
                for rel in ET.fromstring(z.read(name)):
                    if rel.get('TargetMode') == 'External':
                        t = local_target(rel.get('Target', ''))
                        if t is not None:
                            out.append((name.split('/')[-1].replace('.xml.rels', ''), t))
    return out, dup


def sha256(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(block)
    return digest.digest()


def pack(args):
    src = Path(args.file).resolve()
    base = src.parent
    dest = Path(args.out).resolve() if args.out else base.parent / (src.stem + '.zip')
    if dest.exists() and not args.force:
        sys.exit(f'目标已存在：{dest}。已交付的包不覆盖；换文件名，或确认后加 --force')
    problems = []
    with src.open('rb') as f:
        original_hash = sha256(f)
    prs = Presentation(src)
    missing = [i for i, s in enumerate(prs.slides, 1)
               if not (s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip())]
    if missing and not args.no_notes_ok:
        problems.append(f'缺备注（讲稿）的页：{missing}；确实不需要讲稿时加 --no-notes-ok')
    links, dup = external_targets(src)
    if dup:
        problems.append(f'.pptx 包内有重名部件：{dup}')
    files, owners, dirs = {}, {}, set()

    def register(arc, path):
        arc = arc_name(arc)
        key = arc_key(arc)
        parents = {str(p) for p in PurePosixPath(key).parents if str(p) != '.'}
        if path.resolve() == dest:
            problems.append(f'输出路径不能同时作为输入：{path}')
        elif key in owners:
            other = files[owners[key]]
            if not path.samefile(other):
                problems.append(f'归档名冲突「{arc}」：{other} 与 {path}')
        elif key in dirs or not parents.isdisjoint(owners):
            problems.append(f'归档名冲突（文件与目录同名）：{arc}')
        else:
            files[arc] = path
            owners[key] = arc
            dirs.update(parents)

    register(src.name, src)
    for part, t in links:
        if PureWindowsPath(t).anchor:
            problems.append(f'{part} 使用绝对或依赖盘符的本地路径：{t}；请在主稿中改为相对路径')
            continue
        f = base / t.replace('\\', '/')
        if not f.is_file():
            problems.append(f'{part} 链接的文件不存在：{t}（相对 {base}）')
        elif base not in f.resolve().parents:
            problems.append(f'{part} 链接到 .pptx 所在目录之外：{t}；换机后会失效，把文件放到 .pptx 旁的子目录')
        else:
            arc = arc_name(t)
            if arc == '..' or arc.startswith('../'):
                problems.append(f'{part} 链接需向上离开交付目录：{t}；请改为目录内的相对路径')
            else:
                register(arc, f)
    for a in args.add or []:
        a = Path(a).resolve()
        if not a.exists():
            problems.append(f'--add 的路径不存在：{a}')
        elif a.is_dir():
            for f in sorted(a.rglob('*')):
                if f.is_file():
                    register((Path(a.name) / f.relative_to(a)).as_posix(), f)
        else:
            register(a.name, a)
    if problems:
        print('未打包：')
        for p in problems:
            print('  - ' + p)
        sys.exit(1)
    with NamedTemporaryFile(dir=dest.parent, suffix='.building.zip', delete=False) as f:
        tmp = Path(f.name)
    try:
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for arc, f in files.items():
                z.write(f, arc)
        with zipfile.ZipFile(tmp) as z:  # 关闭后重新打开落盘文件，不从待写清单推断成功
            bad = z.testzip()
            if bad:
                sys.exit(f'压缩包校验失败：{bad}')
            with z.open(src.name) as packed:
                if sha256(packed) != original_hash:
                    sys.exit(f'压缩包内主稿与原主稿的 SHA-256 不符：{src.name}')
            n = len(z.namelist())
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    hidden = [i for i, s in enumerate(prs.slides, 1) if is_hidden(s)]
    print(f'→ {dest}（{n} 个文件，{dest.stat().st_size / 1e6:.1f} MB）')
    print(f'  幻灯片 {len(prs.slides)} 页，隐藏页 {hidden or "无"}；指向本地文件的链接 {len(links)} 个，均已随包')
    for arc in files:
        print('  ' + arc)
    print('  解压后保持目录结构；视频链接须在放映电脑上实际点开一次')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('inspect'); a.add_argument('file')
    r = sp.add_parser('render'); r.add_argument('file'); r.add_argument('--out'); r.add_argument('--pdf', action='store_true')
    r.add_argument('--sheet', action='store_true'); r.add_argument('--width', type=int, default=1600)
    r.add_argument('--pages', help='只导出这些页，如 3,7-9')
    c = sp.add_parser('check'); c.add_argument('file'); c.add_argument('--lang', default='zh', choices=['zh', 'en'])
    c.add_argument('--min-font', type=float, default=18); c.add_argument('--budget', type=int)
    u = sp.add_parser('audit'); u.add_argument('files', nargs='+'); u.add_argument('--latin', default='Times New Roman')
    u.add_argument('--ea', default='微软雅黑'); u.add_argument('--tol', type=float, default=3.0); u.add_argument('--json')
    g = sp.add_parser('reuse'); g.add_argument('files', nargs='+')
    g.add_argument('--min-area', type=float, default=1.5, help='小于此面积（平方英寸）的图不计，如徽标')
    g.add_argument('--dist', type=int, default=6, help='感知哈希距离阈值（0—64）')
    d = sp.add_parser('diff'); d.add_argument('old'); d.add_argument('new'); d.add_argument('--expect', help='计划改动的页（新页码），如 3,7-9')
    n = sp.add_parser('notes'); n.add_argument('file'); n.add_argument('--out'); n.add_argument('--lang', default='zh', choices=['zh', 'en'])
    k = sp.add_parser('pack'); k.add_argument('file'); k.add_argument('--add', nargs='*', help='随包的其他文件或目录（PDF、讲稿、报告）')
    k.add_argument('--out', help='输出的 zip；缺省为 .pptx 上一级目录下的同名 zip')
    k.add_argument('--no-notes-ok', action='store_true', help='允许有页面没有备注')
    k.add_argument('--force', action='store_true', help='覆盖已存在的 zip')
    args = ap.parse_args()
    inputs = (args.files if args.cmd in ('audit', 'reuse') else
              [args.old, args.new] if args.cmd == 'diff' else [args.file])
    for path in inputs:
        if Path(path).suffix.lower() == '.potx':
            ap.error(f'{path} 是 PowerPoint 模板；请先在 PowerPoint 中另存为 .pptx 后再运行')
    {'inspect': inspect, 'render': render, 'check': check, 'audit': audit, 'reuse': reuse, 'diff': diff,
     'notes': notes, 'pack': pack}[args.cmd](args)


if __name__ == '__main__':
    main()
