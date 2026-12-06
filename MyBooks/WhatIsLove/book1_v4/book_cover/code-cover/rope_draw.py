# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Draw the rope ring as a 4K alpha mask in code (no AI art): one thin twisted
rope on ONE circle, a compact interlaced (carrick-like) knot of two
rope loops woven over and under the ring at top, bottom, left and right,
and gaps only on the four diagonals where the signs sit.

Usage: uv run rope_draw.py [OUT.png] [--width 0.0384] [--gap 15] [--knot 1.3]

--width  rope width as a fraction of the circle radius (scales stroke = 3.2/270)
--gap    half gap in degrees around each diagonal
--knot   offset of each knot loop from the knot center, in rope widths (default 1.3)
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
out = args[0] if args else "assets/rope-mask3.png"
S = 4096
R = 0.42 * S
W = opt("--width", 0.0384) * R
GAP = opt("--gap", 15.0)
KC = opt("--knot", 1.3) * W  # loop center offset along the rope
KA, KB = 2.2 * W, 1.5 * W      # loop half width (along) and half height (across)
KW = 0.85                    # loop strand width / rope width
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


def write(y0, y1, x0, x1, a, edge, m=None):
    """Composite one strand over the mask: cut its outline, then add it (where m)."""
    sub = alpha[y0:y1, x0:x1]
    if m is not None:
        a, edge = a * m, edge * m
    alpha[y0:y1, x0:x1] = np.maximum(sub * (1 - edge), a)


def twist(d, s, n, w):
    body = np.clip((w / 2 - d) / 1.6 + 0.5, 0, 1)
    ph = (s / (0.75 * w) + n / w * 1.1) % 1.0
    return body * np.minimum(1, np.minimum(ph, 1 - ph) / 0.09)


def edge_of(d, w):
    return np.clip((w / 2 + 0.13 * w - d) / 1.6 + 0.5, 0, 1)


def ring(box=None, win=None):
    """The circle in closed form (box = y0, y1, x0, x1), cleared near the diagonals."""
    y0, y1, x0, x1 = box or (0, S, 0, S)
    Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32) + 0.5
    rad = np.hypot(X - C, Y - C)
    ang = np.degrees(np.arctan2(Y - C, X - C))
    d = np.abs(rad - R)
    a = twist(d, (ang + 180) * math.pi / 180 * R, -(rad - R), W)
    keep = np.abs(((ang + 360) % 90) - 45) >= GAP
    if win is not None:  # only the stretch of ring within win = (center deg, half width deg)
        keep = keep & (np.abs((ang - win[0] + 540) % 360 - 180) < win[1])
    write(y0, y1, x0, x1, a * keep, edge_of(d, W) * keep)


def stroke(p, wf=1.0, near=None):
    """One twisted strand along polyline p (image px), drawn over what is there."""
    p = dense(p)
    w = W * wf
    tree = cKDTree(p)
    x0, y0 = np.floor(p.min(0) - w).astype(int)
    x1, y1 = np.ceil(p.max(0) + w).astype(int)
    Y, X = np.mgrid[y0:y1, x0:x1]
    q = np.stack([X.ravel() + 0.5, Y.ravel() + 0.5], 1)
    d, i = tree.query(q, distance_upper_bound=w)
    ok = np.isfinite(d)
    d = np.where(ok, d, 9 * w)
    i = np.minimum(i, len(p) - 1)
    tan = p[np.minimum(i + 1, len(p) - 1)] - p[np.maximum(i - 1, 0)]
    tan /= np.maximum(np.hypot(*tan.T), 1e-6)[:, None]
    rel = q - p[i]
    n = rel[:, 0] * tan[:, 1] - rel[:, 1] * tan[:, 0]
    sh = Y.shape
    m = None
    if near is not None:  # only the stretch of strand within 1.4 w of point `near` (along the strand)
        j0 = int(np.argmin(np.hypot(*(p - near).T)))
        m = (np.abs(i - j0) < 1.4 * w).reshape(sh)
    write(y0, y1, x0, x1, twist(d, i, n, w).reshape(sh), edge_of(d, w).reshape(sh), m)
    return p


ring()
t = np.linspace(0, 2 * math.pi, 500)
for k in (-90, 0, 90, 180):
    L = polar(k, np.stack([-KC + KA * np.cos(t), KB * np.sin(t)], 1))
    Rl = polar(k, np.stack([KC + KA * np.cos(t), KB * np.sin(t)], 1))
    stroke(L, KW)
    stroke(Rl, KW)
    pt = lambda u, v: polar(k, np.array([[u, v]], float))[0]
    # weave: the ring passes over the outer ends of both loops and under their inner sides;
    # the two loops swap over/under at their top and bottom crossings
    for u in (-KC - KA, KC + KA):
        x, y = pt(u, 0)
        if True:
            b = (int(y - 2 * W), int(y + 2 * W), int(x - 2 * W), int(x + 2 * W))
            ring(b, (k + math.degrees(u / R), math.degrees(1.0 * W / R)))
    vm = KB * math.sqrt(max(0.0, 1 - (KC / KA) ** 2))
    x, y = pt(0, vm); stroke(L, KW, near=(x, y))      # left loop over at the top crossing
    x, y = pt(0, -vm); stroke(Rl, KW, near=(x, y))    # right loop over at the bottom crossing

img = np.zeros((S, S, 4), np.uint8)
img[..., 3] = (alpha * 255).astype(np.uint8)
Image.fromarray(img, "RGBA").save(out)
print(json.dumps({"r_center_frac": R / S, "width_px": W}))
