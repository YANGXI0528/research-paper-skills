r"""matplotlib helpers for journal figures: ink cropping, legends under the axes, and checks.

Import from a plotting script (add this folder to sys.path or copy the file next to it):

    from figtools import use_fonts, check_mathtext, save_cropped, legend_below, report_overlaps, tight_axis, check_axes
    use_fonts()                          # Times New Roman text and math; use_fonts(cjk='SimSun') for Chinese figures
    assert not check_mathtext([r'\mathbf{x}_k^{\mathsf{T}}'])   # parse all math strings before drawing
    legend_below(fig, axes, handles, labels, ncol=3, frameon=False)
    tight_axis(ax, 'x'); tight_axis(ax, 'y', lo=0)   # limits on labelled ticks, no blank ends
    report_overlaps(fig)                 # prints overlapping texts / legend over data
    check_axes(fig)                      # prints axes whose ends carry no tick label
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
import matplotlib.font_manager
import matplotlib.pyplot as plt
import matplotlib.ticker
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


# step mantissas for tight_axis, with a small penalty for the less familiar ones
_STEPS = {1: 0, 2: 0, 2.5: 0.01, 5: 0, 3: 0.03, 4: 0.03, 6: 0.04}


def nice_ticks(dmin, dmax, nmin=4, nmax=8):
    """Evenly spaced round ticks whose first and last values enclose [dmin, dmax] most closely."""
    if not (np.isfinite(dmin) and np.isfinite(dmax)) or dmax <= dmin:
        raise ValueError(f'need finite dmin < dmax, got {dmin}, {dmax}')
    span, best = dmax - dmin, None
    for e in range(int(np.floor(np.log10(span))) - 2, int(np.floor(np.log10(span))) + 2):
        for m, penalty in _STEPS.items():
            step = m * 10.0 ** e
            a, b = np.floor(dmin / step + 1e-9), np.ceil(dmax / step - 1e-9)
            n = int(b - a) + 1
            if nmin <= n <= nmax:
                blank = ((b - a) * step - span) / span
                score = blank + penalty + 0.01 * max(0, n - 6)
                if best is None or score < best[0] - 1e-12:
                    best = (score, np.round(np.arange(n) * step + a * step, 12))
    if best is None:
        raise ValueError(f'no round ticks for [{dmin}, {dmax}] with {nmin}-{nmax} ticks')
    return best[1]


def _axis_data(ax, which):
    """Plotted values along one axis: lines, scatters, bars and fills; axhline/axvline spans are skipped."""
    k = 0 if which == 'x' else 1
    out = []
    for ln in ax.get_lines():
        if ln.get_visible() and ln.get_transform().contains_branch_seperately(ax.transData)[k]:
            out.append(np.asarray(ln.get_xdata() if k == 0 else ln.get_ydata(), float))
    for col in ax.collections:
        if not col.get_visible():
            continue
        off = np.ma.filled(np.ma.asarray(col.get_offsets(), float), np.nan)
        if col.get_offset_transform().contains_branch(ax.transData) and off.size:
            out.append(off.reshape(-1, 2)[:, k])
        elif col.get_transform().contains_branch_seperately(ax.transData)[k]:
            out += [q.vertices[:, k] for q in col.get_paths() if len(q.vertices)]
    for q in ax.patches:
        if q.get_visible() and q.get_transform().contains_branch_seperately(ax.transData)[k]:
            out.append(q.get_transform().transform_path(q.get_path()).transformed(
                ax.transData.inverted()).vertices[:, k])
    v = np.concatenate([np.ravel(a) for a in out]) if out else np.array([])
    return v[np.isfinite(v)]


def _tick_room(ax, which, a, b):
    """Number of tick labels that fit side by side on this axis, between 5 and 12."""
    box = ax.get_window_extent()
    size = matplotlib.font_manager.FontProperties(size=plt.rcParams[f'{which}tick.labelsize']).get_size_in_points()
    length = (box.width if which == 'x' else box.height) * 72 / ax.get_figure().dpi
    chars = max(len(f'{v:.3g}') for v in (a, b))
    room = size * (0.5 * chars + 0.6 if which == 'x' else 1.8)
    return int(np.clip(length // room + 1, 5, 12))


def tight_axis(ax, which='y', data=None, lo=None, hi=None, ticks=None, nmin=4, nmax=None):
    """End the axis on labelled ticks that enclose the data as closely as round values allow.

    data    values on this axis; default: everything already plotted (call after plotting)
    lo, hi  force an end, e.g. lo=0, or hi=100 for a percentage
    ticks   explicit tick values, e.g. the sampled settings [2, 3, 4, 5, 6]; the axis ends on the first and last
    nmax    most ticks allowed; default: as many labels as fit, so call after the figure size and layout are set
    Log axes use the 1-3-10 series (whole decades beyond three decades). For category axes set the
    limits to half a cell outside the first and last category instead.
    Markers sitting on an end are drawn whole (clip_on=False). Data beyond a forced end raises an error.
    """
    axis = ax.xaxis if which == 'x' else ax.yaxis
    v = _axis_data(ax, which) if data is None else np.asarray(data, float).ravel()
    v = v[np.isfinite(v)]
    log = axis.get_scale() == 'log'
    if log:
        v = v[v > 0]
    if ticks is None:
        if not v.size:
            raise ValueError('no data on this axis; pass data= or ticks=')
        a, b = (v.min() if lo is None else lo), (v.max() if hi is None else hi)
        if log:
            e = np.arange(np.floor(np.log10(a)) - 1, np.ceil(np.log10(b)) + 2)
            c = 10.0 ** e if np.log10(b / a) > 3 else np.sort(np.r_[10.0 ** e, 3 * 10.0 ** e])
            ticks = c[np.searchsorted(c, a * (1 + 1e-9), 'right') - 1: np.searchsorted(c, b * (1 - 1e-9)) + 1]
        else:
            ticks = nice_ticks(a, b, nmin, nmax or _tick_room(ax, which, a, b))
    ticks = np.asarray(ticks, float)
    tol = 1e-9 * max(abs(ticks[0]), abs(ticks[-1]))
    if v.size and (v.min() < ticks[0] - tol or v.max() > ticks[-1] + tol):
        raise ValueError(f'data [{v.min():g}, {v.max():g}] exceed the axis [{ticks[0]:g}, {ticks[-1]:g}]')
    axis.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
    if log:
        axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t, _: f'{t:g}')
                                 if 1e-3 <= ticks[0] and ticks[-1] <= 1e4 else matplotlib.ticker.LogFormatterMathtext())
        axis.set_minor_locator(matplotlib.ticker.NullLocator())
    (ax.set_xlim if which == 'x' else ax.set_ylim)(ticks[0], ticks[-1])
    for ln in ax.get_lines():
        ln.set_clip_on(False)
    for col in ax.collections:
        if isinstance(col, matplotlib.collections.PathCollection):
            col.set_clip_on(False)
    return ticks


def check_axes(fig, tol=0.005):
    """Print every axis whose end carries no tick label, inset axes included; returns the number of hits.

    Skipped: hidden axes, images, and category axes (text labels) that end half a cell outside.
    An end without a number leaves the reader a stretch of axis that cannot be read off.
    """
    fig.canvas.draw()
    todo, seen, hits = list(fig.axes), set(), 0
    while todo:
        ax = todo.pop(0)
        if id(ax) in seen:
            continue
        seen.add(id(ax))
        todo += ax.child_axes
        if not ax.get_visible() or not ax.axison or hasattr(ax, '_colorbar') or ax.name != 'rectilinear':
            continue
        for which, axis in (('x', ax.xaxis), ('y', ax.yaxis)):
            if not axis.get_visible():
                continue
            t = axis.get_transform()
            a, b = sorted(t.transform(np.asarray(axis.get_view_interval(), float)))
            # shared axes may hide their labels on inner panels: judge by the label text, not its visibility
            pairs = [(loc, text) for which_ticks in (False, True) for loc, text in
                     zip(axis.get_ticklocs(minor=which_ticks),
                         (axis.get_minor_formatter() if which_ticks else axis.get_major_formatter())
                         .format_ticks(axis.get_ticklocs(minor=which_ticks)))]
            if not pairs:
                continue
            pos = t.transform(np.array([p[0] for p in pairs], float))
            keep = [(q, p[1]) for q, p in zip(pos, pairs) if a - tol * (b - a) <= q <= b + tol * (b - a) and p[1].strip()]
            if not keep:
                if any(p[1].strip() for p in pairs):
                    print(f'axis without labelled ticks: {which} of {ax.get_title() or ax.get_ylabel() or "axes"!r}')
                    hits += 1
                continue
            q = np.array([k[0] for k in keep])
            left, right = (q.min() - a) / (b - a), (b - q.max()) / (b - a)
            if any(_is_word(k[1]) for k in keep):
                cell = np.diff(np.sort(q)).min() / (b - a) if len(q) > 1 else 1
                if max(left, right) <= 0.75 * cell + tol:
                    continue
            for side, gap in (('low', left), ('high', right)):
                if gap > tol:
                    name = ax.get_xlabel() if which == 'x' else ax.get_ylabel()
                    print(f'{which} axis {name!r}: {gap:.0%} blank at the {side} end, '
                          f'limits {tuple(float(f"{x:.6g}") for x in axis.get_view_interval())}')
                    hits += 1
    print(f'{hits} axis end(s) without a labelled tick.')
    return hits


def _is_word(label):
    import re
    s = re.sub(r'\\(?:mathdefault|mathrm|times|cdot)|[\s${}^_.,+\-−×⋅0-9eE%]', '', label)
    return bool(s)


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
