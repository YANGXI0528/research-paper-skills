"""在模板上生成幻灯片的常用操作（python-pptx）。在生成脚本中导入：

    import sys; sys.path.insert(0, r'<技能目录>/scripts'); from slidekit import *
    prs = open_template('模板副本.pptx', keep=[])       # 打开模板；keep 为要保留的原有页序号（从 1 起），其余删除
    s = add_slide(prs, '标题和内容')                   # 按版式名或序号加页
    set_text(s.shapes.title, '结论式标题', size=28, bold=True)
    add_text(s, '要点一\n要点二', box=(0.6, 1.4, 6.0, 4.5), size=20, bullets=True)
    add_picture(s, 'fig.png', box=(6.8, 1.4, 6.0, 4.5))  # 按框等比缩放并居中
    add_cite(s, 'Rajamani, Vehicle Dynamics and Control, Springer, 2012')   # 页脚出处
    set_notes(s, '讲稿……')
    prs.save('out.pptx')

尺寸单位为英寸；颜色为 'RRGGBB'。

概念图用页面原生元素画，放映前仍可在 PowerPoint 中改字、改色：

    box = add_shape(s, 'round', (1.0, 2.0, 2.6, 1.0), fill='E7F2F9', line='0079BA', text='Python 服务', size=20)
    add_line(s, (3.6, 2.5), (4.6, 2.5), color='0079BA', end='arrow')      # end：None、'arrow'（终点）、'both'（两端）
    add_icon(s, 'server', (1.2, 2.2, 0.6, 0.6), color='0079BA')            # 图标库中的图标名或 SVG 路径 → 可改色的形状
    add_label(s, '跟踪控制', (6.1, 3.2, 1.3, 0.34), target=(6.4, 3.9))      # 叠在图片上的标签，带引线
    add_button(s, '▶ 播放录屏', (9.0, 5.6, 2.4, 0.5), '视频/demo.mp4')      # 整个形状可点击，文字颜色不变
    hide_slide(s)                                                          # 放映时隐藏（答疑备用页）

字体：每段文字同时写西文字体（a:latin、a:cs）与中文字体（a:ea），默认 Times New Roman 与微软雅黑；
模板规定了其他字体时，在脚本开头调用一次 set_fonts(latin=..., ea=...)，或在单次调用中传 latin=、font=。
"""
import copy
import io
import math
import os
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

__all__ = ['open_template', 'add_slide', 'duplicate_slide', 'import_slide', 'delete_slide', 'set_text', 'add_text',
           'add_picture', 'add_cite', 'add_video_link', 'set_notes', 'set_box', 'set_fonts', 'layout_by_name',
           'add_shape', 'add_line', 'add_label', 'add_button', 'add_icon', 'icon_path', 'hide_slide']

FONTS = {'latin': 'Times New Roman', 'ea': '微软雅黑'}
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'


def set_fonts(latin=None, ea=None):
    """设定本次生成的默认字体：latin 为西文、数字与公式变量，ea 为中文。"""
    if latin:
        FONTS['latin'] = latin
    if ea:
        FONTS['ea'] = ea


def open_template(path, keep=None):
    prs = Presentation(path)
    if keep is not None:
        keep = set(keep)
        for i in range(len(prs.slides), 0, -1):
            if i not in keep:
                delete_slide(prs, i)
    return prs


def layout_by_name(prs, name):
    if isinstance(name, int):
        return prs.slide_layouts[name]
    for m in prs.slide_masters:
        for lay in m.slide_layouts:
            if lay.name == name:
                return lay
    raise KeyError(f'无此版式：{name}；可用：{[l.name for m in prs.slide_masters for l in m.slide_layouts]}')


def add_slide(prs, layout=0):
    return prs.slides.add_slide(layout_by_name(prs, layout))


def delete_slide(prs, index):
    """删除第 index 页（从 1 起）。"""
    sldIdLst = prs.slides._sldIdLst
    sid = sldIdLst[index - 1]
    prs.part.drop_rel(sid.rId)
    sldIdLst.remove(sid)
    # 余下各页按顺序重新命名部件：否则新加的页会与保留页重名（slide4.xml 出现两次），文件打不开
    prs.part.rename_slide_parts([x.rId for x in sldIdLst])


def _remap_rids(dst, remap):
    if not remap:
        return
    for el in dst.shapes._spTree.iter():
        for k, v in list(el.attrib.items()):
            if k.startswith(_R) and v in remap:
                el.set(k, remap[v])


def _copy_shapes(src, dst):
    for sh in list(dst.shapes):
        sh._element.getparent().remove(sh._element)
    for sh in src.shapes:
        dst.shapes._spTree.append(copy.deepcopy(sh._element))


def _copy_slide_metadata(src, dst, notes=True):
    show = src._element.get('show')
    if show is not None:
        dst._element.set('show', show)
    if notes and src.has_notes_slide:
        frame = src.notes_slide.notes_text_frame
        if frame is not None:
            if dst.notes_slide.notes_placeholder is None:
                dst.notes_slide.shapes.clone_placeholder(src.notes_slide.notes_placeholder)
            set_notes(dst, frame.text)  # 只复制讲稿文字，新页拥有独立的备注部件


def duplicate_slide(prs, index):
    """复制同一文件中第 index 页（从 1 起）到末尾，保留放映状态、备注正文和图片关系。适合复用模板中做好的页（如目录页、分节页）。"""
    src = prs.slides[index - 1]
    dst = prs.slides.add_slide(src.slide_layout)
    _copy_shapes(src, dst)
    remap = {}
    for rel in src.part.rels.values():
        if 'notesSlide' in rel.reltype or 'slideLayout' in rel.reltype:
            continue
        if rel.is_external:
            new = dst.part.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref)
        else:
            new = dst.part.rels.get_or_add(rel.reltype, rel._target)
        if new != rel.rId:
            remap[rel.rId] = new
    _remap_rids(dst, remap)
    _copy_slide_metadata(src, dst)
    return dst


def import_slide(prs, src_slide, layout=None, notes=True):
    """把另一个文件中的一页复制到 prs 末尾，保留放映状态；notes=False 时不复制备注正文。

    图片按内容重新登记到 prs 的包内，同一张图在包内只存一份；超链接照搬。
    版式按 src 的版式名在 prs 中查找，找不到时用 layout（名或序号）。图表、嵌入媒体等其他关系不支持，遇到时报错。
    """
    try:
        lay = layout_by_name(prs, src_slide.slide_layout.name)
    except KeyError:
        if layout is None:
            raise
        lay = layout_by_name(prs, layout)
    dst = prs.slides.add_slide(lay)
    _copy_shapes(src_slide, dst)
    remap = {}
    for rel in src_slide.part.rels.values():
        if 'notesSlide' in rel.reltype or 'slideLayout' in rel.reltype:
            continue
        if rel.is_external:
            new = dst.part.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref)
        elif rel.reltype.endswith('/image'):
            _, new = dst.part.get_or_add_image_part(io.BytesIO(rel._target.blob))
        else:
            raise ValueError(f'import_slide 不支持的关系类型：{rel.reltype}')
        if new != rel.rId:
            remap[rel.rId] = new
    _remap_rids(dst, remap)
    _copy_slide_metadata(src_slide, dst, notes)
    return dst


def set_box(shape, box):
    """一次写入位置与尺寸（英寸）。占位符只改其中一项时，其余项仍继承版式，常导致文字变竖排或跑出页面。"""
    x, y, w, h = box
    shape.left, shape.top, shape.width, shape.height = Inches(x), Inches(y), Inches(w), Inches(h)
    return shape


def _set_face(rPr, tag, face, after):
    el = rPr.find(qn(tag))
    if el is None:
        el = rPr.makeelement(qn(tag), {})
        prev = rPr.find(qn(after)) if after else None
        if prev is not None:
            prev.addnext(el)
        else:
            rPr.append(el)
    el.set('typeface', face)


def _style_run(run, size=None, bold=None, color=None, font=None, latin=None):
    f = run.font
    if size:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if color:
        f.color.rgb = RGBColor.from_string(color)
    lat, ea = latin or FONTS['latin'], font or FONTS['ea']
    f.name = lat  # a:latin
    rPr = run._r.get_or_add_rPr()
    _set_face(rPr, 'a:ea', ea, 'a:latin')
    _set_face(rPr, 'a:cs', lat, 'a:ea')


def set_text(shape, text, size=None, bold=None, color=None, font=None, align=None, bullets=False, latin=None):
    """整框替换文字；text 中的换行分段。font 为中文字体，latin 为西文字体，缺省取 set_fonts 的设定。"""
    tf = shape.text_frame
    tf.clear()
    for i, line in enumerate(text.split('\n')):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run()
        r.text = line
        _style_run(r, size, bold, color, font, latin)
        if align:
            from pptx.enum.text import PP_ALIGN
            p.alignment = getattr(PP_ALIGN, align.upper())
        if bullets:
            pPr = p._p.get_or_add_pPr()
            for t in ('a:buNone', 'a:buChar', 'a:buAutoNum'):
                for el in pPr.findall(qn(t)):
                    pPr.remove(el)
            bu = pPr.makeelement(qn('a:buChar'), {'char': '•'})
            pPr.append(bu)
            pPr.set('marL', '285750'); pPr.set('indent', '-285750')
    return shape


def add_text(slide, text, box, size=20, bold=False, color=None, font=None, align=None, bullets=False, wrap=True, latin=None):
    x, y, w, h = box
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tb.text_frame.word_wrap = wrap
    return set_text(tb, text, size, bold, color, font, align, bullets, latin)


def add_picture(slide, path, box):
    """把图片按框等比缩放并居中放入。"""
    from PIL import Image
    x, y, w, h = box
    with Image.open(path) as im:
        iw, ih = im.size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    return slide.shapes.add_picture(str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))


def add_cite(slide, text, prs=None, size=12, color='777777', font=None, margin=0.5):
    """页面底部左侧的出处注。"""
    W = (prs.slide_width if prs else slide.part.package.presentation_part.presentation.slide_width) / 914400
    H = (prs.slide_height if prs else slide.part.package.presentation_part.presentation.slide_height) / 914400
    return add_text(slide, text, (margin, H - 0.45, W - 2 * margin - 1.5, 0.35), size=size, color=color, font=font)


def add_video_link(slide, cover, target, box, label='▶ 播放视频', size=18, color='1F4E79'):
    """放视频封面图与链接文字，点击后用系统播放器打开视频；视频不嵌入 .pptx。

    cover：视频中截取的代表帧；target：相对 .pptx 所在目录的路径（如 '视频/3-35_调度.mp4'）。
    封面图放进 box 上部，链接文字放在图下方 0.45 in 内。
    """
    x, y, w, h = box
    pic = add_picture(slide, cover, (x, y, w, h - 0.5))
    pic.click_action.hyperlink.address = target
    tb = add_text(slide, label, (x, y + h - 0.45, w, 0.4), size=size, color=color, align='center')
    tb.click_action.hyperlink.address = target  # 链接挂在文本框上；挂在文字上会被 PowerPoint 改成超链接配色
    return pic


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def hide_slide(slide, hidden=True):
    """放映时隐藏这一页（答疑备用页）；逐页渲染 PNG 保留它，PowerPoint 默认导出的 PDF 不保留。"""
    if hidden:
        slide._element.set('show', '0')
    else:
        slide._element.attrib.pop('show', None)


# ---------------- 概念图：形状、连线、标签、图标 ----------------

_SHAPES = {'rect': 'RECTANGLE', 'round': 'ROUNDED_RECTANGLE', 'ellipse': 'OVAL', 'diamond': 'DIAMOND',
           'hexagon': 'HEXAGON', 'chevron': 'CHEVRON', 'pentagon': 'PENTAGON', 'cylinder': 'CAN',
           'parallelogram': 'PARALLELOGRAM', 'triangle': 'ISOSCELES_TRIANGLE', 'cloud': 'CLOUD',
           'document': 'FLOWCHART_DOCUMENT', 'cube': 'CUBE'}
_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def _paint(shape, fill, line, width, dash=False):
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor.from_string(fill)
    elif hasattr(shape, 'fill'):  # 连接线没有填充
        shape.fill.background()
    if line:
        shape.line.color.rgb = RGBColor.from_string(line)
        shape.line.width = Pt(width)
        if dash:
            from pptx.enum.dml import MSO_LINE_DASH_STYLE
            shape.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        shape.line.fill.background()


def add_shape(slide, kind, box, fill=None, line='1F4E79', width=1.25, dash=False, text=None, size=18, bold=False,
              color=None, font=None, align='center', radius=0.12, latin=None):
    """加一个形状（kind 见 _SHAPES：rect、round、ellipse、diamond、hexagon、chevron、cylinder、document、cube 等）。

    fill、line 为 'RRGGBB'，传 None 即无填充、无边线；text 写在形状内，垂直居中，内边距收紧，
    换行处分段。阴影关闭。radius 只对 round 有效（圆角占短边的比例）。
    """
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR
    x, y, w, h = box
    sh = slide.shapes.add_shape(getattr(MSO_SHAPE, _SHAPES[kind]), Inches(x), Inches(y), Inches(w), Inches(h))
    if kind == 'round':
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    _paint(sh, fill, line, width, dash)
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    if text:
        set_text(sh, text, size, bold, color or '262626', font, align, latin=latin)
    return sh


def add_line(slide, p1, p2, color='1F4E79', width=1.5, end=None, dash=False, elbow=False):
    """从 p1 到 p2 画一条线（英寸坐标）。end：None 无箭头；'arrow' 箭头在终点 p2；'both' 两端都有箭头。

    先按语义定画法：有方向的关系才用箭头，「对应」「相同」用无箭头的线；虚线留给规划中或可选的关系。
    elbow=True 画直角折线。
    """
    from pptx.enum.shapes import MSO_CONNECTOR
    kind = MSO_CONNECTOR.ELBOW if elbow else MSO_CONNECTOR.STRAIGHT
    cn = slide.shapes.add_connector(kind, Inches(p1[0]), Inches(p1[1]), Inches(p2[0]), Inches(p2[1]))
    cn.shadow.inherit = False
    _paint(cn, None, color, width, dash)
    ln = cn.line._get_or_add_ln()
    for tag in ('headEnd', 'tailEnd'):
        for el in ln.findall(_A + tag):
            ln.remove(el)
    # 顺序固定为 headEnd（起点）在前、tailEnd（终点）在后；顺序反了 PowerPoint 只画出一端
    if end == 'both':
        ln.append(ln.makeelement(_A + 'headEnd', {'type': 'triangle', 'w': 'med', 'len': 'med'}))
    if end in ('arrow', 'both'):
        ln.append(ln.makeelement(_A + 'tailEnd', {'type': 'triangle', 'w': 'med', 'len': 'med'}))
    return cn


def add_label(slide, text, box, target=None, size=16, fill='FFFFFF', line='1F4E79', color=None, bold=True, font=None):
    """叠在图片或截图上的标签：圆角底框加文字；给出 target（英寸坐标）时，从标签边缘引一条细线指向它。

    生图模型出的图不带字、截图缩小后原有文字看不清时，用它在页面上标注，字体与全篇一致。
    """
    x, y, w, h = box
    sh = add_shape(slide, 'round', box, fill=fill, line=line, width=0.75, text=text, size=size, bold=bold,
                   color=color, font=font, radius=0.25)
    if target is not None:
        tx, ty = target
        px = min(max(tx, x), x + w)
        py = min(max(ty, y), y + h)
        if (px, py) != (tx, ty):
            add_line(slide, (px, py), (tx, ty), color=line, width=0.75)
    return sh


def add_button(slide, text, box, target, fill='1F4E79', color='FFFFFF', size=18, bold=True, font=None):
    """可点击的按钮：链接挂在形状上，文字颜色保持不变。target 为相对路径（视频、文档）或网址。"""
    sh = add_shape(slide, 'round', box, fill=fill, line=None, text=text, size=size, bold=bold, color=color,
                   font=font, radius=0.2)
    sh.click_action.hyperlink.address = target
    return sh


# ---- SVG 图标 → 页面形状 ----

_NUM = re.compile(r'[\s,]*([-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?)')
_FLAG = re.compile(r'[\s,]*([01])')
_CMD = re.compile(r'[\s,]*([MmZzLlHhVvCcSsQqTtAa])')


def _arc(x0, y0, rx, ry, phi, large, sweep, x1, y1):
    """SVG 椭圆弧（端点参数）转成折线点，不含起点。"""
    if rx == 0 or ry == 0 or (x0, y0) == (x1, y1):
        return [(x1, y1)]
    rx, ry, phi = abs(rx), abs(ry), math.radians(phi)
    c, s = math.cos(phi), math.sin(phi)
    dx, dy = (x0 - x1) / 2, (y0 - y1) / 2
    xp, yp = c * dx + s * dy, -s * dx + c * dy
    lam = xp * xp / (rx * rx) + yp * yp / (ry * ry)
    if lam > 1:
        rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * yp * yp - ry * ry * xp * xp
    k = math.sqrt(max(0.0, num / (rx * rx * yp * yp + ry * ry * xp * xp)))
    if large == sweep:
        k = -k
    cxp, cyp = k * rx * yp / ry, -k * ry * xp / rx
    cx, cy = c * cxp - s * cyp + (x0 + x1) / 2, s * cxp + c * cyp + (y0 + y1) / 2
    a0 = math.atan2((yp - cyp) / ry, (xp - cxp) / rx)
    a1 = math.atan2((-yp - cyp) / ry, (-xp - cxp) / rx)
    da = a1 - a0
    if sweep and da < 0:
        da += 2 * math.pi
    elif not sweep and da > 0:
        da -= 2 * math.pi
    n = max(2, math.ceil(abs(da) / (math.pi / 16)))
    out = []
    for i in range(1, n + 1):
        t = a0 + da * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        out.append((c * ex - s * ey + cx, s * ex + c * ey + cy))
    out[-1] = (x1, y1)
    return out


def _flatten_path(d, steps=14):
    """SVG path 的 d 属性 → [(点列, 是否闭合)]；曲线与圆弧取成折线。"""
    subs, cur, pos = [], None, 0
    x = y = sx = sy = 0.0
    cmd, ctrl = None, None  # ctrl：(上一段命令类型, 控制点)，供 S、T 取对称点

    def num():
        nonlocal pos
        m = _NUM.match(d, pos)
        if not m:
            raise ValueError(f'SVG path 在位置 {pos} 处缺少数字：{d[max(0, pos - 12):pos + 12]!r}')
        pos = m.end()
        return float(m.group(1))

    def flag():
        nonlocal pos
        m = _FLAG.match(d, pos)
        if not m:
            raise ValueError(f'SVG path 在位置 {pos} 处缺少圆弧标志位')
        pos = m.end()
        return int(m.group(1))

    def put(pts):
        nonlocal cur
        if cur is None:
            cur = [[(x0, y0)], False]
            subs.append(cur)
        cur[0].extend(pts)

    while True:
        m = _CMD.match(d, pos)
        if m:
            cmd, pos = m.group(1), m.end()
            if cmd in 'Zz':
                if cur is not None:
                    cur[1] = True
                x, y, cur, ctrl = sx, sy, None, None
                continue
        elif cmd is None or cmd in 'Zz' or not _NUM.match(d, pos):
            break
        rel, c = cmd.islower(), cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        x0, y0 = x, y
        if c == 'M':
            x, y = ox + num(), oy + num()
            sx, sy = x, y
            cur = [[(x, y)], False]
            subs.append(cur)
            cmd, ctrl = ('l' if rel else 'L'), None
            continue
        if c == 'L':
            x, y = ox + num(), oy + num()
            put([(x, y)])
            ctrl = None
        elif c == 'H':
            x = ox + num()
            put([(x, y)])
            ctrl = None
        elif c == 'V':
            y = oy + num()
            put([(x, y)])
            ctrl = None
        elif c in 'CS':
            if c == 'C':
                c1 = (ox + num(), oy + num())
            else:
                c1 = (2 * x - ctrl[1][0], 2 * y - ctrl[1][1]) if ctrl and ctrl[0] == 'C' else (x, y)
            c2 = (ox + num(), oy + num())
            x, y = ox + num(), oy + num()
            put([((1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * c1[0] + 3 * (1 - t) * t * t * c2[0] + t ** 3 * x,
                  (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * c1[1] + 3 * (1 - t) * t * t * c2[1] + t ** 3 * y)
                 for t in (i / steps for i in range(1, steps + 1))])
            ctrl = ('C', c2)
        elif c in 'QT':
            if c == 'Q':
                c1 = (ox + num(), oy + num())
            else:
                c1 = (2 * x - ctrl[1][0], 2 * y - ctrl[1][1]) if ctrl and ctrl[0] == 'Q' else (x, y)
            x, y = ox + num(), oy + num()
            put([((1 - t) ** 2 * x0 + 2 * (1 - t) * t * c1[0] + t * t * x,
                  (1 - t) ** 2 * y0 + 2 * (1 - t) * t * c1[1] + t * t * y)
                 for t in (i / steps for i in range(1, steps + 1))])
            ctrl = ('Q', c1)
        elif c == 'A':
            rx, ry, phi = num(), num(), num()
            large, sweep = flag(), flag()
            x, y = ox + num(), oy + num()
            put(_arc(x0, y0, rx, ry, phi, large, sweep, x, y))
            ctrl = None
    return [(pts, closed) for pts, closed in subs if len(pts) > 1]


def _svg_subpaths(path):
    """读 SVG 文件，返回 (viewBox, 子路径列表, 根元素属性)。支持 path、line、polyline、polygon、rect、circle、ellipse。"""
    from lxml import etree
    root = etree.parse(str(path), etree.XMLParser(resolve_entities=False, no_network=True)).getroot()
    vb = [float(v) for v in re.split(r'[\s,]+', root.get('viewBox', '').strip()) if v]
    if len(vb) != 4:
        vb = [0, 0, float(re.sub(r'[a-z%]+$', '', root.get('width', '24'))),
              float(re.sub(r'[a-z%]+$', '', root.get('height', '24')))]
    subs = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.split('}')[-1]
        if el.get('transform'):
            raise ValueError(f'{path}：<{tag}> 带 transform，add_icon 不处理变换；先在绘图软件中展开变换再用')
        g = lambda k, d=0.0: float(el.get(k, d))
        if tag == 'path':
            subs += _flatten_path(el.get('d', ''))
        elif tag == 'line':
            subs.append(([(g('x1'), g('y1')), (g('x2'), g('y2'))], False))
        elif tag in ('polyline', 'polygon'):
            v = [float(t) for t in re.split(r'[\s,]+', el.get('points', '').strip()) if t]
            subs.append((list(zip(v[0::2], v[1::2])), tag == 'polygon'))
        elif tag == 'rect':
            x, y, w, h = g('x'), g('y'), g('width'), g('height')
            r = min(float(el.get('rx', el.get('ry', 0))), w / 2, h / 2)
            if r > 0:
                d = (f'M{x + r} {y}H{x + w - r}A{r} {r} 0 0 1 {x + w} {y + r}V{y + h - r}A{r} {r} 0 0 1 {x + w - r} {y + h}'
                     f'H{x + r}A{r} {r} 0 0 1 {x} {y + h - r}V{y + r}A{r} {r} 0 0 1 {x + r} {y}Z')
                subs += _flatten_path(d)
            else:
                subs.append(([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True))
        elif tag in ('circle', 'ellipse'):
            rx = g('r') if tag == 'circle' else g('rx')
            ry = g('r') if tag == 'circle' else g('ry')
            cx, cy = g('cx'), g('cy')
            subs.append(([(cx + rx * math.cos(2 * math.pi * i / 48), cy + ry * math.sin(2 * math.pi * i / 48))
                          for i in range(48)], True))
    return vb, [s for s in subs if len(s[0]) > 1], root.attrib


def _profile_value(key):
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


def icon_path(name):
    """图标名（如 'server'）→ 图标库中的 SVG 路径；已是存在的文件路径时原样返回。

    图标库目录依次取环境变量 ICONLIB、config/profile.md 的 icon_library、参考图库（FIGLIB 或 figure_library）下的 icons/lucide。
    """
    p = Path(name)
    if p.is_file():
        return p
    base = os.environ.get('FIGLIB') or _profile_value('figure_library')
    icons = os.environ.get('ICONLIB') or _profile_value('icon_library') or (base and str(Path(base) / 'icons' / 'lucide'))
    if not icons:
        raise FileNotFoundError('未配置图标库：设环境变量 ICONLIB 或 FIGLIB，或在技能根目录 config/profile.md 填写 icon_library 或 figure_library')
    lib = Path(icons)
    q = lib / (p.name if p.suffix else p.name + '.svg')
    if not q.is_file():
        near = sorted(f.stem for f in lib.glob(f'*{p.stem.split("-")[0]}*.svg'))[:12] if lib.is_dir() else []
        raise FileNotFoundError(f'图标库 {lib} 中没有 {q.name}' + (f'；相近的有：{near}' if near else ''))
    return q


def add_icon(slide, svg, box, color='1F4E79', width=None, filled=None):
    """把 SVG 图标画成一个页面形状，按 box 等比缩放并居中；可在 PowerPoint 中改色、改线宽。

    svg 可以是文件路径，也可以是图标库中的图标名（如 'server'、'file-text'，见 icon_path）。
    适用于开源图标库的单色线条图标或填充图标（24×24 一类）。filled 缺省时按 SVG 根元素判断：
    fill="none" 的画线条，否则填充。width 为线宽（pt），缺省按图标原线宽随尺寸换算。
    曲线取成折线，图标尺寸下看不出差别；带 transform、渐变或多种颜色的 SVG 不适用，改用图片插入。
    """
    svg = icon_path(svg)
    vb, subs, attrs = _svg_subpaths(svg)
    if not subs:
        raise ValueError(f'{svg} 中没有可画的路径')
    x, y, w, h = box
    k = min(w / vb[2], h / vb[3])
    ox, oy = x + (w - vb[2] * k) / 2 - vb[0] * k, y + (h - vb[3] * k) / 2 - vb[1] * k
    emu = lambda px, py: (int(round(Inches(ox + px * k))), int(round(Inches(oy + py * k))))
    fb = None
    for pts, closed in subs:
        e = [emu(*p) for p in pts]
        if fb is None:
            fb = slide.shapes.build_freeform(e[0][0], e[0][1], scale=1.0)
        else:
            fb.move_to(*e[0])
        fb.add_line_segments(e[1:], close=closed)
    sh = fb.convert_to_shape()
    sh.shadow.inherit = False
    if filled is None:
        filled = attrs.get('fill', '') != 'none'
    if filled:
        _paint(sh, color, None, 0)
    else:
        if width is None:
            width = float(attrs.get('stroke-width', 2)) * k * 72
        _paint(sh, None, color, width)
        ln = sh.line._get_or_add_ln()
        ln.set('cap', 'rnd')
        for el in ln.findall(_A + 'round'):
            ln.remove(el)
        tail = [el for el in ln if el.tag in (_A + 'headEnd', _A + 'tailEnd')]
        (tail[0].addprevious if tail else ln.append)(ln.makeelement(_A + 'round', {}))
    return sh
