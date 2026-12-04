"""Bake a liquid-glass refraction into the photo, under the panel area.

The HTML layer (cadre.html) then draws the tint, rim highlights and text on top.
Usage: python3 make_glass.py <photo> <out.png> <x> <y> <w> <h> <radius> [scale]
(all geometry in CSS pixels of the 941px-wide layout)
"""
import sys

import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

src, out = sys.argv[1], sys.argv[2]
x, y, w, h, r = (float(v) for v in sys.argv[3:8])
S = float(sys.argv[8]) if len(sys.argv) > 8 else 2.0

im = Image.open(src).convert("RGB")
W, H = int(im.width * S), int(im.height * S)
im = im.resize((W, H), Image.LANCZOS)
im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
base = np.asarray(im).astype(np.float32)

x, y, w, h, r = x * S, y * S, w * S, h * S, r * S
cx, cy = x + w / 2, y + h / 2

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
# signed distance to a rounded rectangle (negative inside)
qx = np.abs(xx - cx) - (w / 2 - r)
qy = np.abs(yy - cy) - (h / 2 - r)
outside = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
inside = np.minimum(np.maximum(qx, qy), 0)
sdf = outside + inside - r

# outward normal from the sdf gradient
gy, gx = np.gradient(sdf)
norm = np.hypot(gx, gy) + 1e-6
nx, ny = gx / norm, gy / norm

# bezel: the rim where the glass is curved and bends the light
bezel = 40 * S
depth = np.clip(-sdf / bezel, 0, 1)          # 0 at edge, 1 past the bezel
bend = (1 - depth) ** 2.2                      # strongest right at the rim
bend[sdf > 0] = 0

def sample(img, sx, sy):
    sx = np.clip(sx, 0, W - 1.001)
    sy = np.clip(sy, 0, H - 1.001)
    x0, y0 = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
    fx, fy = (sx - x0)[..., None], (sy - y0)[..., None]
    a = img[y0, x0]
    b = img[y0, x0 + 1]
    c = img[y0 + 1, x0]
    d = img[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

# Pull the picture from outside the panel into the rim (convex lens edge),
# with a slight per-channel spread for chromatic fringing.
mag = 64 * S
chans = []
for k, spread in enumerate((1.14, 1.0, 0.86)):
    sx = xx + nx * bend * mag * spread
    sy = yy + ny * bend * mag * spread
    chans.append(sample(base, sx, sy)[..., k])
refr = np.stack(chans, axis=-1)

# Frost: blur the refracted image, lift saturation a touch
frost = Image.fromarray(np.clip(refr, 0, 255).astype(np.uint8))
frost = frost.filter(ImageFilter.GaussianBlur(radius=11 * S))
frost = ImageEnhance.Color(frost).enhance(1.35)
frost = np.asarray(frost).astype(np.float32)

# Keep the rim a bit sharper than the centre so the bend stays visible
sharp_rim = np.clip(bend * 1.4, 0, 1)[..., None] * 0.35
glass = frost * (1 - sharp_rim) + refr * sharp_rim

# Anti-aliased mask of the panel
mask = np.clip(0.5 - sdf, 0, 1)[..., None]
outimg = base * (1 - mask) + glass * mask
Image.fromarray(np.clip(outimg, 0, 255).astype(np.uint8)).save(out)
print("wrote", out, W, H)
