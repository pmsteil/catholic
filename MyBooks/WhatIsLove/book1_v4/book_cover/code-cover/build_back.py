# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "uharfbuzz", "resvg-py", "pillow", "cairosvg", "pypdf", "segno"]
# ///
"""Build the BACK cover (advance reader copy) of "What Is Love? God's Perfect Love".

Same cloth, colors and EB Garamond outlines as build_cover.py, so front and back read as one design.
The approved text is used word for word from --text.

Panel geometry (PRINT-PLAN.md): trim 6 x 9 in, 0.25 in bleed on the three outside edges
(left, top, bottom; none on the spine side), so the panel is 6.25 x 9.5 in. Text stays
at least --safe inside trim. A white 2 x 1.2 in barcode box sits in the lower right.

Usage:
  DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib uv run build_back.py [--dpi 300] [--out out]

Outputs (in --out): back-cover.svg, back-cover.png, back-cover-guides.png, back-cover.pdf
"""
import argparse, io, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_cover import text_path, _font, defs, FONT_REG, FONT_ITA, CLOTH, CREAM  # noqa: E402

GOLD = "#c9a66b"
SOFT = "#e2cfb4"
URL = "https://whatislove.katholica.org"


def width(s, font, size, tracking=0.0):
    return text_path(s, font, size, 0, 0, tracking)[1]


def wrap(s, font, size, maxw):
    lines, cur = [], ""
    for w in s.split():
        t = (cur + " " + w).strip()
        if cur and width(t, font, size) > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", default="/Users/patiman/git/__master__/deliverables/wil-back-cover/back-cover-text.txt")
    ap.add_argument("--trim-w", type=float, default=6.0)
    ap.add_argument("--trim-h", type=float, default=9.0)
    ap.add_argument("--bleed", type=float, default=0.25, help="bleed on the outside edges, inches (default 0.25)")
    ap.add_argument("--safe", type=float, default=0.25, help="text margin inside trim, inches (default 0.25)")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--out", default=str(HERE / "out"))
    o = ap.parse_args()
    import segno, resvg_py, cairosvg
    from PIL import Image, ImageDraw
    from pypdf import PdfReader, PdfWriter, Transformation

    paras = [p.strip() for p in pathlib.Path(o.text).read_text().split("\n\n") if p.strip()]
    (band, hook, intro, definition, children, structure, audience, endorse, notes, bio, _bottom) = paras

    px = o.dpi; b = o.bleed * px
    W, H = o.trim_w * px, o.trim_h * px
    Wb, Hb = W + b, H + 2 * b              # no bleed on the spine side (right)
    tx0, tx1 = b, b + W                    # trim x
    m = (o.safe + 0.3) * px                # text margin: a little more than the minimum
    L, R = tx0 + m, tx1 - m; cw = R - L; cx = (L + R) / 2
    pt = px / 72.0

    art, txt = [], []
    full = f'x="0" y="0" width="{Wb}" height="{Hb}"'
    art += [f'<rect {full} fill="{CLOTH}"/>', f'<rect {full} filter="url(#cloth)"/>', f'<rect {full} fill="url(#vign)"/>']

    def line(s, font, size, y, color, tracking=0.0, x=None):
        d, w = text_path(s, font, size, cx if x is None else x, y, tracking)
        txt.append(f'<path d="{d}" fill="{color}"/>')
        return w

    def block(s, font, size, y, color, lead=1.32, maxw=cw):
        for ln in wrap(s, font, size, maxw):
            line(ln, font, size, y, color); y += size * lead
        return y

    y = b + o.safe * px + 0.3 * px
    # top band
    bs = 8.2 * pt
    line(band, FONT_REG, bs, y, GOLD, 0.14)
    txt.append(f'<rect x="{L}" y="{y + 0.09*px}" width="{cw}" height="{0.8*pt}" fill="{GOLD}" opacity="0.7"/>')
    y += 0.55 * px
    # hook
    y = block(hook, FONT_ITA, 23 * pt, y, CREAM, 1.15) + 0.06 * px
    body = 11.3 * pt
    y = block(intro, FONT_REG, body, y, CREAM, 1.36) + 0.12 * px
    # definition, set apart
    ds = 12.8 * pt
    dl = wrap(definition, FONT_ITA, ds, cw * 0.84)
    top = y - ds * 0.9
    for ln in dl:
        line(ln, FONT_ITA, ds, y, CREAM); y += ds * 1.3
    hgt = y - ds * 1.3 + ds * 0.45 - top
    txt.append(f'<rect x="{L + cw*0.035}" y="{top}" width="{1.4*pt}" height="{hgt}" fill="{GOLD}"/>')
    txt.append(f'<rect x="{R - cw*0.035 - 1.4*pt}" y="{top}" width="{1.4*pt}" height="{hgt}" fill="{GOLD}"/>')
    y += 0.1 * px
    # children paragraph, emphasized: gold rules, larger italic, gold
    cs = 12.8 * pt
    txt.append(f'<rect x="{cx - 0.6*px}" y="{y - cs*0.6}" width="{1.2*px}" height="{1*pt}" fill="{GOLD}"/>')
    y += cs * 0.9
    y = block(children, FONT_ITA, cs, y, GOLD, 1.3)
    txt.append(f'<rect x="{cx - 0.6*px}" y="{y - cs*0.75}" width="{1.2*px}" height="{1*pt}" fill="{GOLD}"/>')
    y += 0.12 * px
    y = block(structure, FONT_REG, body, y, CREAM, 1.36) + 0.06 * px
    y = block(audience, FONT_REG, body, y, CREAM, 1.36) + 0.08 * px
    # endorsement slot: dashed box with the placeholder
    eh = 0.5 * px
    txt.append(f'<rect x="{L + cw*0.1}" y="{y - 0.05*px}" width="{cw*0.8}" height="{eh}" fill="none" stroke="{SOFT}" '
               f'stroke-width="{0.8*pt}" stroke-dasharray="{4*pt} {3*pt}" opacity="0.8"/>')
    line(endorse, FONT_ITA, 10 * pt, y - 0.05 * px + eh / 2 + 3.3 * pt, SOFT)
    y += eh + 0.12 * px
    y = block(notes, FONT_ITA, 10.2 * pt, y, SOFT, 1.3) + 0.02 * px
    y = block(bio, FONT_REG, 10.2 * pt, y, SOFT, 1.3)
    text_bottom = y

    # bottom row: QR (left), ISBN (middle), barcode box (lower right, inside safe zone)
    sb = (o.safe) * px
    bw, bh = 2.0 * px, 1.2 * px
    bx, by = tx1 - sb - bw, b + H - sb - bh
    art.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#ffffff"/>')
    qr = segno.make(URL, error="m")
    mat = list(qr.matrix)
    n = len(mat); quiet = 2
    qs = 0.95 * px; cell = qs / (n + 2 * quiet)
    qx, qy = tx0 + sb + 0.05 * px, b + H - sb - qs
    txt.append(f'<rect x="{qx}" y="{qy}" width="{qs}" height="{qs}" fill="#ffffff"/>')
    d = "".join(f"M{qx+(c+quiet)*cell:.2f} {qy+(r+quiet)*cell:.2f}h{cell:.2f}v{cell:.2f}h{-cell:.2f}z"
                for r, row in enumerate(mat) for c, v in enumerate(row) if v)
    txt.append(f'<path d="{d}" fill="{CLOTH}"/>')
    mx = (qx + qs + bx) / 2
    line("whatislove.katholica.org", FONT_REG, 8 * pt, by + bh * 0.45, SOFT, x=mx)
    line("ISBN to come", FONT_ITA, 9 * pt, by + bh * 0.45 + 12 * pt, SOFT, x=mx)
    if text_bottom > qy - 0.12 * px:
        print(f"WARNING: text overflows into the bottom row by {(text_bottom-(qy-0.12*px))/px:.2f} in")

    def doc(parts):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wb:.0f}" height="{Hb:.0f}" '
                f'viewBox="0 0 {Wb:.1f} {Hb:.1f}">\n{defs(px)}\n' + "\n".join(parts) + "\n</svg>\n")

    out = pathlib.Path(o.out); out.mkdir(parents=True, exist_ok=True)
    full_svg = doc(art + txt)
    (out / "back-cover.svg").write_text(full_svg)
    render = lambda s: Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=s, skip_system_fonts=True)))).convert("RGB")
    img = render(full_svg); img.save(out / "back-cover.png", dpi=(px, px))
    g = img.copy(); dr = ImageDraw.Draw(g)
    dr.rectangle([tx0, b, tx1 - 1, b + H], outline=(255, 0, 0), width=2)
    dr.rectangle([tx0 + sb, b + sb, tx1 - sb, b + H - sb], outline=(0, 220, 255), width=2)
    g.save(out / "back-cover-guides.png")

    bg = render(doc(art)); buf = io.BytesIO(); bg.save(buf, "PDF", resolution=px, quality=95, subsampling=0); buf.seek(0)
    tpdf = io.BytesIO(cairosvg.svg2pdf(bytestring=doc(txt).encode(), dpi=px)); tpdf.seek(0)
    w = PdfWriter(clone_from=buf); base = w.pages[0]; top_p = PdfReader(tpdf).pages[0]
    sx = float(base.mediabox.width) / float(top_p.mediabox.width)
    base.merge_transformed_page(top_p, Transformation().scale(sx, sx))
    w.add_metadata({"/Title": "What Is Love? God's Perfect Love - back cover (ARC)", "/Author": "Patrick Steil"})
    with open(out / "back-cover.pdf", "wb") as f:
        w.write(f)
    print(f"done: {img.size[0]}x{img.size[1]} px; text ends {(qy - text_bottom)/px:.2f} in above the bottom row")


if __name__ == "__main__":
    main()
