"""Organizer cut out from the gala-dinner visual (sharper, 1.41x the flyer resolution),
placed in flyer-3 space with the similarity found by SIFT registration (gala -> flyer 3).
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
ys, xs = np.where(a > 0.01)
bx0, by0, bx1, by1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
rgba = np.dstack([rgb, (np.clip(a, 0, 1) * 255).astype(np.uint8)])[by0:by1, bx0:bx1]
Image.fromarray(rgba).save(os.path.join(OUT, 'org_hero.png'), optimize=True)

M = np.load(MAT)                       # flyer = M @ [gx, gy, 1]
A = M[:, :2]
off = A @ np.array([X0 + bx0, Y0 + by0], np.float64) + M[:, 2]
# bounding box of the transformed image in flyer space
corners = np.array([[0, 0], [bx1 - bx0, 0], [0, by1 - by0], [bx1 - bx0, by1 - by0]], np.float64)
fc = corners @ A.T + off
fx0, fy0 = np.floor(fc.min(0)); fx1, fy1 = np.ceil(fc.max(0))
entry = {'src': 'org_hero.png', 'iw': int(bx1 - bx0), 'ih': int(by1 - by0),
         'x': int(fx0), 'y': int(fy0), 'w': int(fx1 - fx0), 'h': int(fy1 - fy0),
         'matrix': [float(A[0, 0]), float(A[1, 0]), float(A[0, 1]), float(A[1, 1]), float(off[0] - fx0), float(off[1] - fy0)]}
man = os.path.join(OUT, 'manifest.json')
mf = json.load(open(man))
mf['layers']['org_hero'] = entry
json.dump(mf, open(man, 'w'))
print(entry)

# display version of the flyer-3 organizer layer: the part reconstructed under the speaker cards
# (left of the body, below the card-row top) is faded out, it is never visible on the final poster
lay = mf['layers']['organizer']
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
