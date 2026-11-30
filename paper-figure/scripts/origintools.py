"""OriginLab Origin helpers for figure scripts driven from external Python (route E).

Origin runs hidden through originpro; the script, data and any graph template stay in the
figure's draft folder, so the figure can be regenerated like the matplotlib route.

    import sys; sys.path.insert(0, r'<skills>/paper-figure/scripts')
    from origintools import origin_session, style_graph, place_legend, export

    with origin_session() as op:                       # starts Origin hidden; always exits
        wks = op.new_sheet('w')
        wks.from_list(0, t, 'Time')
        wks.from_list(1, v, '抗饱和PI')                 # long name becomes the legend entry
        gp = op.new_graph(template='line')              # or a project template: template=r'...\\style.otpu'
        gl = gp[0]
        gl.add_plot(wks, coly=1, colx=0).color = '#0079BA'
        gl.set_xlim(0, 10, 2); gl.set_ylim(0, 2.5, 0.5)
        gl.axis('x').title = r'时间 \\i(t) (s)'
        style_graph(gl, width_in=6.0, gp=gp)            # sizes as they will appear at 6 in wide
        place_legend(gl, 0.75, 0.25)                    # legend centre in axis fractions
        export(gp, 'figs/antiwindup', formats=('pdf', 'png'))

Fonts: text objects use Times New Roman; Chinese characters fall back to SimSun through Windows
font linking, which gives the usual Times New Roman + 宋体 pairing of Chinese figures. Origin's
in-text font escape (\\f:) is not applied when text is set through originpro, so a label holds one
base font. In exported PDFs the SimSun glyphs may be listed under the base font's name; judge the
glyphs on the rendered image.
Text markup: Origin rich text, e.g. \\i(t) italic, \\+(2) superscript, \\-(k) subscript.
Origin handles one job at a time: run Origin scripts one after another, not in parallel.

Requires Origin 2021 or newer with a licence, `pip install originpro` (pulls OriginExt),
PyMuPDF and Pillow for cropping.
"""
import contextlib
from pathlib import Path

@contextlib.contextmanager
def origin_session(show=False):
    """Start Origin through originpro and make sure it exits, also after an error."""
    import originpro as op
    try:
        op.set_show(show)
        yield op
    finally:
        op.exit()


def page_width_in(gp=None):
    """Page width in inches of gp, or of the active graph page."""
    import originpro as op
    if gp is not None:
        gp.activate()
    return op.lt_float('page.width') / op.lt_float('page.resx')


def style_graph(gl, width_in=None, gp=None, latin='Times New Roman', tick_pt=16, title_pt=18, legend_pt=16, line_pt=2.0):
    """Latin font for tick labels, axis titles and legend; sizes and line width as seen at the final width.

    width_in: width of the figure where it will be used (slide content area, journal column).
    Origin sizes text relative to its page, so the sizes are scaled by page width / width_in.
    gp: the layer's graph page; omitted, the active graph page is used.
    """
    k = page_width_in(gp) / width_in if width_in else 1.0
    t, h, g = round(tick_pt * k), round(title_pt * k), round(legend_pt * k)
    for c in (f'layer.x.label.font=font({latin}); layer.y.label.font=font({latin});',
              f'layer.x.label.pt={t}; layer.y.label.pt={t};',
              f'xb.font=font({latin}); yl.font=font({latin}); xb.fsize={h}; yl.fsize={h};',
              f'legend.font=font({latin}); legend.fsize={g};'):
        gl.lt_exec(c)
    if line_pt:
        for p in gl.plot_list():
            p.set_cmd(f'-w {int(line_pt * k * 500)}')  # Origin line width unit: 1/500 pt


def place_legend(gl, x, y, frame=False):
    """Put the legend centre at (x, y) given as fractions of the axis ranges; no frame by default."""
    gl.lt_exec(f'legend.x = layer.x.from + {x} * (layer.x.to - layer.x.from);'
               f'legend.y = layer.y.from + {y} * (layer.y.to - layer.y.from);')
    if not frame:
        gl.lt_exec('legend.background = 0;')


def _ink_box(gray, white=245):
    import numpy as np
    ys, xs = np.nonzero(np.asarray(gray) < white)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def crop_pdf(path, pad_pt=1.5):
    """Crop a one-page PDF to its ink plus pad_pt on every side; the content stays vector."""
    import pymupdf
    src = pymupdf.open(stream=Path(path).read_bytes(), filetype='pdf')  # in memory, so the file can be overwritten
    page = src[0]
    zoom = 4
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    import numpy as np
    gray = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    x0, y0, x1, y1 = _ink_box(gray)
    r = pymupdf.Rect(x0 / zoom - pad_pt, y0 / zoom - pad_pt, x1 / zoom + pad_pt, y1 / zoom + pad_pt) & page.rect
    out = pymupdf.open()
    p = out.new_page(width=r.width, height=r.height)
    p.show_pdf_page(p.rect, src, 0, clip=r)
    src.close()
    out.save(path)


def crop_png(path, pad_pt=1.5, dpi=300):
    from PIL import Image
    im = Image.open(path).convert('RGB')
    x0, y0, x1, y1 = _ink_box(im.convert('L'))
    pad = round(pad_pt / 72 * dpi)
    im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(path)


def export(gp, stem, formats=('pdf', 'png'), dpi=300, crop=True):
    """Export the graph page; PDF and PNG are cropped to the ink with a uniform 1.5 pt margin.

    PNG resolution is dpi at the page's own size. EMF (for PowerPoint) is exported uncropped.
    """
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    w_px = round(page_width_in(gp) * dpi)
    files = []
    for ext in formats:
        f = str(stem.with_suffix('.' + ext))
        gp.save_fig(f, type=ext, replace=True, **({'width': w_px} if ext == 'png' else {}))
        if crop and ext == 'pdf':
            crop_pdf(f)
        elif crop and ext == 'png':
            crop_png(f, dpi=dpi)
        files.append(f)
    return files
