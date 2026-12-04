"""Organizer cut out from the gala-dinner visual (sharper, 1.41x the flyer resolution), placed on
flyer 3 with the SIFT similarity (gala -> flyer 3) refined by a dense optical flow, so that it lies
exactly on the poster's portrait, and colour-graded to the poster.
Writes assets/org_hero.png + manifest entry 'org_hero' {x, y, w, h, matrix} where matrix maps
image pixels to flyer pixels (CSS matrix(a,b,c,d,e,f) with origin 0 0, relative to x,y)."""
import json, os, sys
import cv2
import numpy as np
from rembg import new_session, remove
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GALA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'sources', 'flyer_gala.jpg')
MAT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'sources', 'gala_to_flyer.npy')
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, '..', 'projet', 'assets')
FLYER = sys.argv[4] if len(sys.argv) > 4 else os.path.join(HERE, '..', 'sources', 'flyer_organisateur.jpg')

g = cv2.imread(GALA)
X0, Y0 = 560, 760                      # crop holding the organizer
crop = g[Y0:, X0:]
rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
sess = new_session('u2net_human_seg')
m = np.array(remove(Image.fromarray(rgb), session=sess, only_mask=True, post_process_mask=True)).astype(np.float32) / 255
h, w = m.shape
core = (m > 0.5).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(core)
core = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
ff = core.copy(); pad = np.zeros((h + 2, w + 2), np.uint8)
cv2.floodFill(ff, pad, (0, 0), 1); core[ff == 0] = 1
# keep the soft matte on the hair / edges, solid inside
inner = cv2.erode(core, np.ones((7, 7), np.uint8)).astype(np.float32)
a = np.maximum(m * core, inner)
a = cv2.GaussianBlur(a, (0, 0), 0.7)
# bust: fade out the bottom (programme box edge and gold bar below)
yy = (np.arange(h) + Y0)[:, None].astype(np.float32)
fade = np.clip((1660 - yy) / (1660 - 1440), 0, 1)
fade = fade * fade * (3 - 2 * fade)
a = a * fade
M = np.load(MAT)                       # flyer = M @ [gx, gy, 1]
man = os.path.join(OUT, 'manifest.json')
mf = json.load(open(man))
lay = mf['layers']['organizer']
fl = cv2.cvtColor(cv2.imread(FLYER), cv2.COLOR_BGR2RGB).astype(np.float32)
FH, FW = fl.shape[:2]
oa = np.array(Image.open(os.path.join(OUT, lay['src'])))[..., 3].astype(np.float32) / 255
Mc = M.copy(); Mc[:, 2] += M[:, :2] @ np.array([X0, Y0], np.float64)   # crop px -> flyer px
Mi = cv2.invertAffineTransform(Mc)                                    # flyer px -> crop px
s = float(np.hypot(M[0, 0], M[1, 0])); U = 1 / s                      # output grid: gala resolution, flyer-aligned
ys, xs = np.where(a > 0.01)
fc = np.array([[xs.min(), ys.min()], [xs.max(), ys.min()], [xs.min(), ys.max()], [xs.max(), ys.max()]], np.float64) @ Mc[:, :2].T + Mc[:, 2]
fx0, fy0 = np.floor(fc.min(0)).astype(int); fx1, fy1 = np.ceil(fc.max(0)).astype(int)
gw, gh = int(np.ceil((fx1 - fx0) * U)), int(np.ceil((fy1 - fy0) * U))
GX, GY = np.meshgrid(np.arange(gw, dtype=np.float32), np.arange(gh, dtype=np.float32))
to_fx = lambda u: (fx0 + (u + 0.5) / U - 0.5).astype(np.float32)
to_fy = lambda v: (fy0 + (v + 0.5) / U - 0.5).astype(np.float32)
FX, FY = to_fx(GX), to_fy(GY)


def from_crop(img, dx=0, dy=0, interp=cv2.INTER_LINEAR):
    """sample a gala-crop image on the grid (optionally displaced by a grid-px flow)"""
    fx, fy = to_fx(GX + dx), to_fy(GY + dy)
    mx = (Mi[0, 0] * fx + Mi[0, 1] * fy + Mi[0, 2]).astype(np.float32)
    my = (Mi[1, 0] * fx + Mi[1, 1] * fy + Mi[1, 2]).astype(np.float32)
    return cv2.remap(img, mx, my, interp, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


Fg = cv2.remap(fl, FX, FY, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
ow = cv2.remap(oa, FX - lay['x'], FY - lay['y'], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
ss = lambda v, lo, hi: np.clip((v - lo) / (hi - lo), 0, 1) ** 2 * (3 - 2 * np.clip((v - lo) / (hi - lo), 0, 1))
valid = (1 - ss(FY, 505, 535)) * (1 - ss(FX, FW - 6, FW - 1))       # above the card rows, inside the poster


def colour_fit(src, al, sel_extra):
    sel = (cv2.erode((al > 0.97).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0) & (ow > 0.97) & sel_extra
    Xc = np.c_[src[sel].astype(np.float64), np.ones(sel.sum())]; Yc = Fg[sel].astype(np.float64)
    keep = np.ones(len(Xc), bool)
    for _ in range(3):
        C = np.linalg.lstsq(Xc[keep], Yc[keep], rcond=None)[0]
        r = np.linalg.norm(Xc @ C - Yc, axis=1)
        keep = r < 2.5 * np.median(r[keep]) + 1
    print('colour fit on', keep.sum(), 'px, residual', round(float(np.median(r[keep])), 2))
    return np.clip(np.c_[src.reshape(-1, 3).astype(np.float64), np.ones(src.shape[0] * src.shape[1])] @ C, 0, 255).reshape(src.shape).astype(np.float32)


# 1. similarity placement + global colour match, 2. dense flow: the portrait on the poster is slightly
# reshaped (wider head) compared with the gala photo, a similarity alone leaves a double contour
G0 = from_crop(rgb.astype(np.float32)); A0 = from_crop(a)
B0 = colour_fit(G0, A0, FY < 525)
bgc = np.float32([70, 30, 130])
ov, av = ow * valid, A0 * valid
gray = lambda im: cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
Fc = gray(Fg * ov[..., None] + bgc * (1 - ov[..., None]))
Gc = gray(B0 * av[..., None] + bgc * (1 - av[..., None]))
dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
flow = dis.calc(Fc, Gc, None)                                     # Fc(p) ~ Gc(p + flow(p))
wf = cv2.dilate((np.maximum(ov, av) > 0.5).astype(np.uint8), np.ones((21, 21), np.uint8)).astype(np.float32)
sm = lambda f, sg: cv2.GaussianBlur(f, (0, 0), sg)
near = np.dstack([sm(flow[..., k] * wf, 5) for k in range(2)]) / np.maximum(sm(wf, 5), 1e-4)[..., None]
far = np.dstack([sm(flow[..., k] * wf, 45) for k in range(2)]) / np.maximum(sm(wf, 45), 1e-4)[..., None]
cw = np.clip(sm(wf, 5) / 0.5, 0, 1)[..., None]
flow = near * cw + far * (1 - cw)
mag = np.hypot(flow[..., 0], flow[..., 1]) / U
print(f'flow (flyer px): median {np.median(mag[ov > 0.5]):.2f}, p95 {np.percentile(mag[ov > 0.5], 95):.2f}, max {mag[ov > 0.5].max():.2f}')
Gw = from_crop(rgb.astype(np.float32), flow[..., 0], flow[..., 1], cv2.INTER_LANCZOS4)
aw = np.clip(from_crop(a, flow[..., 0], flow[..., 1]), 0, 1)
# colour grading of the gala photo -> the flyer's: affine colour transform, then the flyer's local
# lighting (low frequencies) under the sharp details of the gala photo (high frequencies)
base = colour_fit(Gw, aw, FY < 525)
wv = cv2.erode(((aw > 0.97) & (ow > 0.97) & (FY < 530)).astype(np.float32), np.ones((7, 7), np.uint8))
SIG = 14 * U
D = sm((Fg - base) * wv[..., None], SIG) / np.maximum(sm(wv, SIG), 1e-4)[..., None]
conf = np.clip(sm(wv, SIG) / 0.35, 0, 1)[..., None]
out = base + D * conf
out = np.clip(out + 0.35 * (out - cv2.GaussianBlur(out, (0, 0), 1.1)), 0, 255).astype(np.uint8)   # light unsharp for the close-ups
chk = (ow > 0.5) & (aw > 0.5) & (FY < 525)
print('mean abs diff vs poster', round(float(np.abs(out.astype(np.float32) - Fg)[chk].mean()), 2))
# the sharper gala cut-out is only needed on the head and the collar (the zooms); lower down the
# poster's own layer shows (no gala-shirt print, the shoulder under the speaker cards stays the poster's).
# Past the poster's right edge there is no poster layer: the gala shoulder stays there.
aw = aw * np.maximum(1 - ss(FY, 445, 500), ss(FX, FW - 10, FW + 2))
ys, xs = np.where(aw > 0.01)
bx0, by0, bx1, by1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
rgba = np.dstack([out, (aw * 255).astype(np.uint8)])[by0:by1, bx0:bx1]
Image.fromarray(rgba).save(os.path.join(OUT, 'org_hero.png'), optimize=True)
if os.environ.get('ORG_DEBUG_DIR'):
    ck = ((GX // 24 + GY // 24) % 2 == 0)[..., None]
    comp = Fg * (1 - aw[..., None]) + out * aw[..., None]
    cv2.imwrite(os.path.join(os.environ['ORG_DEBUG_DIR'], 'org_hero_check.jpg'),
                cv2.cvtColor(np.where(ck, comp, Fg).astype(np.uint8), cv2.COLOR_RGB2BGR))
entry = {'src': 'org_hero.png', 'iw': int(bx1 - bx0), 'ih': int(by1 - by0),
         'x': int(fx0), 'y': int(fy0), 'w': int(np.ceil((bx1 - bx0) / U)) + 1, 'h': int(np.ceil((by1 - by0) / U)) + 1,
         'matrix': [s, 0.0, 0.0, s, float(bx0 / U), float(by0 / U)]}
mf['layers']['org_hero'] = entry
json.dump(mf, open(man, 'w'))
print(entry)

# display version of the flyer-3 organizer layer: the part reconstructed under the speaker cards
# (left of the body, below the card-row top) is faded out, it is never visible on the final poster
o = np.array(Image.open(os.path.join(OUT, lay['src'])).convert('RGBA')).astype(np.float32)
hh, ww = o.shape[:2]
X = np.arange(ww)[None, :] + lay['x']; Y = np.arange(hh)[:, None] + lay['y']
ss = lambda v, a, b: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
keep = np.maximum(ss(X, 640, 770), 1 - ss(Y, 528, 600)) * (1 - (1 - ss(X, 520, 610)) * ss(Y, 440, 480))
o[..., 3] *= keep
Image.fromarray(o.astype(np.uint8)).save(os.path.join(OUT, 'organizer_disp.png'), optimize=True)
mf['layers']['organizer_disp'] = dict(lay, src='organizer_disp.png')
json.dump(mf, open(man, 'w'))
print('organizer_disp written')
