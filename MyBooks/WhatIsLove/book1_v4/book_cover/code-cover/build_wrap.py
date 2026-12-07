# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "uharfbuzz", "resvg-py", "pillow", "cairosvg", "pypdf", "segno"]
# ///
"""Build the print-ready full wrap (back + spine + front) of "What Is Love? God's Perfect Love".

Reuses build_cover.py (front) and build_back.py (back) unchanged; it runs them into a
temporary folder with 0.25 in bleed and stitches their PDFs and PNGs with a new spine.

Geometry: spine width follows BookPrintOnDemand's rule (template-calculator page, read 2026-12-07):
spine = paper factor * pages / 2 + 0.02 in, factor 0.00474 for Standard (60#) paper, 0.0031 for
Light Weight (40#). 384 pages on Standard = 0.932 in. --ppi overrides it with pages / ppi.
Bleed 0.25 in on the outside edges only, so the wrap is (6 + spine + 6 + 0.5) x 9.5 in
(the printer's FAQ: 12.5 in + spine wide). The spine shows the title only,
reading top to bottom (US), at least --spine-safe from each fold.

Usage:
  DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib uv run build_wrap.py [--pages 384] [--paper standard|light] [--ppi N] [--dpi 300]

Outputs (in --out): wrap-cover.png, wrap-cover-guides.png, wrap-cover.pdf
"""
import argparse, io, os, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_cover import text_path, defs, FONT_REG, CLOTH, CREAM  # noqa: E402

# BookPrintOnDemand caliper per leaf (two pages), in inches, from its template calculator
PAPER = {"standard": 0.00474, "light": 0.0031}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=int, default=384, help="page count (default 384)")
    ap.add_argument("--paper", choices=sorted(PAPER), default="standard",
                    help="BookPrintOnDemand paper: standard (60#, default) or light (40#)")
    ap.add_argument("--ppi", type=float, default=None,
                    help="pages per inch; overrides the printer rule with spine = pages / ppi")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--bleed", type=float, default=0.25)
    ap.add_argument("--safe", type=float, default=0.25, help="safe zone inside trim on the panels")
    ap.add_argument("--spine-safe", type=float, default=0.0625, help="min text gap from each spine fold")
    ap.add_argument("--title", default="What Is Love?")
    ap.add_argument("--out", default=str(HERE / "out"))
    o = ap.parse_args()
    import resvg_py, cairosvg
    from PIL import Image, ImageDraw
    from pypdf import PdfReader, PdfWriter, Transformation, PageObject

    px, bl = o.dpi, o.bleed
    sw = o.pages / o.ppi if o.ppi else PAPER[o.paper] * o.pages / 2 + 0.02
    TW, TH = 6.0, 9.0
    Wi, Hi = 2 * TW + sw + 2 * bl, TH + 2 * bl
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="wilwrap-"))
    env = dict(os.environ)
    run = lambda *a: subprocess.run([sys.executable, *a], check=True, env=env, cwd=HERE, stdout=subprocess.DEVNULL)
    run(str(HERE / "build_cover.py"), "--bleed", str(bl), "--dpi", str(px), "--out", str(tmp / "front"))
    run(str(HERE / "build_back.py"), "--bleed", str(bl), "--dpi", str(px), "--out", str(tmp / "back"))

    # spine: cloth + darkening to match the panels' vignetted edges, title rotated 90 deg (top to bottom)
    S, Hp = sw * px, Hi * px
    size = min(0.5 * S, 30 * px / 72)
    d, tw = text_path(o.title, FONT_REG, size, Hp / 2, 0, 0.04)
    asc, desc = 0.78 * size, 0.27 * size
    room = (S - (asc + desc)) / 2 / px
    if room < o.spine_safe:
        sys.exit(f"spine text too large: {room:.3f} in from folds")
    if tw > (TH - 2 * o.safe) * px:
        sys.exit("spine title too long")
    def sdoc(parts):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S:.0f}" height="{Hp:.0f}" viewBox="0 0 {S:.2f} {Hp:.2f}">'
                f'{defs(px)}' + "".join(parts) + "</svg>")
    full = f'x="0" y="0" width="{S}" height="{Hp}"'
    art = [f'<rect {full} fill="{CLOTH}"/>', f'<rect {full} filter="url(#cloth)"/>', f'<rect {full} fill="#000" opacity="0.18"/>']
    # rotate +90: text runs down the spine, glyph tops point to the front panel (right);
    # baseline sits at x = S/2 + (asc-desc)/2 to center the glyph band.
    bx = S / 2 - (asc - desc) / 2
    txt = [f'<g transform="translate({bx:.2f},0) rotate(90)"><path d="{d}" fill="{CREAM}"/></g>']
    render = lambda s: Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=s, skip_system_fonts=True)))).convert("RGB")
    spine_png = render(sdoc(art + txt))
    sbuf = io.BytesIO(); render(sdoc(art)).save(sbuf, "PDF", resolution=px, quality=95, subsampling=0); sbuf.seek(0)
    spdf = PdfWriter(clone_from=sbuf); sp = spdf.pages[0]
    tp = PdfReader(io.BytesIO(cairosvg.svg2pdf(bytestring=sdoc(txt).encode(), dpi=px))).pages[0]
    sp.merge_transformed_page(tp, Transformation().scale(float(sp.mediabox.width) / float(tp.mediabox.width)))

    # PNG stitch: back (no right bleed) | spine | front minus its left bleed
    back = Image.open(tmp / "back/back-cover.png").convert("RGB")
    front = Image.open(tmp / "front/front-cover.png").convert("RGB")
    W, H = round(Wi * px), round(Hp)
    img = Image.new("RGB", (W, H))
    xs, xf = round((bl + TW) * px), round((bl + TW + sw) * px)
    img.paste(back, (0, 0))
    img.paste(spine_png.resize((xf - xs, H)), (xs, 0))
    img.paste(front.crop((round(bl * px), 0, front.width, front.height)), (xf, 0))
    out = pathlib.Path(o.out); out.mkdir(parents=True, exist_ok=True)
    img.save(out / "wrap-cover.png", dpi=(px, px))
    g = img.copy(); dr = ImageDraw.Draw(g)
    b, s = bl * px, o.safe * px
    dr.rectangle([b, b, W - b, H - b], outline=(255, 0, 0), width=3)
    for x in (xs, xf):
        dr.line([x, 0, x, H], fill=(255, 0, 255), width=3)
    for x0, x1 in ((b, xs), (xf, W - b)):
        dr.rectangle([x0 + s, b + s, x1 - s, H - b - s], outline=(0, 220, 255), width=3)
    ss = o.spine_safe * px
    dr.rectangle([xs + ss, b + s, xf - ss, H - b - s], outline=(0, 220, 255), width=2)
    g.save(out / "wrap-cover-guides.png")

    # PDF stitch in points: front first, spine over the front's left bleed, back last
    pt = 72.0
    page = PageObject.create_blank_page(width=Wi * pt, height=Hi * pt)
    fp = PdfReader(tmp / "front/front-cover.pdf").pages[0]
    page.merge_transformed_page(fp, Transformation().scale(Hi * pt / float(fp.mediabox.height)).translate((bl + TW + sw - bl) * pt, 0))
    page.merge_transformed_page(sp, Transformation().scale(Hi * pt / float(sp.mediabox.height)).translate((bl + TW) * pt, 0))
    bp = PdfReader(tmp / "back/back-cover.pdf").pages[0]
    page.merge_transformed_page(bp, Transformation().scale(Hi * pt / float(bp.mediabox.height)))
    w = PdfWriter(); w.add_page(page)
    w.add_metadata({"/Title": f"What Is Love? God's Perfect Love - full wrap ({o.pages} pages, spine {sw:.3f} in)", "/Author": "Patrick Steil"})
    with open(out / "wrap-cover.pdf", "wb") as f:
        w.write(f)
    print(f"done: {W}x{H} px, {Wi:.3f} x {Hi:.3f} in, spine {sw:.4f} in, title {room:.3f} in from folds")


if __name__ == "__main__":
    main()
