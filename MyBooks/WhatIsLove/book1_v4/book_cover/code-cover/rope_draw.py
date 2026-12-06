# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Draw the rope ring as a 4K alpha mask in code (no AI art): one thin twisted
rope on ONE circle, a small figure-eight knot at top, bottom, left and right,
and gaps only on the four diagonals where the signs sit.

Usage: uv run rope_draw.py [OUT.png] [--width 0.024] [--gap 15] [--knot 1.5]

--width  rope width as a fraction of the circle radius (scales stroke = 3.2/270 -> 0.024 is about 2x)
--gap    half gap in degrees around each diagonal
--knot   figure-eight half width in rope widths (default 2.6)
Prints {"r_center_frac": ...} for build_cover.py --rope-rfrac.
"""
import sys, json, math
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree


def opt(name, d):
    return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else d


if "--help" in sys.argv:
    print(__doc__); sys.exit()
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not sys.argv[i - 1].startswith("--")]
out = args[0] if args else "assets/rope-mask2.png"
S = 4096
R = 0.42 * S
W = opt("--width", 0.024) * R
GAP = opt("--gap", 15.0)
KH = opt("--knot", 2.6) * W  # figure-eight half width (along the rope)
KV = 1.25 * W                # figure-eight half height factor (across the rope)
C = S / 2


def polar(ang0, uv):
    """local (u along the circle, v outward) -> image xy around angle ang0 (deg)."""
    u, v = uv[:, 0], uv[:, 1]
    a = math.radians(ang0) + u / R
    rr = R + v
    return np.stack([C + rr * np.cos(a), C + rr * np.sin(a)], 1)


def dense(p, step=1.0):
    seg = np.hypot(*np.diff(p, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    t = np.arange(0, s[-1], step)
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1)


alpha = np.zeros((S, S), np.float32)


def stroke(p, phase0=0.0, cut=True, wf=1.0):
    """Draw one twisted strand (polyline p, image px) on top of what is there."""
    p = dense(p)
    W = globals()["W"] * wf
    tree = cKDTree(p)
    pad = W
    x0, y0 = np.floor(p.min(0) - pad).astype(int)
    x1, y1 = np.ceil(p.max(0) + pad).astype(int)
    Y, X = np.mgrid[y0:y1, x0:x1]
    q = np.stack([X.ravel() + 0.5, Y.ravel() + 0.5], 1)
    d, i = tree.query(q, distance_upper_bound=pad)
    ok = np.isfinite(d)
    i = np.minimum(i, len(p) - 1)
    tan = p[np.minimum(i + 1, len(p) - 1)] - p[np.maximum(i - 1, 0)]
    tan /= np.maximum(np.hypot(*tan.T), 1e-6)[:, None]
    rel = q - p[i]
    n = rel[:, 0] * tan[:, 1] - rel[:, 1] * tan[:, 0]  # signed offset
    body = np.clip((W / 2 - d) / 1.6 + 0.5, 0, 1)
    ph = (i / (0.75 * W) + n / W * 1.1 + phase0) % 1.0
    groove = np.minimum(1, np.minimum(ph, 1 - ph) / 0.09)
    a = np.where(ok, body * groove, 0)
    sub = alpha[y0:y1, x0:x1].ravel()
    if cut:  # clear a thin outline so the strand reads as passing over
        edge = np.where(ok, np.clip((W / 2 + 0.12 * W - d) / 1.6 + 0.5, 0, 1), 0)
        sub = sub * (1 - edge)
    sub = np.maximum(sub, a)
    alpha[y0:y1, x0:x1] = sub.reshape(Y.shape)


t = np.linspace(0, 2 * math.pi, 400)
lem = np.stack([KH * np.cos(t) / (1 + np.sin(t) ** 2),
                KV * 1.9 * np.sin(t) * np.cos(t) / (1 + np.sin(t) ** 2)], 1)
# the circle itself, computed in closed form (fast): one strand, cleared near the diagonals
Yg, Xg = np.mgrid[0:S, 0:S].astype(np.float32) + 0.5
rad = np.hypot(Xg - C, Yg - C)
ang = np.degrees(np.arctan2(Yg - C, Xg - C))
dd = np.abs(rad - R)
nn = rad - R
ph = ((ang + 180) * math.pi / 180 * R / (0.75 * W) - nn / W * 1.1) % 1.0
ring = np.clip((W / 2 - dd) / 1.6 + 0.5, 0, 1) * np.minimum(1, np.minimum(ph, 1 - ph) / 0.09)
ring[np.abs(((ang + 360) % 90) - 45) < GAP] = 0
alpha[:] = ring
del Yg, Xg, rad, ang, dd, nn, ph, ring
for k in (-90, 0, 90, 180):
    stroke(polar(k, lem), 0.3, wf=0.82)

img = np.zeros((S, S, 4), np.uint8)
img[..., 3] = (alpha * 255).astype(np.uint8)
Image.fromarray(img, "RGBA").save(out)
print(json.dumps({"r_center_frac": R / S, "width_px": W}))
