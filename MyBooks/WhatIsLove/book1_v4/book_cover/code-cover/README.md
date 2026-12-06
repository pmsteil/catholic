# Front cover in code

The cover from the approved AI draft (`../v6-drafts/gemini-f2j.png`, `gemini-f2k-4k.png`), rebuilt so each part is crisp at print size.

## Files

1. `build_cover.py` makes the cover. Run `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib uv run build_cover.py --help`. (cairosvg needs Homebrew cairo for the PDF text layer.)
2. `gen_crucifix.py` asks Gemini (gemini-3-pro-image, 4K) for the crucifix alone on white. It needs `GEMINI_API_KEY`.
3. `cutout.py` removes the white background (color key, flood fill, enclosed holes) and writes `assets/crucifix.png`.
4. `out/front-cover.svg` is the source. `out/front-cover.png` is the 300 DPI RGB raster with bleed. `out/front-cover.pdf` holds the art raster with the text as vector outlines on top. `out/front-cover-guides.png` shows the trim line (red) and the safe zone (cyan).

## How it is built

1. The cloth is an SVG `feTurbulence` weave on `#4b2029`. It is all code.
2. The four signs are vector shapes with one SVG filter (`#deboss`): a darker floor, an inner shadow on the upper inside edge, and a light lower edge.
3. The rope ring is drawn in code by `rope_draw.py` (writes `assets/rope-mask3.png`): one twisted rope (about 3x the sign stroke) on one circle, interlaced carrick-like knots (two loops woven over and under the ring) at top, bottom, left and right, and gaps only on the diagonals for the signs. The same `#deboss` filter presses it into the cloth. The older Gemini mask (`rope_mask.py`, `assets/rope-mask.png`) still works with `--rope assets/rope-mask.png --rope-rfrac 0.4374`. Use `--rope ''` for the old vector cord.
3. The crucifix is the only raster element. It has a soft drop shadow filter.
4. The font is EB Garamond Regular and Italic (SIL Open Font License), from `../../fonts/`. The script converts the text to outlines with HarfBuzz kerning, so no font install is needed.
5. The cover has no author name.

## Printer assumptions

Nothing records which printer Patrick chose. The defaults fit KDP, IngramSpark and Lulu paperbacks:

1. The trim is 6 x 9 in (`--trim-w`, `--trim-h`).
2. The bleed is 0.125 in on every side (`--bleed`), so the page is 6.25 x 9.25 in.
3. The safe zone is 0.25 in inside the trim (`--safe`). All text is inside it.
4. The resolution is 300 DPI (`--dpi`). Use `--dpi 600` for more detail.

What changes per printer:

1. **KDP** accepts RGB PDF and PNG. It wants one full-wrap PDF (back, spine, front) for a paperback, not a front cover only.
2. **IngramSpark** wants a full-wrap PDF/X-1a in CMYK, with total ink at 240 % or less, made on their cover template. Convert the PDF with a CMYK profile (for example in Acrobat or Ghostscript) and check that the burgundy stays rich.
3. **Lulu** wants a full-wrap PDF made from their calculated spine width. RGB is accepted.
4. **Spine width** comes from the page count and the paper. For example, KDP white paper is 0.002252 in per page and cream paper is 0.0025 in per page. The text on a spine needs about 100 pages or more.

## Full wrap later

`build_front(o, px, ox)` draws the front panel at a given x offset. A wrap builder sets the page width to `2 * trim_w + spine + 2 * bleed`, calls `build_front` with `ox = trim_w + spine`, and adds a back group and a spine group.
