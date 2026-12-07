# Print plan: What Is Love? (recovered 2026-12-06 from Patrick's 2025 chats)

Selected printer (author-funded run): BookPrintOnDemand.com
Format: 6 x 9 in perfect-bound paperback, black-and-white interior on cream paper, full-color matte cover.
Planning quantity: 250 copies per run.

## Pricing benchmark (2025-08-17, 200 pages, before shipping)
| Printer | Per copy | 250 copies |
|---|---|---|
| BookPrintOnDemand.com (selected) | $3.60 | $900.00 |
| IngramSpark | $4.09 | $1,022.50 |
| Acutrack | ~$5.85 | ~$1,462.50 |
Formula used: $1.40 cover + $0.011 per interior page. 334 pages -> $5.074/copy, $1,268.50 for 250 (calculated, not quoted).

## Cover working spec (2025-08-24, 334-page draft; NOT confirmed by a printer template)
- ~360 pages per inch -> spine 0.93 in (334 pages)
- Bleed 0.25 in each outside edge (an earlier calc used 0.125 in and 0.84 in spine)
- Full wrap 13.43 x 9.50 in incl. bleed
- Text >= 0.25 in inside trim; spine text >= 0.0625 in from spine edges
- Barcode space 2 x 1.2 in, lower right of back
- Export: CMYK PDF/X-1a:2001, fonts embedded

## Printer cover rule (checked 2026-12-07, T2570)
Source: the JavaScript of https://bookprintondemand.com/template-calculator and FAQ Q33.
- Spine = paper factor x pages / 2 + 0.02 in. Factor 0.00474 for Standard (60# house offset), 0.0031 for Light Weight (40#). The calculator lists no cream or white choice; Standard is the 60# stock.
- Bleed 0.25 in on each outside edge. Full cover = 12.5 in + spine wide, 9.5 in high for 6x9.
- 384 pages, Standard: spine 0.930 in, full wrap 13.430 x 9.500 in. build_wrap.py uses this rule by default (--paper standard|light; --ppi still overrides).
- out/wrap-cover.pdf rebuilt and measured 13.430 x 9.500 in (was 13.567 in with the old 360 PPI guess, spine 1.067 in).
- Rebuild with the final page count: `uv run build_wrap.py --pages N`. Confirm against the cover template in the printer's app (app.bookprintondemand.com) when the book is set up there.

## Older decisions (2025) that the 2026 cover replaced or must reconcile
- Subtitle then: "God's Perfect Love — Restoring Truth, Justice, and Mercy to a Divided World" (2026 cover uses "God's Perfect Love").
- Fonts then: Cinzel Decorative (title), Libre Baskerville (body). 2026 code cover uses EB Garamond.
- Colors then: Burnt Crimson #541E23 (CMYK 0,64,58,67), Gold Torch #BE985C (CMYK 0,20,52,25).
- Byline then: Patrick Steil / Patrick Michael Steil. 2026 rule: no name on the front cover. Spine and back still open.
- Latin "Deus Caritas Est" at the bottom of the front (2025 brief to Tyra, 2025-08-28).
- Parish: St. John Paul II Catholic University Parish, Denton, Texas.

## Open before printing
Final typeset page count; cream stock and weight; the printer's cover template; current price for 250; byline on spine/back; publication year; ISBN (task T2563; BookPrintOnDemand gives none, so it comes from Bowker; placeholder in the facts block of book-cover-design-prompt.md); spine and back text; author photo; Scripture permissions (task 2391); interior font size, margins, gutter.

## Color interior (checked 2026-12-07)
BookPrintOnDemand.com offers four-color interiors for 6x9 perfect bound ("short run four color books", FAQ Q31). No published color price: log in at app.bookprintondemand.com, upload a matching PDF to get the quote. B&W formula: $1.40 cover + $0.011/page (402 pages -> ~$5.82/copy, ~$1,455 for 250, before shipping). Files: PDF/X-1a:2001 CMYK, fonts embedded; color interior uses the Distiller "Color" setting. Builds: trade10 (color), trade10print (grayscale).

## Print files (2026-12-07)
- Color for printer: bin/build trade10printcolor (white page, crimson accents; order cream paper).
- Black-and-white for printer: bin/build trade10print.
- Screen reading copy: bin/build trade10 (cream page tint; never send to the printer).
