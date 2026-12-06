# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Cut the crucifix out of its plain white background (color key + flood fill from the edges).

Usage: uv run cutout.py assets/crucifix-raw.png assets/crucifix.png
Writes a transparent PNG cropped to the crucifix, with a soft 1-2 px edge.
"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage

if "--help" in sys.argv or len(sys.argv) < 3:
    print(__doc__); sys.exit()
im = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32)
# distance from the background color (sampled at the corners)
bg = np.median(np.concatenate([im[:20, :20].reshape(-1, 3), im[-20:, -20:].reshape(-1, 3)]), axis=0)
dist = np.sqrt(((im - bg) ** 2).sum(-1))
near = dist < 28
# background = near-white pixels connected to the border
lab, _ = ndimage.label(near)
border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
# enclosed holes (between the arms and the crossbar): near-white islands of real size
sizes = ndimage.sum(near, lab, range(1, lab.max() + 1))
holes = {i + 1 for i, n in enumerate(sizes) if n > 400}
bgmask = np.isin(lab, list(border | holes))
alpha = (~bgmask).astype(np.float32)
# soft edge: ramp by color distance in a thin band
edge = ndimage.binary_dilation(~bgmask, iterations=2) & ~ndimage.binary_erosion(~bgmask, iterations=2)
ramp = np.clip((dist - 8) / 40, 0, 1)
alpha[edge] = ramp[edge]
alpha = ndimage.gaussian_filter(alpha, 0.6)
# remove the white fringe: un-premultiply against the background color
a = np.clip(alpha, 1e-3, 1)[..., None]
rgb = np.clip((im - bg * (1 - a)) / a, 0, 255)
out = np.dstack([rgb, alpha[..., None] * 255]).astype(np.uint8)
ys, xs = np.where(alpha > 0.02)
out = out[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
Image.fromarray(out, "RGBA").save(sys.argv[2])
print("saved", sys.argv[2], out.shape)
