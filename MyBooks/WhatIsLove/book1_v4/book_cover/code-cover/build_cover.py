# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "uharfbuzz", "resvg-py", "pillow", "cairosvg", "pypdf"]
# ///
"""Build the front cover of "What Is Love? God's Perfect Love" in code.

Everything is vector (SVG) except the crucifix photo (assets/crucifix.png).
Text is converted to outlines with EB Garamond (OFL), so the SVG and the PDF
do not depend on installed fonts.

Usage:
  uv run build_cover.py [--trim-w 6] [--trim-h 9] [--bleed 0.125] [--dpi 300] [--out out]

Outputs (in --out):
  front-cover.svg        source, trim + bleed, 1 user unit = 1 px at --dpi
  front-cover.png        raster, RGB, --dpi, with bleed
  front-cover.pdf        art raster at --dpi with the text as vector outlines on top
  front-cover-guides.png same PNG with trim (red) and safe-zone (cyan) lines, for checks
  deboss-closeup.png     100 % crop of the cord and a sign
  cloth-<name>.png       with --cloth NAME only (four-threads, hidden-definition, tightens,
                         frayed, light, linen, scripture-light): the same cover on a variant cloth; nothing else is written

Full wrap later: build_front() returns the SVG group for the front panel in
panel coordinates. A wrap builder would call it with x offset
= bleed + trim_w + spine_w, where spine_w = pages * paper_thickness
(e.g. KDP white paper 0.002252 in/page, cream 0.0025 in/page), and add the back
and spine groups.
"""
import argparse, base64, io, math, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
FONTS = HERE.parent.parent / "fonts"
FONT_REG = FONTS / "EBGaramond-Regular.ttf"
FONT_ITA = FONTS / "EBGaramond-Italic.ttf"

CLOTH = "#4b2029"        # muted deep burgundy
CLOTH_DARK = "#3a1520"   # bottom band
CREAM = "#efe3cf"
LABEL = "#6f454b"         # dusty rose-brown, low contrast on the band

# ---------------------------------------------------------------- text to paths
_fonts = {}


def _font(path):
    if path not in _fonts:
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont
        blob = hb.Blob.from_file_path(str(path))
        _fonts[path] = (hb.Font(hb.Face(blob)), TTFont(str(path)))
    return _fonts[path]


def text_path(s, font_path, size, cx, baseline, tracking=0.0):
    """Return (svg path d, width) for s centered on cx, kerned by HarfBuzz."""
    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    hbfont, tt = _font(font_path)
    upem = tt["head"].unitsPerEm
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
    hb.shape(hbfont, buf, {"kern": True, "liga": True})
    gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
    k = size / upem; track = tracking * size
    adv = [p.x_advance * k + track for p in buf.glyph_positions]
    width = sum(adv) - track
    x = cx - width / 2
    pen = SVGPathPen(gs)
    for info, pos, a in zip(buf.glyph_infos, buf.glyph_positions, adv):
        tp = TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, baseline - pos.y_offset * k))
        gs[order[info.codepoint]].draw(tp)
        x += a
    return pen.getCommands(), width

# ---------------------------------------------------------------- deboss shapes


def rope_arc(cx, cy, r, a0, a1, w):
    """Twisted cord along a circle arc (degrees, 0 = right, clockwise in SVG):
    slanted strand ellipses side by side give the twist."""
    out = []
    step = w * 0.62
    n = max(2, int(abs(math.radians(a1 - a0)) * r / step))
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        ang = math.degrees(a) + 90 + 38  # tangent + slant
        out.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w*0.62:.1f}" ry="{w*0.30:.1f}" '
                   f'transform="rotate({ang:.1f} {x:.1f} {y:.1f})"/>')
    return "\n".join(out)


def knot(cx, cy, r, ang_deg, w):
    """A reef-like knot centered at the circle point at ang_deg, drawn across the cord."""
    a = math.radians(ang_deg)
    x, y = cx + r * math.cos(a), cy + r * math.sin(a)
    rot = ang_deg + 90
    s = w
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({rot:.1f})">'
            f'<ellipse cx="{-0.55*s:.1f}" cy="0" rx="{1.05*s:.1f}" ry="{0.95*s:.1f}" fill="none" stroke-width="{0.55*s:.1f}"/>'
            f'<ellipse cx="{0.55*s:.1f}" cy="0" rx="{1.05*s:.1f}" ry="{0.95*s:.1f}" fill="none" stroke-width="{0.55*s:.1f}"/>'
            f'<ellipse cx="0" cy="0" rx="{0.55*s:.1f}" ry="{1.25*s:.1f}" stroke="none"/>'
            f'</g>')


def icon_book(x, y, s, sw):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke-width="{sw/s:.3f}" stroke-linejoin="round">'
            '<path d="M0,-34 C-14,-42 -40,-42 -56,-36 L-56,30 C-40,24 -14,24 0,32 Z"/>'
            '<path d="M0,-34 C14,-42 40,-42 56,-36 L56,30 C40,24 14,24 0,32 Z"/>'
            '<path d="M-60,-28 L-60,38 C-40,32 -14,32 0,40 C14,32 40,32 60,38 L60,-28"/>'
            '<path d="M-46,-22 C-34,-26 -18,-26 -8,-21 M-46,-10 C-34,-14 -18,-14 -8,-9 M-46,2 C-34,-2 -18,-2 -8,3 '
            'M46,-22 C34,-26 18,-26 8,-21 M46,-10 C34,-14 18,-14 8,-9 M46,2 C34,-2 18,-2 8,3"/></g>')


def icon_scales(x, y, s, sw):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke-width="{sw/s:.3f}" stroke-linejoin="round" stroke-linecap="round">'
            '<path d="M0,-46 L0,40 M-22,42 L22,42 M-12,34 L12,34 M-52,-30 L52,-30"/>'
            '<circle cx="0" cy="-50" r="5"/>'
            '<path d="M-48,-30 L-64,4 M-48,-30 L-32,4 M48,-30 L32,4 M48,-30 L64,4"/>'
            '<path d="M-68,4 L-28,4 C-30,18 -66,18 -68,4 Z M28,4 L68,4 C66,18 30,18 28,4 Z"/></g>')


def icon_hand_heart(x, y, s, sw):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke-width="{sw/s:.3f}" stroke-linejoin="round" stroke-linecap="round">'
            '<path d="M0,-6 C-26,-22 -30,-44 -16,-52 C-8,-56 -2,-52 0,-44 C2,-52 8,-56 16,-52 C30,-44 26,-22 0,-6 Z"/>'
            '<path d="M-64,26 L-40,8 C-30,2 -18,4 -6,10 L18,12 C26,12 26,22 18,22 L-4,22 '
            'M18,18 L46,4 C54,0 60,8 54,14 L26,36 C18,42 8,44 -2,42 L-40,38 L-54,46"/></g>')


def icon_chalice(x, y, s, sw):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="none" stroke-width="{sw/s:.3f}" stroke-linejoin="round" stroke-linecap="round">'
            '<path d="M-32,-46 L32,-46 C32,-14 18,4 0,6 C-18,4 -32,-14 -32,-46 Z"/>'
            '<ellipse cx="0" cy="-46" rx="32" ry="6"/>'
            '<path d="M-6,6 L-4,30 L4,30 L6,6 M-8,18 L8,18"/>'
            '<path d="M-4,30 C-10,38 -24,40 -28,48 L28,48 C24,40 10,38 4,30"/></g>')

# ---------------------------------------------------------------- the front panel


def build_front(o, px, ox=0.0, text=True, art=True):
    """SVG group of the front panel. o = options, px = pixels per inch,
    ox = x offset of the panel's left bleed edge (for a future full wrap)."""
    b = o.bleed * px
    W, H = o.trim_w * px, o.trim_h * px
    cx = ox + b + W / 2

    def Y(f):  # fraction of the trim height -> y
        return b + f * H

    u = H / 1264.0  # reference image units (the AI draft is 848 x 1264)
    parts = []
    if art:
        if o.cloth:
            parts.append(variant_defs(px, W, H, b, ox))
            parts += cloth_layer(o, px, ox, W, H, b, Y, u)
        else:
            parts.append(f'<rect x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}" fill="{CLOTH}"/>')
            parts.append(f'<rect x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}" filter="url(#cloth)"/>')
        # vignette
        parts.append(f'<rect x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}" fill="url(#vign)"/>')
        # bottom band
        band_top = Y(1184 / 1264)
        parts.append(f'<rect x="{ox}" y="{band_top:.1f}" width="{W+2*b}" height="{H+2*b-band_top:.1f}" fill="{CLOTH_DARK}" opacity="0.78"/>')
        parts.append(f'<rect x="{ox}" y="{band_top:.1f}" width="{W+2*b}" height="{1.2*u:.1f}" fill="#000" opacity="0.25"/>')

        # deboss: cord circle with knots and four signs
        ccx, ccy, r = cx, Y(608 / 1264), 270 * u
        g = []
        # rope ring: Gemini line art turned into an alpha mask (rope_mask.py), same deboss filter
        if o.rope_href:
            side = o.rope_scale * r / o.rope_rfrac
            g.append(f'<image href="{o.rope_href}" x="{ccx-side/2:.1f}" y="{ccy-side/2:.1f}" width="{side:.1f}" height="{side:.1f}"/>')
        else:  # fallback: simple vector cord
            w = 14 * u
            for a0, a1 in [(-122, -58), (-28, 28), (58, 122), (152, 208)]:
                g.append(rope_arc(ccx, ccy, r, a0, a1, w))
            for ang in (-90, 0, 90, 180):
                g.append(knot(ccx, ccy, r, ang, w))
        sw = 3.2 * u
        isz = 0.95 * u
        g.append(icon_book(ccx + r * math.cos(math.radians(-137)), ccy + r * math.sin(math.radians(-137)), isz, sw))
        g.append(icon_scales(ccx + r * math.cos(math.radians(-43)), ccy + r * math.sin(math.radians(-43)), isz, sw))
        g.append(icon_hand_heart(ccx + r * math.cos(math.radians(137)), ccy + r * math.sin(math.radians(137)), isz, sw))
        g.append(icon_chalice(ccx + r * math.cos(math.radians(43)), ccy + r * math.sin(math.radians(43)), isz, sw))
        parts.append(f'<g fill="{CLOTH}" stroke="{CLOTH}" filter="url(#deboss)">' + "\n".join(g) + '</g>')

        # crucifix (the only raster)
        ch = 400 * u
        cw = ch * o.cru_w / o.cru_h
        cy0 = Y(418 / 1264)
        parts.append(f'<image href="{o.cru_href}" x="{cx-cw/2:.1f}" y="{cy0:.1f}" width="{cw:.1f}" height="{ch:.1f}" '
                     f'filter="url(#drop)" preserveAspectRatio="xMidYMid meet"/>')
    if text:
        t = []
        d, _ = text_path("WHAT IS LOVE?", FONT_REG, 88 * u, cx, Y(160 / 1264), 0.02); t.append(d)
        d, _ = text_path("God’s Perfect Love", FONT_REG, 57 * u, cx, Y(226 / 1264)); t.append(d)
        d, _ = text_path("True love leads to life. False love leads to death.", FONT_ITA, 37 * u, cx, Y(1004 / 1264)); t.append(d)
        d, _ = text_path("Discover the difference.", FONT_REG, 40 * u, cx, Y(1050 / 1264)); t.append(d)
        parts.append(f'<g fill="{CREAM}" stroke="{CREAM}" stroke-width="{0.5*u:.2f}" filter="url(#textdepth)"><path d="{" ".join(t)}"/></g>')
        # label: low contrast, only a little lighter than the band, so it does not draw the eye
        d, _ = text_path("ADVANCE READER COPY", FONT_REG, 15 * u, cx, Y(1229 / 1264), 0.16)
        parts.append(f'<g fill="{LABEL}" stroke="{LABEL}" stroke-width="{0.3*u:.2f}"><path d="{d}"/></g>')
    return "\n".join(parts)


def cloth_filter(fid, u, f=1.0, c=1.0):
    """The woven cloth texture. f scales the thread frequency (2 = threads half as wide), c the contrast."""
    return f'''<filter id="{fid}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency="{0.55*f/u:.3f} {0.03*f/u:.3f}" numOctaves="2" seed="3" result="warp"/>
  <feTurbulence type="fractalNoise" baseFrequency="{0.03*f/u:.3f} {0.55*f/u:.3f}" numOctaves="2" seed="7" result="weft"/>
  <feTurbulence type="fractalNoise" baseFrequency="{0.004/u:.4f}" numOctaves="3" seed="11" result="mottle"/>
  <feComposite in="warp" in2="weft" operator="arithmetic" k2="0.5" k3="0.5" result="weave"/>
  <feComposite in="weave" in2="mottle" operator="arithmetic" k2="0.9" k3="0.18" k4="-0.04" result="n"/>
  <feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 0.92  0 0 0 0 0.92  {0.7*c:.3f} 0 0 0 {-0.34*c:.3f}" result="hi"/>
  <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  {-0.7*c:.3f} 0 0 0 {0.36*c:.3f}" result="lo"/>
  <feMerge><feMergeNode in="lo"/><feMergeNode in="hi"/></feMerge>
</filter>'''


DEFINITION = ("God\u2019s Perfect Love is the sacred gift of covenant which binds truth, justice, "
              "mercy and sacrifice into life-giving communion.")
CLOTHS = ["four-threads", "hidden-definition", "tightens", "frayed", "light", "linen", "scripture-light"]

# RSV-CE, checked word for word with the catholic-quote-cache skill (resources/quote-cache/bible/RSVCE)
SCRIPTURE = [
    ("You, therefore, must be perfect, as your heavenly Father is perfect.", "Matt 5:48"),
    ("God is love.", "1 John 4:8"),
    ("We love, because he first loved us.", "1 John 4:19"),
    ("Greater love has no man than this, that a man lay down his life for his friends.", "John 15:13"),
    ("Love one another; even as I have loved you.", "John 13:34"),
    ("Love is patient and kind.", "1 Cor 13:4"),
    ("Love never ends.", "1 Cor 13:8"),
    ("Perfect love casts out fear.", "1 John 4:18"),
    ("For God so loved the world that he gave his only Son.", "John 3:16"),
    ("While we were yet sinners Christ died for us.", "Rom 5:8"),
    ("Love, which binds everything together in perfect harmony.", "Col 3:14"),
    ("Love is strong as death.", "Song 8:6"),
    ("It is finished.", "John 19:30"),
    ("Behold, I make all things new.", "Rev 21:5"),
    ("Steadfast love and faithfulness will meet; righteousness and peace will kiss each other.", "Ps 85:10"),
    ("To do justice, and to love kindness, and to walk humbly with your God.", "Mic 6:8"),
    ("I am the way, and the truth, and the life.", "John 14:6"),
    ("You shall love the Lord your God with all your heart.", "Matt 22:37"),
    ("You shall love your neighbor as yourself.", "Matt 22:39"),
    ("Nothing in all creation will be able to separate us from the love of God in Christ Jesus our Lord.",
     "Rom 8:39, adapted"),
]


def cloth_layer(o, px, ox, W, H, b, Y, u):
    """The cloth: base (default) or one of the CLOTHS variants. Everything else on the cover is the same."""
    import random
    full = f'x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}"'
    v = o.cloth
    p = [f'<rect {full} fill="{CLOTH}"/>']
    if v == "linen":
        p.append(f'<rect {full} filter="url(#cloth_linen)"/>')
    elif v == "tightens":
        # coarse, loose weave everywhere; finer, denser weave fades in toward the crucifix (Col 1:17)
        p.append(f'<rect {full} filter="url(#cloth_coarse)"/>')
        p.append(f'<rect {full} filter="url(#cloth_fine)" mask="url(#tightmask)"/>')
        p.append(f'<rect {full} fill="#000" opacity="0.10" mask="url(#loosemask)"/>')
    else:
        p.append(f'<rect {full} filter="url(#cloth)"/>')
    if v == "four-threads":
        # warp and weft threads in four burgundy tones (truth, justice, mercy, sacrifice), one cloth
        p.append(f'<rect {full} fill="url(#threads_v)" opacity="0.20"/>')
        p.append(f'<rect {full} fill="url(#threads_h)" opacity="0.16"/>')
    elif v == "hidden-definition":
        # the definition woven in, far below a glance; kept out of the title and the hook lines
        size = 15 * u
        lines = []
        y, i = Y(18 / 1264), 0
        while y < Y(1180 / 1264):
            yr = (y - b) / H * 1264
            if not (95 < yr < 250 or 960 < yr < 1070):
                shift = ((i * 0.37) % 1.0) * 900 * u
                for k in range(-1, 3):
                    d, wd = text_path(DEFINITION + "  ", FONT_ITA, size, 0, y)
                    lines.append(f'<path transform="translate({ox + k*wd - shift + W/2:.1f} 0)" d="{d}"/>')
                i += 1
            y += 30 * u
        p.append(f'<g fill="#e8c4c8" opacity="0.085">' + "".join(lines) + '</g>')
    if v == "scripture-light":
        # each verse once or twice, flowed in sparse rows; refs smaller; out of the title and hook areas
        size, rs = 15 * u, 10 * u
        rows = [y for y in [Y(f / 1264) for f in range(30, 1180, 50)]
                if not (95 < (y - b) / H * 1264 < 250 or 960 < (y - b) / H * 1264 < 1070)]
        pieces, out = [], []
        for txt, ref in SCRIPTURE * 2:
            d1, w1 = text_path("\u201c" + txt + "\u201d", FONT_ITA, size, 0, 0)
            d2, w2 = text_path(ref, FONT_REG, rs, 0, 0, 0.04)
            pieces.append((d1, w1, d2, w2))
        x0, x1, gap = ox, ox + W + 2 * b, 40 * u
        k = 0
        for ri, y in enumerate(rows):
            x = x0 + ((ri * 0.43) % 1.0) * 160 * u - 60 * u
            while k < len(pieces):
                d1, w1, d2, w2 = pieces[k]
                if x + w1 + 8 * u + w2 > x1 + 40 * u and x > x0 + 100 * u:
                    break
                out.append(f'<path transform="translate({x + w1/2:.1f} {y:.1f})" d="{d1}"/>')
                out.append(f'<path transform="translate({x + w1 + 8*u + w2/2:.1f} {y:.1f})" d="{d2}"/>')
                x += w1 + 8 * u + w2 + gap
                k += 1
        p.append(f'<g fill="#e8c4c8" opacity="0.085">' + "".join(out) + '</g>')
    if v in ("light", "scripture-light"):
        strong = v == "scripture-light"
        cx, cy = ox + b + W / 2, Y(560 / 1264)
        p.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{0.62*W:.1f}" ry="{0.55*H:.1f}" fill="url(#{"glow2" if strong else "glow"})"/>')
        p.append(f'<rect {full} fill="url(#{"corners2" if strong else "corners"})"/>')
    elif v == "frayed":
        # loose and fraying threads only in the outer band (bleed + part of the margin), center whole
        rnd = random.Random(5)
        band = b + 0.20 * px
        th = []
        for _ in range(1100):
            side = rnd.choice("lrtb")
            along = rnd.uniform(0, (H if side in "lr" else W) + 2 * b)
            depth = band * rnd.random() ** 2.2
            ln = rnd.uniform(16, 60) * u
            ang = rnd.uniform(-35, 35)
            tone = rnd.choice(["#7a3a46", "#6a2c38", "#2a0c12", "#8a4a54"])
            sw = rnd.uniform(0.6, 1.1) * u
            if side == "l": x, y, a = ox + depth, along, ang
            elif side == "r": x, y, a = ox + W + 2 * b - depth, along, 180 + ang
            elif side == "t": x, y, a = ox + along, depth, 90 + ang
            else: x, y, a = ox + along, H + 2 * b - depth, -90 + ang
            # a loose thread: a short wavy polyline that leaves the edge and curls
            r = math.radians(a)
            pts, cx_, cy_ = [], x, y
            nseg = 6
            for j in range(nseg + 1):
                pts.append(f"{cx_:.1f},{cy_:.1f}")
                r += rnd.uniform(-0.45, 0.45)
                cx_ += ln / nseg * math.cos(r); cy_ += ln / nseg * math.sin(r)
            op = rnd.uniform(0.25, 0.55) * (1 - depth / band)
            th.append(f'<polyline points="{" ".join(pts)}" stroke="{tone}" stroke-width="{sw:.2f}" '
                      f'opacity="{op:.2f}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
        p.append(f'<rect {full} fill="url(#edgewear)"/>')
        p.append("<g>" + "".join(th) + "</g>")
    return p


def variant_defs(px, W, H, b, ox):
    u = px / 300.0
    t = 3.0 * u  # thread width
    tones = ["#5a2531", "#43161f", "#552a2f", "#4a1a2c"]
    sv = "".join(f'<rect x="{i*t:.2f}" y="0" width="{t:.2f}" height="{4*t:.2f}" fill="{c}"/>' for i, c in enumerate(tones))
    sh = "".join(f'<rect x="0" y="{i*t:.2f}" width="{4*t:.2f}" height="{t:.2f}" fill="{c}"/>' for i, c in enumerate(tones[1:] + tones[:1]))
    cy = (b + H * 560 / 1264) / (H + 2 * b)
    return f'''<defs>
<pattern id="threads_v" width="{4*t:.2f}" height="{4*t:.2f}" patternUnits="userSpaceOnUse">{sv}</pattern>
<pattern id="threads_h" width="{4*t:.2f}" height="{4*t:.2f}" patternUnits="userSpaceOnUse">{sh}</pattern>
<radialGradient id="tightg" cx="50%" cy="{cy*100:.1f}%" r="62%">
  <stop offset="0.12" stop-color="#fff"/><stop offset="0.75" stop-color="#000"/></radialGradient>
<radialGradient id="looseg" cx="50%" cy="{cy*100:.1f}%" r="70%">
  <stop offset="0.45" stop-color="#000"/><stop offset="1" stop-color="#fff"/></radialGradient>
<mask id="tightmask" maskUnits="userSpaceOnUse" x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}">
  <rect x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}" fill="url(#tightg)"/></mask>
<mask id="loosemask" maskUnits="userSpaceOnUse" x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}">
  <rect x="{ox}" y="0" width="{W+2*b}" height="{H+2*b}" fill="url(#looseg)"/></mask>
<radialGradient id="glow"><stop offset="0" stop-color="#d9907a" stop-opacity="0.16"/>
  <stop offset="0.5" stop-color="#b8606a" stop-opacity="0.06"/><stop offset="1" stop-color="#b8606a" stop-opacity="0"/></radialGradient>
<radialGradient id="glow2"><stop offset="0" stop-color="#e8a088" stop-opacity="0.34"/>
  <stop offset="0.35" stop-color="#c8707a" stop-opacity="0.16"/><stop offset="1" stop-color="#b8606a" stop-opacity="0"/></radialGradient>
<radialGradient id="corners2" cx="50%" cy="{cy*100:.1f}%" r="75%">
  <stop offset="0.45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.40"/></radialGradient>
<radialGradient id="corners" cx="50%" cy="{cy*100:.1f}%" r="75%">
  <stop offset="0.5" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.30"/></radialGradient>
<radialGradient id="edgewear" cx="50%" cy="50%" r="72%">
  <stop offset="0.82" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.14"/></radialGradient>
</defs>'''


def defs(px):
    u = px / 300.0
    return f'''<defs>
{cloth_filter("cloth", u)}
{cloth_filter("cloth_coarse", u, 0.5, 1.05)}
{cloth_filter("cloth_fine", u, 1.9)}
{cloth_filter("cloth_linen", u, 2.3, 0.8)}
<radialGradient id="vign" cx="50%" cy="46%" r="72%">
  <stop offset="0.55" stop-color="#000" stop-opacity="0"/>
  <stop offset="1" stop-color="#000" stop-opacity="0.32"/>
</radialGradient>
<filter id="deboss" x="-20%" y="-20%" width="140%" height="140%" color-interpolation-filters="sRGB">
  <!-- pressed floor: a little darker than the cloth, keeps the cloth texture showing through -->
  <feFlood flood-color="#000" flood-opacity="0.34" result="dk"/>
  <feComposite in="dk" in2="SourceAlpha" operator="in" result="floor"/>
  <!-- inner shadow on the upper inside edge -->
  <feGaussianBlur in="SourceAlpha" stdDeviation="{3.0*u:.2f}" result="b"/>
  <feOffset in="b" dx="0" dy="{4.0*u:.2f}" result="bo"/>
  <feComposite in="SourceAlpha" in2="bo" operator="out" result="rim"/>
  <feFlood flood-color="#0a0205" flood-opacity="0.95"/>
  <feComposite in2="rim" operator="in" result="innershadow"/>
  <!-- light lower outside edge -->
  <feOffset in="SourceAlpha" dx="0" dy="{2.6*u:.2f}" result="down"/>
  <feComposite in="down" in2="SourceAlpha" operator="out" result="lip"/>
  <feGaussianBlur in="lip" stdDeviation="{0.8*u:.2f}" result="lipb"/>
  <feFlood flood-color="#e8b4be" flood-opacity="0.62"/>
  <feComposite in2="lipb" operator="in" result="hilite"/>
  <!-- faint dark upper outside edge (the cloth folding into the press) -->
  <feOffset in="SourceAlpha" dx="0" dy="{-2.0*u:.2f}" result="up"/>
  <feComposite in="up" in2="SourceAlpha" operator="out" result="toplip"/>
  <feGaussianBlur in="toplip" stdDeviation="{0.8*u:.2f}" result="toplipb"/>
  <feFlood flood-color="#000" flood-opacity="0.45"/>
  <feComposite in2="toplipb" operator="in" result="topshade"/>
  <feMerge><feMergeNode in="floor"/><feMergeNode in="innershadow"/><feMergeNode in="hilite"/><feMergeNode in="topshade"/></feMerge>
</filter>
<filter id="drop" x="-20%" y="-10%" width="140%" height="125%" color-interpolation-filters="sRGB">
  <feGaussianBlur in="SourceAlpha" stdDeviation="{9*u:.1f}"/>
  <feOffset dx="{4*u:.1f}" dy="{10*u:.1f}" result="s"/>
  <feFlood flood-color="#0d0206" flood-opacity="0.70"/>
  <feComposite in2="s" operator="in" result="sh"/>
  <feMerge><feMergeNode in="sh"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="textdepth" x="-5%" y="-30%" width="110%" height="160%" color-interpolation-filters="sRGB">
  <feGaussianBlur in="SourceAlpha" stdDeviation="{1.2*u:.2f}"/>
  <feOffset dx="0" dy="{1.4*u:.2f}" result="s"/>
  <feFlood flood-color="#120308" flood-opacity="0.55"/>
  <feComposite in2="s" operator="in" result="sh"/>
  <feMerge><feMergeNode in="sh"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>'''


def svg_doc(o, px, body, with_defs=True):
    Wb, Hb = (o.trim_w + 2 * o.bleed) * px, (o.trim_h + 2 * o.bleed) * px
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{Wb:.0f}" height="{Hb:.0f}" viewBox="0 0 {Wb:.1f} {Hb:.1f}">\n'
            + (defs(px) if with_defs else "") + "\n" + body + "\n</svg>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trim-w", type=float, default=6.0, help="trim width, inches (default 6)")
    ap.add_argument("--trim-h", type=float, default=9.0, help="trim height, inches (default 9)")
    ap.add_argument("--bleed", type=float, default=0.125, help="bleed on every side, inches (default 0.125)")
    ap.add_argument("--safe", type=float, default=0.25, help="safe zone inside trim, inches (default 0.25)")
    ap.add_argument("--dpi", type=int, default=300, help="raster resolution (default 300)")
    ap.add_argument("--crucifix", default=str(HERE / "assets/crucifix.png"))
    ap.add_argument("--rope", default=str(HERE / "assets/rope-mask3.png"), help="rope ring alpha mask (rope_draw.py) ('' = vector cord)")
    ap.add_argument("--rope-rfrac", type=float, default=0.42, help="rope centerline radius / mask width (printed by rope_mask.py)")
    ap.add_argument("--rope-scale", type=float, default=1.0, help="rope ring radius as a fraction of the sign circle (default 1.0)")
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--cloth", default="", choices=[""] + CLOTHS,
                    help="cloth texture variant; writes only out/cloth-<name>.png and leaves the default outputs alone")
    o = ap.parse_args()
    from PIL import Image, ImageDraw
    import resvg_py

    out = pathlib.Path(o.out); out.mkdir(parents=True, exist_ok=True)
    px = o.dpi
    cru = pathlib.Path(o.crucifix).resolve()
    o.cru_w, o.cru_h = Image.open(cru).size
    o.cru_href = "../assets/crucifix.png" if cru == (HERE / "assets/crucifix.png") else cru.as_uri()

    o.rope_rfrac = o.rope_rfrac
    o.rope_href = "../assets/rope-mask3.png" if o.rope else ""
    rope = pathlib.Path(o.rope).resolve() if o.rope else None

    full = svg_doc(o, px, build_front(o, px))
    if not o.cloth:
        (out / "front-cover.svg").write_text(full)

    def render(svg):
        # embed the image as a data URI for the renderer (the saved SVG keeps the file link)
        data = "data:image/png;base64," + base64.b64encode(cru.read_bytes()).decode()
        svg = svg.replace(f'href="{o.cru_href}"', f'href="{data}"')
        if rope:
            svg = svg.replace(f'href="{o.rope_href}"', 'href="data:image/png;base64,' + base64.b64encode(rope.read_bytes()).decode() + '"')
        return Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, skip_system_fonts=True))))

    img = render(full).convert("RGB")
    if o.cloth:
        img.save(out / f"cloth-{o.cloth}.png", dpi=(px, px))
        print(f"done: {out / f'cloth-{o.cloth}.png'}")
        return
    img.save(out / "front-cover.png", dpi=(px, px))

    # guides copy
    g = img.copy(); d = ImageDraw.Draw(g)
    b, s = o.bleed * px, (o.bleed + o.safe) * px
    Wb, Hb = img.size
    d.rectangle([b, b, Wb - b, Hb - b], outline=(255, 0, 0), width=2)
    d.rectangle([s, s, Wb - s, Hb - s], outline=(0, 220, 255), width=2)
    g.save(out / "front-cover-guides.png")

    # deboss close-up (100 %): the book sign and the top-left cord
    u = o.trim_h * px / 1264
    cx, cy = Wb / 2, b + 608 * u
    r = 270 * u
    bx, by = cx + r * math.cos(math.radians(-137)), cy + r * math.sin(math.radians(-137))
    img.crop((int(bx - 90 * u), int(by - 70 * u), int(bx + 150 * u), int(by + 40 * u))).save(out / "deboss-closeup.png")

    # PDF: art layer raster + vector text outlines on top, page = trim + bleed
    art = render(svg_doc(o, px, build_front(o, px, text=False))).convert("RGB")
    buf = io.BytesIO(); art.save(buf, "PDF", resolution=px, quality=95, subsampling=0); buf.seek(0)
    import cairosvg
    from pypdf import PdfReader, PdfWriter, Transformation
    tsvg = svg_doc(o, px, build_front(o, px, art=False)).replace(' filter="url(#textdepth)"', "")
    tpdf = io.BytesIO(cairosvg.svg2pdf(bytestring=tsvg.encode(), dpi=px)); tpdf.seek(0)
    w = PdfWriter(clone_from=buf)
    base = w.pages[0]
    top = PdfReader(tpdf).pages[0]
    sx = float(base.mediabox.width) / float(top.mediabox.width)
    base.merge_transformed_page(top, Transformation().scale(sx, sx))
    w.add_metadata({"/Title": "What Is Love? God's Perfect Love - front cover", "/Author": "Patrick Steil"})
    with open(out / "front-cover.pdf", "wb") as f:
        w.write(f)
    print(f"done: {img.size[0]}x{img.size[1]} px at {px} dpi -> {out}")


if __name__ == "__main__":
    main()
