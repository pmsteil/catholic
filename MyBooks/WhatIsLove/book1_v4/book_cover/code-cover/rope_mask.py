# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy"]
# ///
"""Turn the Gemini rope ring (black rope on white) into a deboss alpha mask.

Usage: uv run rope_mask.py assets/rope-raw2.png assets/rope-mask.png [--gap 14] [--erode 0]

--erode N thins the rope by N px on each side (in mask pixels).

Alpha = darkness of the drawing (keeps the thin white lines between strands, so
the twist shows in the deboss). The rope is cleared within --gap degrees of the
four diagonals, where the signs sit. Prints the rope centerline radius as a
fraction of the image width; build_cover.py uses it to scale the mask.
"""
import sys, json
import numpy as np
from PIL import Image

a = [x for x in sys.argv[1:] if not x.startswith("--")]
if "--help" in sys.argv or len(a) < 2:
    print(__doc__); sys.exit()
gap = float(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else 14.0
g = np.asarray(Image.open(a[0]).convert("L")).astype(np.float32)
alpha = np.clip((200 - g) / (200 - 40), 0, 1)  # faint gray noise -> 0
h, w = alpha.shape
ys, xs = np.nonzero(alpha > 0.5)
cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
Y, X = np.mgrid[0:h, 0:w]
ang = np.degrees(np.arctan2(Y - cy, X - cx))
rad = np.hypot(Y - cy, X - cx)
# centerline radius: mean radius of rope pixels on plain arcs (30..60 deg off the knots, away from gaps)
sel = (alpha > 0.5)
d = np.abs(((ang + 360) % 90) - 45)  # 0 at a diagonal, 45 at a knot axis
plain = sel & (d > 18) & (d < 30)
r_c = float(np.median(rad[plain]))
erode = int(sys.argv[sys.argv.index("--erode") + 1]) if "--erode" in sys.argv else 0
if erode:
    from PIL import ImageFilter
    m = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(2 * erode + 1))
    alpha = np.asarray(m).astype(np.float32) / 255
alpha[d < gap] = 0
# crop to a square centered on the ring
half = int(np.percentile(rad[alpha > 0.5], 99.9) + 24)
alpha[rad > half - 4] = 0
out = np.zeros((h, w, 4), np.uint8)
out[..., 3] = (alpha * 255).astype(np.uint8)
box = (int(cx - half), int(cy - half), int(cx + half), int(cy + half))
im = Image.fromarray(out, "RGBA").crop(box)
im.save(a[1])
info = {"r_center_frac": r_c / (2 * half), "size": im.size[0]}
print(json.dumps(info))
