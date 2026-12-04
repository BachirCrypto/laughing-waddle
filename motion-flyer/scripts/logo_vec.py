"""Vectorises the 'Journée Internationale de la Positivité' logo from the gala visual
(2x the flyer-3 resolution) into SVG paths expressed in flyer-3 pixel coordinates:
glyphs (one entry per letter, in writing order), icon parts (ring, africa, swoosh, ball, dots).
Output: assets/logo_vec.json"""
import json, os, sys
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GALA = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'sources', 'flyer_gala.jpg')
MAT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'sources', 'gala_logo_to_flyer.npy')
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, '..', 'projet', 'assets', 'logo_vec.json')
DBG = os.environ.get('LOGO_DEBUG_DIR')

X0, Y0, X1, Y1 = 455, 430, 1235, 670
UP = 4
g = cv2.imread(GALA)
crop = g[Y0:Y1, X0:X1]
c = crop.astype(np.float32)
B, G, R = c[..., 0], c[..., 1], c[..., 2]
mn = np.minimum(np.minimum(R, G), B); mx = np.maximum(np.maximum(R, G), B)
white0 = (mn > 185) & (mx - mn < 60)
gold0 = (R > 165) & (R - B > 70) & (G > 70)
fg0 = (white0 | gold0).astype(np.uint8)
bgmask = cv2.dilate(fg0, np.ones((7, 7), np.uint8))
bg = cv2.inpaint(crop, bgmask, 6, cv2.INPAINT_TELEA).astype(np.float32)
bmn = np.minimum(np.minimum(bg[..., 0], bg[..., 1]), bg[..., 2])
# white matte
aw = np.clip((mn - bmn) / np.maximum(1, 247 - bmn), 0, 1)
aw *= cv2.dilate(white0.astype(np.uint8), np.ones((3, 3), np.uint8))
# gold matte: projection on (gold - bg)
ref = np.array([40, 165, 245], np.float32)                 # BGR gold
d = ref[None, None] - bg
ag = np.clip(((c - bg) * d).sum(-1) / np.maximum(1, (d * d).sum(-1)), 0, 1)
ag *= cv2.dilate(gold0.astype(np.uint8), np.ones((3, 3), np.uint8))
ag = np.clip(ag * 1.15, 0, 1)


def up_bin(a, sig=1.3, thr=0.5):
    u = cv2.resize(a, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    u = cv2.GaussianBlur(u, (0, 0), sig)
    return (u > thr).astype(np.uint8)


A = np.load(MAT)


def to_f3(pts4):
    """4x crop pixel coords -> flyer-3 coords"""
    p = (pts4 + 0.5) / UP - 0.5 + np.array([X0, Y0], np.float32)
    return p @ A[:, :2].T + A[:, 2]


def contours_to_path(mask, eps=0.9):
    cs, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    subs = []
    for cc in cs:
        if len(cc) < 6:
            continue
        ap = cv2.approxPolyDP(cc, eps, True)[:, 0, :].astype(np.float32)
        if len(ap) < 3:
            continue
        p = to_f3(ap)
        subs.append({'d': 'M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in p) + 'Z', 'n': len(p),
                     'len': float(np.sum(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)))})
    subs.sort(key=lambda s: -s['len'])
    return subs


def bbox_f3(mask):
    ys, xs = np.where(mask)
    p = to_f3(np.array([[xs.min(), ys.min()], [xs.max(), ys.max()]], np.float32))
    return [float(p[0, 0]), float(p[0, 1]), float(p[1, 0]), float(p[1, 1])]


# --------------------------------------------------------------- text glyphs
ICON_X = 240                                    # crop x (1x) separating icon from text
wb = up_bin(aw, 1.8); gb = up_bin(ag, 1.8)
wb[:, :ICON_X * UP] = 0; gb[:, :ICON_X * UP] = 0
glyphs = []
for col, mb in (('white', wb), ('gold', gb)):
    n, lab, st, cen = cv2.connectedComponentsWithStats(mb)
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if area < 40 * UP * UP / 4:
            continue
        glyphs.append({'col': col, 'mask': (lab == i), 'x': x / UP, 'y': y / UP, 'w': w / UP, 'h': h / UP,
                       'cx': cen[i][0] / UP, 'cy': cen[i][1] / UP, 'area': area / UP / UP})
# lines (crop 1x coords): JOURNÉE ~ y 35-80, INTERNATIONALE ~ 85-125, POSITIVITÉ gold, DE LA white small vertical at left
def line_of(gl):
    if gl['col'] == 'gold':
        return 'positivite'
    if gl['cx'] < 300 and gl['cy'] > 135:
        return 'dela'
    return 'journee' if gl['cy'] < 82 else 'internationale'
for gl in glyphs:
    gl['line'] = line_of(gl)
# merge accents (small parts) into the glyph below them
def merge_small(lst):
    big = [q for q in lst if q['area'] >= 90]
    small = [q for q in lst if q['area'] < 90]
    for s in small:
        best = min(big, key=lambda b: abs(b['cx'] - s['cx']) + 0.3 * abs(b['cy'] - s['cy']))
        best['mask'] = best['mask'] | s['mask']
    return big
out_glyphs = []
order = [('journee', lambda q: q['cx']), ('internationale', lambda q: q['cx']),
         ('dela', lambda q: -q['cy']), ('positivite', lambda q: q['cx'])]
for line, key in order:
    lst = [q for q in glyphs if q['line'] == line]
    if line != 'dela':
        lst = merge_small(lst)
    lst.sort(key=key)
    for q in lst:
        m = q['mask'].astype(np.uint8)
        out_glyphs.append({'line': line, 'col': q['col'], 'sub': contours_to_path(m), 'box': bbox_f3(m)})
    print(line, len(lst), [round(q['area']) for q in lst])

# --------------------------------------------------------------- icon
icon_w = aw.copy(); icon_w[:, ICON_X:] = 0
icon_g = ag.copy(); icon_g[:, ICON_X:] = 0
ib = up_bin(icon_w, sig=1.0); rb = up_bin(icon_g, sig=1.6)
n, lab, st, cen = cv2.connectedComponentsWithStats(ib)
parts = sorted([(st[i][4], i) for i in range(1, n)], reverse=True)
icon = {'dots': []}
named = {}
for area, i in parts:
    x, y, w, h = st[i][:4]
    a1 = area / UP / UP
    if a1 > 300 and 'big1' not in named:
        named['big1'] = i
    elif a1 > 300 and 'big2' not in named:
        named['big2'] = i
    elif a1 > 40 and 'ball' not in named and 0.7 < w / h < 1.4:
        named['ball'] = i
    elif a1 >= 0.8:
        cx, cy = cen[i]
        p = to_f3(np.array([[cx, cy]], np.float32))[0]
        r = np.sqrt(area / np.pi) / UP * A[0, 0]
        icon['dots'].append([round(float(p[0]), 2), round(float(p[1]), 2), round(float(max(r, 0.35)), 2)])
# big1 / big2: the one lower is the swoosh
b1, b2 = named['big1'], named['big2']
sw, af = (b1, b2) if cen[b1][1] > cen[b2][1] else (b2, b1)
icon['africa'] = contours_to_path((lab == af).astype(np.uint8), 0.8)
icon['swoosh'] = contours_to_path((lab == sw).astype(np.uint8), 0.8)
if 'ball' in named:
    icon['ball'] = contours_to_path((lab == named['ball']).astype(np.uint8), 0.6)
    bc = to_f3(np.array([cen[named['ball']]], np.float32))[0]
    icon['ball_c'] = [float(bc[0]), float(bc[1])]
# ring: largest gold component(s) in icon
n2, lab2, st2, cen2 = cv2.connectedComponentsWithStats(rb)
keep = np.zeros_like(rb)
for i in range(1, n2):
    if st2[i][4] > 60 * UP * UP:
        keep[lab2 == i] = 1
icon['ring'] = contours_to_path(keep, 0.8)
ys, xs = np.where(keep > 0)
pts = to_f3(np.stack([xs, ys], 1).astype(np.float32)[::7])
# circle fit (Kasa)
Am = np.c_[2 * pts, np.ones(len(pts))]; bm = (pts ** 2).sum(1)
sol = np.linalg.lstsq(Am, bm, rcond=None)[0]
cx, cy = sol[0], sol[1]; rr = np.sqrt(sol[2] + cx * cx + cy * cy)
ang = np.degrees(np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx))
icon['ring_fit'] = {'cx': float(cx), 'cy': float(cy), 'r': float(rr)}
# angular extent (handle wrap): find the largest empty gap
hist = np.zeros(360, bool); hist[(np.round(ang).astype(int)) % 360] = True
gaps = []; run = 0
for k in range(720):
    if not hist[k % 360]:
        run += 1
    else:
        if run: gaps.append((run, (k - run) % 360, k % 360))
        run = 0
gap = max(gaps)
icon['ring_fit']['a0'] = float(gap[2]); icon['ring_fit']['a1'] = float(gap[2] + 360 - gap[0])
sw_m = (lab == sw)
ys, xs = np.where(sw_m)
icon['swoosh_box'] = bbox_f3(sw_m)
icon['africa_box'] = bbox_f3(lab == af)

# dotted world map: kept as a bitmap (dot pitch ~1 flyer px), lavender matte
from PIL import Image
fit = icon['ring_fit']
inv = np.linalg.inv(np.vstack([A, [0, 0, 1]]))
ccx, ccy, _ = inv @ np.array([fit['cx'], fit['cy'], 1]); ccx -= X0; ccy -= Y0
rad = fit['r'] / A[0, 0]
yy, xx = np.mgrid[0:Y1 - Y0, 0:X1 - X0]
inside = ((xx - ccx) ** 2 + (yy - ccy) ** 2) < (rad - 6) ** 2
solid = cv2.resize(((lab == af) | (lab == sw) | ((lab == named['ball']) if 'ball' in named else False)).astype(np.uint8), (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_NEAREST)
solid = cv2.dilate(solid, np.ones((5, 5), np.uint8)) > 0
reg = inside & ~solid & (xx < ccx + 10) & (yy < ccy + 30)
floor = cv2.GaussianBlur(cv2.erode(mn, np.ones((5, 5), np.uint8)), (0, 0), 2)
am = np.clip((mn - floor - 18) / 110, 0, 1) * reg
am = am * (cv2.GaussianBlur((am > 0.25).astype(np.float32), (0, 0), 3) > 0.12)
ys, xs = np.where(am > 0.05)
mx0, my0, mx1, my1 = xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3
rgbm = np.zeros((my1 - my0, mx1 - mx0, 4), np.uint8)
rgbm[..., 0] = 236; rgbm[..., 1] = 226; rgbm[..., 2] = 255
rgbm[..., 3] = (am[my0:my1, mx0:mx1] * 255).astype(np.uint8)
Image.fromarray(rgbm).save(os.path.join(os.path.dirname(OUT), 'logo_map.png'))
o = A @ np.array([mx0 + X0, my0 + Y0, 1.0])
icon['map'] = {'src': 'logo_map.png', 'x': float(o[0]), 'y': float(o[1]), 'iw': int(mx1 - mx0), 'ih': int(my1 - my0), 's': float(A[0, 0])}
icon['dots'] = []
print('map', icon['map'])

# --------------------------------------------------------------- colours
gold_rows = []
gm = (ag > 0.85)
ys_ = np.where(gm.any(1))[0]
for y in range(ys_.min(), ys_.max() + 1, 2):
    sel = crop[y][gm[y]]
    if len(sel) > 5:
        b_, g_, r_ = np.median(sel, 0)
        gold_rows.append([float(to_f3(np.array([[0, y * UP]], np.float32))[0][1]), int(r_), int(g_), int(b_)])
ring_cols = crop[(cv2.resize(keep, (X1 - X0, Y1 - Y0)) > 0) & (ag > 0.8)]
res = {'glyphs': out_glyphs, 'icon': icon, 'gold_rows': gold_rows,
       'ring_col': [int(v) for v in np.median(ring_cols, 0)[::-1]] if len(ring_cols) else [240, 150, 40]}
json.dump(res, open(OUT, 'w'))
print('glyphs', len(out_glyphs), 'dots', len(icon['dots']), 'ring', icon['ring_fit'], 'ringcol', res['ring_col'])

# debug render
S = 6
dbg = np.zeros((int(130 * S), int(400 * S), 3), np.uint8)
dbg[:] = (60, 10, 50)
def poly(d):
    pts = [list(map(float, p.split())) for p in d[1:-1].split('L')]
    return (np.array(pts) - [95, 105]) * S
for gl in out_glyphs:
    col = (255, 255, 255) if gl['col'] == 'white' else (40, 170, 250)
    cv2.fillPoly(dbg, [poly(s['d']).astype(np.int32) for s in gl['sub']], col)
for key in ('africa', 'swoosh', 'ball'):
    if key in icon:
        cv2.fillPoly(dbg, [poly(s['d']).astype(np.int32) for s in icon[key]], (255, 255, 255))
cv2.fillPoly(dbg, [poly(s['d']).astype(np.int32) for s in icon['ring']], (30, 140, 240))
for x, y, r in icon['dots']:
    cv2.circle(dbg, (int((x - 95) * S), int((y - 105) * S)), max(1, int(r * S)), (230, 200, 230), -1)
if DBG:
    cv2.imwrite(os.path.join(DBG, 'logo_vec_dbg.png'), dbg)
