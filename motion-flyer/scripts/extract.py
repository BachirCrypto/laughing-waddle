"""Decompose flyer 3 into animatable layers.

Every element is cut out of the flattened JPEG and the hole it leaves is
filled (push-pull) so the layers re-compose to the original at rest.
Texts are un-mixed from their background and split into glyphs.
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from geom import *
import numpy as np, cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_IMG = os.path.join(HERE, '..', 'sources', 'flyer_organisateur.jpg')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'projet', 'assets')
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    os.remove(os.path.join(OUT, f))

I = np.asarray(Image.open(SRC_IMG).convert('RGB')).astype(np.float32)
H, W = I.shape[:2]
G = I[..., 1]
manifest = {'w': W, 'h': H, 'layers': {}, 'texts': {}}


# ---------------------------------------------------------------- helpers
def pushpull(img, known):
    known = known.astype(np.float32)
    pyr = []
    cI = img * known[..., None]; cW = known.copy()
    while True:
        pyr.append((cI, cW))
        h, w = cW.shape
        if h <= 2 or w <= 2:
            break
        nh, nw = (h + 1) // 2, (w + 1) // 2
        cI = cv2.resize(cI, (nw, nh), interpolation=cv2.INTER_AREA)
        cW = cv2.resize(cW, (nw, nh), interpolation=cv2.INTER_AREA)
    cI, cW = pyr[-1]
    cur = cI / np.maximum(cW, 1e-6)[..., None]
    if cW.max() <= 0:
        cur[:] = (img * known[..., None]).sum((0, 1)) / max(known.sum(), 1)
    for cI, cW in reversed(pyr[:-1]):
        h, w = cW.shape
        up = cv2.resize(cur, (w, h), interpolation=cv2.INTER_LINEAR)
        est = cI / np.maximum(cW, 1e-6)[..., None]
        a = np.clip(cW, 0, 1)[..., None]
        cur = est * a + up * (1 - a)
    return img * known[..., None] + cur * (1 - known[..., None])


YY, XX = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5


def rrect_alpha(x0, y0, x1, y1, r):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2 - r, (y1 - y0) / 2 - r
    qx = np.abs(XX - cx) - hx; qy = np.abs(YY - cy) - hy
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - r
    return np.clip(0.5 - d, 0, 1)


def circle_alpha(cx, cy, r):
    return np.clip(0.5 - (np.hypot(XX - cx, YY - cy) - r), 0, 1)


def rect_mask(x0, y0, x1, y1, m=0):
    M = np.zeros((H, W), bool)
    M[max(0, y0 - m):min(H, y1 + m), max(0, x0 - m):min(W, x1 + m)] = True
    return M


def dilate(mask, r):
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    return cv2.dilate(mask.astype(np.uint8), k) > 0


def save_rgba(name, rgb, alpha, box=None, pad=2):
    """Crop to the alpha bbox (inside optional box) and save. Returns placement."""
    a = alpha.copy()
    if box is not None:
        m = rect_mask(*box)
        a = a * m
    ys, xs = np.where(a > 0.004)
    if len(xs) == 0:
        return None
    x0, x1 = max(0, xs.min() - pad), min(W, xs.max() + 1 + pad)
    y0, y1 = max(0, ys.min() - pad), min(H, ys.max() + 1 + pad)
    rgba = np.dstack([np.clip(rgb[y0:y1, x0:x1], 0, 255), np.clip(a[y0:y1, x0:x1] * 255, 0, 255)]).astype(np.uint8)
    Image.fromarray(rgba, 'RGBA').save(f'{OUT}/{name}.png', optimize=True)
    return {'src': f'{name}.png', 'x': int(x0), 'y': int(y0), 'w': int(x1 - x0), 'h': int(y1 - y0)}


def add_layer(lid, rgb, alpha, box=None, **extra):
    p = save_rgba(lid, rgb, alpha, box)
    p.update(extra)
    manifest['layers'][lid] = p
    return p


def text_core(box, dark=False, k=17, thr=34):
    x0, y0, x1, y1 = box
    g = np.ascontiguousarray(G[y0:y1, x0:x1]).astype(np.uint8)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    th = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT if dark else cv2.MORPH_TOPHAT, ker)
    core = np.zeros((H, W), bool)
    core[y0:y1, x0:x1] = th > thr
    # drop specks
    n, lab, st, _ = cv2.connectedComponentsWithStats(core.astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 3:
            core[lab == i] = False
    return core


def unmix(base, core, region, floor=6):
    """alpha + un-premultiplied colour of text over `base`."""
    d = np.linalg.norm(I - base, axis=2)
    d = cv2.GaussianBlur(d, (0, 0), 0.6)
    dmax = cv2.dilate(d * core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    a = np.clip((d - floor) / np.maximum(dmax * 0.8, 40), 0, 1) * region
    a[a < 0.04] = 0
    rgb = base + (I - base) / np.maximum(a, 0.05)[..., None]
    rgb = np.where(a[..., None] > 0.05, rgb, I)
    return a, np.clip(rgb, 0, 255)


def find_bands(strong_prof):
    bands, s0 = [], None
    for i, v in enumerate(list(strong_prof) + [False]):
        if v and s0 is None: s0 = i
        if not v and s0 is not None: bands.append([s0, i]); s0 = None
    # accents: short band right above a taller one -> merge
    out = []
    i = 0
    while i < len(bands):
        b = bands[i]
        if i + 1 < len(bands) and (b[1] - b[0]) <= 5 and bands[i + 1][0] - b[1] <= 4 and (bands[i + 1][1] - bands[i + 1][0]) > 5:
            out.append([b[0], bands[i + 1][1]]); i += 2; continue
        if out and (b[1] - b[0]) <= 2 and b[0] - out[-1][1] <= 1:
            out[-1][1] = b[1]; i += 1; continue
        out.append(b); i += 1
    return out


def split_glyphs(tid, a, rgb, box, style, order='x', splits=None):
    """Glyph pieces: lines -> connected components -> column cuts between touching letters."""
    x0, y0, x1, y1 = box
    sub = a[y0:y1, x0:x1]
    strong = sub > 0.78
    if not strong.any():
        return
    hh, ww = sub.shape
    vertical = order != 'x'
    if splits is not None:
        edges = [0] + [s - y0 for s in splits] + [hh]
        bands = [[edges[i], edges[i + 1]] for i in range(len(edges) - 1)]
    else:
        bands = find_bands(strong.sum(0 if vertical else 1) > 0)
    n, lab, st, cen = cv2.connectedComponentsWithStats(strong.astype(np.uint8), connectivity=8)
    P = np.zeros((hh, ww), np.int32)
    pieces_meta = []
    for c in range(1, n):
        cx, cy = cen[c]
        key = cx if vertical else cy
        li = min(range(len(bands)), key=lambda b: 0 if bands[b][0] <= key < bands[b][1]
                 else min(abs(key - bands[b][0]), abs(key - bands[b][1])))
        lineH = max(6, bands[li][1] - bands[li][0])
        cm = lab == c
        bx0, by0, bw, bh = st[c, 0], st[c, 1], st[c, 2], st[c, 3]
        segs = []
        if not vertical and bw > 0.6 * lineH:
            col = cm[:, bx0:bx0 + bw].sum(0)
            thr = max(1.5, 0.12 * lineH)
            minw = max(3, 0.22 * lineH)
            cuts, last = [], 0
            j = 1
            while j < bw - 1:
                if col[j] <= thr:
                    k = j
                    while k < bw - 1 and col[k] <= thr:
                        k += 1
                    cpos = j + int(np.argmin(col[j:k]))
                    if cpos - last >= minw and bw - cpos >= minw:
                        cuts.append(cpos); last = cpos
                    j = k
                j += 1
            bounds = [0] + cuts + [bw]
            segs = [(bx0 + bounds[i], bx0 + bounds[i + 1]) for i in range(len(bounds) - 1)]
        else:
            segs = [(bx0, bx0 + bw)]
        for sx0, sx1 in segs:
            pid = len(pieces_meta) + 1
            m = cm.copy(); m[:, :sx0] = False; m[:, sx1:] = False
            if not m.any():
                continue
            P[m] = pid
            ys, xs = np.where(m)
            pieces_meta.append((li, xs.mean(), ys.mean(), pid, lineH))
    # every alpha pixel -> nearest piece
    inv = (P == 0).astype(np.uint8)
    _, lbl = cv2.distanceTransformWithLabels(inv, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL)
    zy, zx = np.where(inv == 0)
    idx = np.zeros(lbl.max() + 1, np.int32); idx[lbl[zy, zx]] = P[zy, zx]
    assign = idx[lbl]
    if vertical:
        pieces_meta.sort(key=lambda t: (t[0], -t[2]))
    else:
        pieces_meta.sort(key=lambda t: (t[0], t[1]))
    pieces = []
    full_a = np.zeros((H, W), np.float32)
    for k, (li, mx, my, pid, lineH) in enumerate(pieces_meta):
        full_a[:] = 0
        full_a[y0:y1, x0:x1] = sub * (assign == pid)
        p = save_rgba(f'{tid}_{k:03d}', rgb, full_a, pad=1)
        if p is None:
            continue
        p['line'] = int(li); p['lineH'] = int(lineH)
        pieces.append(p)
    manifest['texts'][tid] = {'style': style, 'order': order, 'pieces': pieces, 'box': [int(v) for v in box]}


def add_wipe_text(tid, a, rgb, box, style='wipe'):
    p = save_rgba(tid, rgb, a, box, pad=1)
    if p is None:
        return
    manifest['texts'][tid] = {'style': style, 'pieces': [dict(p, line=0, lineH=p['h'])], 'box': list(box)}


def split_lines_tiny(tid, a, rgb, box, big_style, tiny_h=8):
    """Big lines -> glyphs (stamp); tiny lines (roles) -> one wipe piece."""
    x0, y0, x1, y1 = box
    strong = a[y0:y1, x0:x1] > 0.5
    bands = find_bands(strong.sum(1) > 0)
    big = [b for b in bands if b[1] - b[0] >= tiny_h]
    tiny = [b for b in bands if b[1] - b[0] < tiny_h and (not big or b[0] >= big[-1][1])]
    out = []
    if big:
        by0 = y0 + max(0, big[0][0] - 2); by1 = y0 + big[-1][1] + 1
        if tiny:
            by1 = min(by1, y0 + tiny[0][0])
        split_glyphs(f'{tid}_n', a, rgb, (x0, by0, x1, by1), big_style)
        out.append(f'{tid}_n')
    if tiny:
        ty0 = y0 + tiny[0][0]; ty1 = y1
        if not big:
            ty0 = y0
        add_wipe_text(f'{tid}_r', a, rgb, (x0, ty0, x1, ty1))
        out.append(f'{tid}_r')
    return out


# ------------------------------------------------------------ organizer
from rembg import new_session, remove
sess = new_session('u2net_human_seg')
OX0 = 470
crop = Image.fromarray(I[:, OX0:].astype(np.uint8))
seg = np.asarray(remove(crop, session=sess, only_mask=True)).astype(np.float32) / 255
SEG = np.zeros((H, W), np.float32); SEG[:, OX0:] = seg

# arc that clips the boubou: white above, purple below
pts = []
cols = list(range(539, 552)) + list(range(687, 700)) + list(range(836, 874)) + list(range(944, 1054))
for x in cols:
    col = G[480:1150, x]
    for yy in range(4, len(col) - 12):
        if col[yy] < 70 <= col[yy - 1] and col[yy - 4:yy - 1].min() > 95 and col[yy + 3:yy + 12].max() < 40:
            # sub-pixel crossing of the 70 level
            f = (col[yy - 1] - 70) / max(col[yy - 1] - col[yy], 1e-3)
            pts.append((x + 0.5, 480 + yy - 1 + f + 0.5))
            break
pts = np.array(pts)
def fit_circle(pts):
    A = np.c_[2 * pts[:, 0], 2 * pts[:, 1], np.ones(len(pts))]
    cx, cy, c = np.linalg.lstsq(A, (pts ** 2).sum(1), rcond=None)[0]
    return cx, cy, np.sqrt(c + cx ** 2 + cy ** 2)
for it in range(6):
    cx, cy, R = fit_circle(pts)
    res = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - R)
    pts = pts[res < max(2.5, 2.5 * np.median(res))]
cx, cy, R = fit_circle(pts)
res = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - R)
print('arc fit', cx, cy, R, 'resid', res.mean(), res.max(), len(pts))
manifest['arc'] = [float(cx), float(cy), float(R)]
inside_arc = np.clip(0.5 + (R - np.hypot(XX - cx, YY - cy)), 0, 1)
# organizer is OUTSIDE the circle? decide by which side the white is on
# the white boubou at (1000,500) must be visible
above = (1 - inside_arc) if inside_arc[500, 1000] < 0.5 else inside_arc

covered = np.zeros((H, W), bool)
covered |= rect_mask(CARDS[2][1], CARDS[2][2], CARDS[4][3], CARDS[4][4], 5)  # whole card row incl. gaps
covered |= rect_mask(BADGE_PILL[0], COIN[1] - COIN[2], BADGE_PILL[2], BADGE_PILL[3], 5)
# shoulder edge measured on the flyer: (760,428) -> (545,540), continues under card 3
y_line = 540 + (545 - XX) * 0.52
body = np.clip(0.5 + (YY - y_line), 0, 1)
# solid silhouette: soft seg on the contour, opaque inside
sh = np.clip((SEG - 0.12) / 0.45, 0, 1)
binm = ((sh > 0.5) | (covered & (body > 0))).astype(np.uint8)
ff = binm.copy(); fmask = np.zeros((H + 2, W + 2), np.uint8)
cv2.floodFill(ff, fmask, (5, 5), 2)
solid = (ff != 2)
solid = cv2.erode(solid.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
org_a = np.maximum(sh, solid.astype(np.float32))
# colour matte for the left shoulder (light boubou over purple), seg is weak there
shoulder = rect_mask(536, 425, 762, 616) & ~covered
a_col = np.clip((G - 70) / 80, 0, 1) * (YY > y_line - 6)
org_a = np.where(shoulder, a_col, org_a)
org_a = np.where(covered, body, org_a) * above
org_a[:30] *= np.clip(SEG[:30] * 1.0, 0, 1)
org_a[org_a < 0.02] = 0
known = (org_a > 0.9) & ~dilate(covered, 2) & (G > 120)
org_rgb = pushpull(I, known.astype(np.float32))
org_rgb = np.where(covered[..., None], org_rgb, I)
add_layer('organizer', org_rgb, org_a)

# ------------------------------------------------------------ text cores
TB = {}  # tid -> (box, dark, container)
TB['logo_txt'] = ((218, 121, 480, 220), False, 'bg')
TB['orat_sub'] = ((134, 456, 558, 528), False, 'bg')
mids = [95] + [(CARDS[i][3] + CARDS[i + 1][1]) // 2 for i in range(4)] + [852]
for i, (cid, *_r) in enumerate(CARDS):
    TB[f'cap_{cid}'] = ((mids[i], 779, mids[i + 1], 828), False, 'bg')
bx = [c for _, c in BOTTOM]
bmids = [98] + [(bx[i] + bx[i + 1]) // 2 for i in range(6)] + [846]
for i, (pid, _c) in enumerate(BOTTOM):
    TB[f'cap_{pid}'] = ((bmids[i], 1045, bmids[i + 1], 1096), False, 'bg')

cores = {t: text_core(b, d) for t, (b, d, c) in TB.items()}

# logo icon: everything non-purple inside its box
lx0, ly0, lx1, ly1 = LOGO_ICON

# ------------------------------------------------------------ bg plate
hole = np.zeros((H, W), bool)
for t, (b, d, c) in TB.items():
    hole |= dilate(cores[t], 5)
    if t.startswith('cap_'):
        hole |= rect_mask(*b)          # captions sit on flat purple: clear the whole box
hole |= rect_mask(CARDS[0][1], CARDS[0][2], CARDS[4][3], CARDS[4][4], 5)   # card row incl. gaps
hole |= rect_mask(*LOGO_ICON, 2)
hole |= rect_mask(*THEME_BOX, 4) | rect_mask(*THEME_PILL, 3)
hole |= rect_mask(*ORAT_PILL, 4) | rect_mask(*CREAM_BAR, 4)
for cid, *b in CARDS:
    hole |= rect_mask(*b, 4)
hole |= rect_mask(*PANEL, 4)
hole |= rect_mask(BADGE_PILL[0], COIN[1] - COIN[2], BADGE_PILL[2], BADGE_PILL[3], 4)
hole |= rect_mask(*DATEBAR, 4)
hole |= dilate(org_a > 0.02, 4)
BG = pushpull(I, (~hole).astype(np.float32))
# a touch of grain so filled areas don't look plastic
rng = np.random.default_rng(3)
grain = cv2.GaussianBlur(rng.normal(0, 2.2, (H, W)).astype(np.float32), (0, 0), 0.7)
BG = np.where(hole[..., None], BG + grain[..., None], BG)
Image.fromarray(np.clip(BG, 0, 255).astype(np.uint8)).save(f'{OUT}/bg.jpg', quality=95)
manifest['layers']['bg'] = {'src': 'bg.jpg', 'x': 0, 'y': 0, 'w': W, 'h': H}

# logo icon
d = np.linalg.norm(I - BG, axis=2)
ia = np.clip((d - 10) / 70, 0, 1) * rect_mask(*LOGO_ICON)
irgb = np.clip(BG + (I - BG) / np.maximum(ia, 0.05)[..., None], 0, 255)
irgb = np.where(ia[..., None] > 0.05, irgb, I)
add_layer('logo_icon', irgb, ia)

# bg-level texts
for t, (b, dk, c) in TB.items():
    a, rgb = unmix(BG, cores[t], dilate(cores[t], 5).astype(np.float32))
    if t == 'logo_txt':
        split_glyphs('logo_t1', a, rgb, (218, 121, 362, 153), 'stamp')
        split_glyphs('logo_t2', a, rgb, (218, 153, 470, 181), 'stamp')
        split_glyphs('logo_t3', a, rgb, (219, 182, 236, 218), 'stamp', order='y')
        split_glyphs('logo_t4', a, rgb, (236, 181, 480, 220), 'stamp')
    elif t == 'orat_sub':
        split_glyphs(t, a, rgb, b, 'type', splits=[492])
    elif t.startswith('cap_'):
        top = b[1] < 900
        split_glyphs(t, a, rgb, b, 'type', splits=[803] if top else [1071])


# ------------------------------------------------------------ containers
def container(cid, shape_alpha, texts, extra_holes=None, region_box=None):
    """texts: list of (tid, box, dark, mode)  mode: stamp|type|wipe|lines"""
    hole = np.zeros((H, W), bool)
    tc = {}
    for tid, box, dark, mode in texts:
        tc[tid] = text_core(box, dark)
        hole |= dilate(tc[tid], 3)
    if extra_holes is not None:
        hole |= extra_holes
    inside = shape_alpha > 0.99
    known = inside & ~hole
    base = pushpull(I * inside[..., None], known.astype(np.float32))
    base = np.where(hole[..., None] & inside[..., None], base, I)
    add_layer(cid, base, shape_alpha)
    for tid, box, dark, mode in texts:
        a, rgb = unmix(base, tc[tid], dilate(tc[tid], 3).astype(np.float32) * (shape_alpha > 0.5), floor=22 if dark else 6)
        if mode == 'lines':
            split_lines_tiny(tid, a, rgb, box, 'stamp')
        elif mode == 'wipe':
            add_wipe_text(tid, a, rgb, box)
        elif mode == 'vstamp':
            split_glyphs(tid, a, rgb, box, 'stamp', order='y')
        else:
            split_glyphs(tid, a, rgb, box, mode)
    return base


# theme box (pill sits on its border -> hole)
pill_a = rrect_alpha(*THEME_PILL, 11)
container('theme_box', rrect_alpha(*THEME_BOX, THEME_R),
          [('theme_t1', (132, 289, 562, 333), False, 'stamp'),
           ('theme_t2', (132, 334, 588, 362), False, 'stamp'),
           ('theme_sub', (134, 362, 566, 388), False, 'type')],
          extra_holes=dilate(pill_a > 0.01, 2))
container('theme_pill', pill_a, [('theme_pill_t', (146, 268, 279, 287), True, 'stamp')])
container('orat_pill', rrect_alpha(*ORAT_PILL, ORAT_R), [('orat_t', (150, 421, 442, 449), False, 'stamp')])
container('cream_bar', rrect_alpha(*CREAM_BAR, 2), [])

for cid, x0, y0, x1, y1 in CARDS:
    container(f'card_{cid}', rrect_alpha(x0, y0, x1, y1, CARD_R),
              [(f'name_{cid}', NAME_BOX[cid], False, 'lines')])

# panel: full panel (people) with names removed, then strips + empty base
pa = rrect_alpha(*PANEL, PANEL_R)
ntexts = [(f'name_{pid}', NAME_BOX[pid], False, 'lines')
          for i, (pid, _c) in enumerate(BOTTOM)]
hole = np.zeros((H, W), bool); tc = {}
for tid, box, dark, mode in ntexts:
    tc[tid] = text_core(box, dark); hole |= dilate(tc[tid], 3)
inside = pa > 0.99
P1 = pushpull(I * inside[..., None], (inside & ~hole).astype(np.float32))
P1 = np.where(hole[..., None] & inside[..., None], P1, I)
for tid, box, dark, mode in ntexts:
    a, rgb = unmix(P1, tc[tid], dilate(tc[tid], 3).astype(np.float32) * (pa > 0.5))
    split_lines_tiny(tid, a, rgb, box, 'stamp')
# people mask on panel
px0, py0, px1, py1 = PANEL
pcrop = Image.fromarray(np.clip(P1[py0:py1, px0:px1], 0, 255).astype(np.uint8))
pm = np.asarray(remove(pcrop, session=sess, only_mask=True)).astype(np.float32) / 255
PM = np.zeros((H, W), np.float32); PM[py0:py1, px0:px1] = pm
# cut positions: column of least person-ness near each midpoint
cuts = [px0]
for i in range(6):
    m = (bx[i] + bx[i + 1]) // 2
    best = min(range(m - 18, m + 19), key=lambda x: PM[855:1000, x].sum())
    cuts.append(best)
cuts.append(px1)
print('panel cuts', cuts)
manifest['panel_cuts'] = cuts
# empty glass panel: interpolate from the panel borders only (no people there)
edge = np.zeros((H, W), bool)
edge[py0 + 2:py0 + 13, px0:px1] = True          # top margin above the heads
edge[py1 - 6:py1 - 1, px0:px1] = True           # bottom rim
edge[py0:py0 + 95, px0 + 1:px0 + 6] = True      # left / right rims, above the shoulders
edge[py0:py0 + 95, px1 - 6:px1 - 1] = True
empty_known = inside & edge
EMPTY = pushpull(I * inside[..., None], empty_known.astype(np.float32))
EMPTY = cv2.GaussianBlur(EMPTY, (0, 0), 2.0)
EMPTY = np.where(empty_known[..., None], I, EMPTY)
add_layer('panel_base', EMPTY, pa)
for i, (pid, _c) in enumerate(BOTTOM):
    sm = np.zeros((H, W), np.float32)
    sm[:, cuts[i]:cuts[i + 1]] = 1
    add_layer(f'strip_{pid}', P1, pa * sm, cut=[cuts[i], cuts[i + 1]])

# badge
cx_, cy_, r_ = COIN
container('badge_pill', rrect_alpha(*BADGE_PILL, 33), [('badge_t', (884, 678, 936, 993), True, 'vstamp')])
add_layer('badge_coin', I, circle_alpha(cx_, cy_, r_ + 0.5))

# date bar
seps = np.zeros((H, W), bool)
for s in SEPS:
    seps |= rect_mask(*s, 2)
container('datebar', rrect_alpha(*DATEBAR, DATE_R),
          [('d_day', (188, 1127, 334, 1153), False, 'type'),
           ('d_date', (158, 1153, 360, 1191), False, 'stamp'),
           ('d_place', (436, 1124, 616, 1153), False, 'type'),
           ('d_room', (400, 1153, 652, 1191), False, 'stamp'),
           ('d_reg', (704, 1127, 882, 1153), False, 'type'),
           ('d_phone', (686, 1153, 900, 1191), False, 'stamp')],
          extra_holes=seps)
for k, s in enumerate(SEPS):
    add_layer(f'sep{k}', I, rrect_alpha(*s, 3))

Image.fromarray(I.astype(np.uint8)).save(f'{OUT}/original.jpg', quality=96)
manifest['layers']['original'] = {'src': 'original.jpg', 'x': 0, 'y': 0, 'w': W, 'h': H}
json.dump(manifest, open(f'{OUT}/manifest.json', 'w'), indent=1)
print('layers', len(manifest['layers']), 'texts', len(manifest['texts']),
      'glyphs', sum(len(t['pieces']) for t in manifest['texts'].values()))
