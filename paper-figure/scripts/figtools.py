r"""matplotlib helpers for journal figures: ink cropping, legends under the axes, and checks.

Import from a plotting script (add this folder to sys.path or copy the file next to it):

    from figtools import use_fonts, check_mathtext, save_cropped, legend_below, report_overlaps
    use_fonts()                          # Times New Roman text and math; use_fonts(cjk='SimSun') for Chinese figures
    assert not check_mathtext([r'\mathbf{x}_k^{\mathsf{T}}'])   # parse all math strings before drawing
    legend_below(fig, axes, handles, labels, ncol=3, frameon=False)
    report_overlaps(fig)                 # prints overlapping texts / legend over data
    save_cropped(fig, 'out/fig_name')    # writes fig_name.pdf and fig_name.png

Command line check of a finished PDF (fonts, outer white margins, PNG preview):

    python figtools.py check fig.pdf [more.pdf ...] [--png-dir DIR]

    python figtools.py crop fig.pdf [more.pdf ...]    # single-page PDFs only, in place

Requires numpy and matplotlib; PDF operations also need PyMuPDF (pymupdf).
"""
import io
import sys
from pathlib import Path

import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox

PAD_IN = 1.5 / 72  # 1.5 pt on every side


def ink_bbox(fig, pad_in=PAD_IN, dpi=300, white=0.97):
    """Bounding box (inches) of the visible ink plus a uniform pad.

    bbox_inches='tight' keeps invisible artists (hidden axes, clipped lines, empty text)
    and can leave 10 pt or more of white margin; this box hugs what is actually drawn.
    """
    fig.canvas.draw()
    tb = fig.get_tightbbox(fig.canvas.get_renderer())
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=dpi, bbox_inches=tb)
    buf.seek(0)
    img = plt.imread(buf)
    ink = (img[..., :3] < white).any(axis=2)
    if img.shape[2] == 4:
        ink &= img[..., 3] > 0
    ys, xs = np.nonzero(ink)
    if not xs.size:
        raise ValueError('blank figure: no visible ink to crop')
    height = img.shape[0]
    x0 = tb.x0 + xs.min() / dpi
    x1 = tb.x0 + (xs.max() + 1) / dpi
    y0 = tb.y0 + (height - ys.max() - 1) / dpi
    y1 = tb.y0 + (height - ys.min()) / dpi
    return Bbox([[x0 - pad_in, y0 - pad_in], [x1 + pad_in, y1 + pad_in]])


def use_fonts(latin='Times New Roman', cjk=None, fontdir='C:/Windows/Fonts'):
    """Times New Roman for text, digits and math; optional CJK fallback for Chinese labels.

    English figures: use_fonts(). Chinese figures, for papers and slides alike: use_fonts(cjk='SimSun'),
    i.e. 宋体 with Times New Roman; pass another font only when a template requires it.
    Font files under fontdir are registered when present, so the names resolve on Windows.
    """
    from matplotlib import font_manager
    files = {'Times New Roman': ['times.ttf', 'timesi.ttf', 'timesbd.ttf', 'timesbi.ttf'],
             'Microsoft YaHei': ['msyh.ttc', 'msyhbd.ttc'], 'SimSun': ['simsun.ttc'], 'SimHei': ['simhei.ttf']}
    for name in (latin, cjk):
        for f in files.get(name, []):
            p = Path(fontdir) / f
            if p.exists():
                font_manager.fontManager.addfont(str(p))
    plt.rcParams.update({
        'font.family': [latin] + ([cjk] if cjk else []),
        'mathtext.fontset': 'custom', 'mathtext.rm': latin, 'mathtext.it': f'{latin}:italic',
        'mathtext.bf': f'{latin}:bold', 'mathtext.sf': latin, 'mathtext.cal': f'{latin}:italic',
        'mathtext.fallback': 'stix', 'axes.unicode_minus': True,
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none'})


def check_mathtext(exprs):
    """Parse every math string before drawing; returns [(expr, error)] for those matplotlib rejects.

    Typical rejects: braces omitted after \\mathsf, \\mathcal (write \\mathsf{T}); \\land (use \\wedge);
    environments such as \\begin{array} (split into separate lines or images).
    A string holding $...$ is laid out entirely by mathtext, whose fonts have no Chinese glyphs, so
    Chinese text and $...$ in one string is reported too: put them in separate text objects.
    """
    import re
    from matplotlib.mathtext import MathTextParser
    parser = MathTextParser('path')
    bad = []
    for e in exprs:
        if '$' in e and re.search(r'[㐀-鿿]', e):
            bad.append((e, 'Chinese text and $...$ in one string'))
            continue
        try:
            parser.parse(e if e.startswith('$') else f'${e}$')
        except ValueError as err:
            lines = [l.strip() for l in str(err).splitlines() if l.strip()]
            bad.append((e, lines[-1] if lines else 'parse error'))
    return bad


def save_cropped(fig, stem, png_dpi=300, formats=('pdf', 'png')):
    """Save every format with the same ink box so all figures share one outer margin."""
    box = ink_bbox(fig)
    for ext in formats:
        kw = {'dpi': png_dpi} if ext == 'png' else {}
        fig.savefig(f'{stem}.{ext}', bbox_inches=box, **kw)
    return box


def legend_below(fig, axes, *args, x=0.5, gap_pt=2.0, **kw):
    """Figure legend placed just under the lowest axis decoration (tick and axis labels).

    Call after the layout is final (subplots_adjust); the legend then never covers the
    x-axis label. Use ncol and the handle order to fill columns by meaning.
    """
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()
    y = min(inv.transform(ax.get_tightbbox(renderer))[0, 1] for ax in np.ravel(axes))
    y -= gap_pt / 72 / fig.get_figheight()
    kw.setdefault('borderaxespad', 0)
    kw.setdefault('borderpad', 0.1)
    return fig.legend(*args, loc='upper center', bbox_to_anchor=(x, y), **kw)


def _texts(fig):
    out = []
    for t in fig.findobj(matplotlib.text.Text):
        if t.get_visible() and t.get_text().strip() and t.get_figure() is fig:
            out.append(t)
    return out


def report_overlaps(fig, tol_px=0.5):
    """Print pairs of overlapping visible texts and legends that cover plotted points.

    A screening aid: every hit still needs a look at the rendered image, and a clean
    report does not replace that look (arrows hidden under markers, labels touching
    lines, and crowded regions are not detected).
    """
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    texts = _texts(fig)
    boxes = [t.get_window_extent(r).expanded(1, 1) for t in texts]
    hits = 0
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = boxes[i], boxes[j]
            if a.x0 < b.x1 - tol_px and b.x0 < a.x1 - tol_px and a.y0 < b.y1 - tol_px and b.y0 < a.y1 - tol_px:
                print(f'text overlap: {texts[i].get_text()!r} <-> {texts[j].get_text()!r}')
                hits += 1
    legends = [lg for lg in fig.findobj(matplotlib.legend.Legend) if lg.get_visible()]
    for lg in legends:
        lb = lg.get_window_extent(r)
        for ax in fig.axes:
            for line in ax.get_lines():
                if not line.get_visible() or len(line.get_xdata()) == 0:
                    continue
                pts = ax.transData.transform(np.c_[line.get_xdata(), line.get_ydata()])
                pts = pts[np.isfinite(pts).all(axis=1)]
                if line.get_linestyle() not in ('None', '', ' ') and len(pts) > 1:
                    # densify each segment so a legend over a long straight segment is caught
                    t = np.linspace(0, 1, 20)[:, None, None]
                    pts = (pts[:-1] + t * (pts[1:] - pts[:-1])).reshape(-1, 2)
                inside = ((pts[:, 0] > lb.x0) & (pts[:, 0] < lb.x1) & (pts[:, 1] > lb.y0) & (pts[:, 1] < lb.y1))
                if inside.any():
                    print(f'legend covers {int(inside.sum())} point(s) of line {line.get_label()!r}')
                    hits += 1
    print(f'{hits} overlap(s) flagged; check the rendered image as well.')
    return hits


def _font_embedded(doc, xref, subtype):
    if not xref:
        return False
    if subtype != 'Type3':
        return bool(doc.extract_font(xref)[3])
    # Type 3 glyphs are PDF drawing streams, not an extractable font file.
    import re
    kind, procs = doc.xref_get_key(xref, 'CharProcs')
    if kind == 'xref':
        procs = doc.xref_object(int(procs.split()[0]))
    refs = re.findall(r'/[^\s/<>]+\s+(\d+)\s+\d+\s+R\b', procs)
    return bool(refs) and all(doc.xref_is_stream(int(ref)) for ref in refs)


def check_pdf(path, png_dir=None, dpi=200):
    """Report first-page font resources and margins; return all names and margins (NaN if blank)."""
    import pymupdf
    with pymupdf.open(path) as doc:
        page = doc[0]
        count = len(doc)
        resources = {(f[0], f[2], f[3]) for f in page.get_fonts(full=True)}
        fonts = sorted({name for _, _, name in resources})
        embedded, referenced = set(), set()
        for xref, subtype, name in resources:
            group = embedded if _font_embedded(doc, xref, subtype) else referenced
            group.add(name or f'unnamed (xref {xref})')
        pix = page.get_pixmap(dpi=dpi)
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
        ink = (img < 247).any(axis=2)
        ys, xs = np.nonzero(ink)
        k = 72 / dpi
        if xs.size:
            margins = dict(left=xs.min() * k, right=(pix.width - 1 - xs.max()) * k,
                           top=ys.min() * k, bottom=(pix.height - 1 - ys.max()) * k)
        else:
            margins = dict.fromkeys(('left', 'right', 'top', 'bottom'), float('nan'))
        size = (page.rect.width, page.rect.height)
        if png_dir:
            Path(png_dir).mkdir(parents=True, exist_ok=True)
            pix.save(str(Path(png_dir) / (Path(path).stem + '.png')))
    scope = f' (page 1 of {count} only)' if count > 1 else ''
    print(f'{path}: {size[0]:.0f} x {size[1]:.0f} pt{scope}')
    print('  fonts: ' + ', '.join(fonts))
    print('  embedded fonts: ' + (', '.join(sorted(embedded)) or '(none)'))
    print('  referenced fonts (not embedded): ' + (', '.join(sorted(referenced)) or '(none)'))
    print('  margins (pt): ' + (', '.join(f'{k}={v:.1f}' for k, v in margins.items())
                                if xs.size else 'undefined (blank page)'))
    return fonts, margins


def crop_pdf(path, pad_pt=1.5, out=None):
    """把单页 PDF 按着色像素裁剪，四周留 pad_pt；内容保持矢量。用于 PowerPoint、Visio 等导出的整页 PDF。"""
    import pymupdf
    with pymupdf.open(stream=Path(path).read_bytes(), filetype='pdf') as src:
        if len(src) != 1:
            raise ValueError(f'{path}: crop requires a single-page PDF (found {len(src)} pages)')
        page = src[0]
        zoom = 4
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
        gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
        ys, xs = np.nonzero(gray < 247)
        if not xs.size:
            raise ValueError(f'{path}: blank page, no visible ink to crop')
        r = pymupdf.Rect(xs.min() / zoom - pad_pt, ys.min() / zoom - pad_pt,
                         (xs.max() + 1) / zoom + pad_pt, (ys.max() + 1) / zoom + pad_pt) & page.rect
        with pymupdf.open() as dst:
            p = dst.new_page(width=r.width, height=r.height)
            p.show_pdf_page(p.rect, src, 0, clip=r)
            dst.save(str(out or path))
    print(f'{out or path}: 裁剪为 {r.width:.0f} x {r.height:.0f} pt')


if __name__ == '__main__':
    import argparse
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description='Check figure PDFs or crop single-page PDFs in place.')
    parser.add_argument('command', choices=('check', 'crop'))
    parser.add_argument('pdf', nargs='+')
    parser.add_argument('--png-dir', help='directory for PNG previews (check only)')
    args = parser.parse_intermixed_args()
    if args.command == 'crop' and args.png_dir is not None:
        parser.error('--png-dir is only valid with check')
    try:
        for path in args.pdf:
            if args.command == 'crop':
                crop_pdf(path)
            else:
                check_pdf(path, args.png_dir)
    except (ValueError, OSError) as err:
        parser.exit(1, f'{parser.prog}: {err}\n')
