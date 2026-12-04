"""Hero assets for each speaker, taken from the speakers-list flyer (higher resolution):
  <id>_bg.jpg      card background (cream -> gold gradient) with the person removed
  <id>_person.png  the person cut out (RGBA)
Both are 2x upscaled crops of the photo area of the card, ready for a 2.5D parallax."""
import json, os, sys
import cv2
import numpy as np
from rembg import new_session, remove
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'sources', 'flyer_orateurs.jpg')
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'projet', 'assets', 'hero')
os.makedirs(OUT, exist_ok=True)

XS = [54, 319, 585, 850]
YS = [641, 1003, 1366]
GRID = {  # speakers-list flyer layout (col, row)
    'alabibou': (0, 0), 'tapsoba': (1, 0), 'jonas': (2, 0), 'sylvie': (3, 0),
    'sylvain': (0, 1), 'ousseni': (1, 1), 'roger': (2, 1), 'soulama': (3, 1),
    'tiraogo': (0, 2), 'bagayan': (1, 2), 'neya': (2, 2), 'omar': (3, 2),
}
PX0, PY0, PW, PH = 5, 5, 238, 206      # photo area inside a card (above the name)
UP = 2

img = cv2.imread(SRC)
sess = new_session('u2net_human_seg')
meta = {}
for sid, (c, r) in GRID.items():
    x0, y0 = XS[c] + PX0, YS[r] + PY0
    crop = img[y0:y0 + PH, x0:x0 + PW]
    big = cv2.resize(crop, (PW * UP, PH * UP), interpolation=cv2.INTER_LANCZOS4)
    # gentle unsharp mask to compensate the upscale
    blur = cv2.GaussianBlur(big, (0, 0), 1.6)
    big = cv2.addWeighted(big, 1.45, blur, -0.45, 0)
    rgb = cv2.cvtColor(big, cv2.COLOR_BGR2RGB)
    m = np.array(remove(Image.fromarray(rgb), session=sess, only_mask=True, post_process_mask=True)).astype(np.float32) / 255
    # solid core, soft 1.5 px edge
    core = (m > 0.5).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(core)
    if n > 1:
        keep = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
        core = (lab == keep).astype(np.uint8)
    # fill holes
    ff = core.copy(); h, w = ff.shape
    pad = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(ff, pad, (0, 0), 1)
    holes = (ff == 0)
    core[holes] = 1
    a = cv2.GaussianBlur(core.astype(np.float32), (0, 0), 1.1)
    a = np.clip((a - 0.5) * 1.6 + 0.5, 0, 1)
    # the person touches the bottom edge: keep it solid there
    # background: per-row robust colour of the non-person pixels, smoothed
    bgm = (cv2.dilate(core, np.ones((25, 25), np.uint8)) == 0)
    rows = np.zeros((h, 3), np.float32); valid = np.zeros(h, bool)
    for y in range(h):
        sel = rgb[y][bgm[y]]
        if len(sel) > 12:
            rows[y] = np.median(sel, 0); valid[y] = True
    yy = np.arange(h)
    for k in range(3):
        if valid.sum() > 4:
            # fit a smooth curve (quadratic) on valid rows, so rows hidden by the person are extrapolated
            p = np.polyfit(yy[valid], rows[valid, k], 2)
            fit = np.polyval(p, yy)
            rows[:, k] = np.where(valid, rows[:, k], fit)
    rows = cv2.GaussianBlur(rows[:, None, :], (1, 0), sigmaX=0.1, sigmaY=6)[:, 0, :]
    bg = np.repeat(rows[:, None, :], w, 1)
    # keep the real background where visible (light rays etc.), blend to the gradient near the person
    vis = cv2.GaussianBlur(cv2.erode(bgm.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 4)
    grad = bg.copy()
    bg = rgb.astype(np.float32) * vis[..., None] + bg * (1 - vis[..., None])
    # the list card's rounded corners (dark purple) -> gradient
    edge = np.zeros((h, w), bool); edge[:40, :] = True; edge[:, :40] = True; edge[:, -40:] = True
    dark = edge & (rgb.mean(-1) < 175)
    dark = cv2.dilate(dark.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    bg[dark] = grad[dark]
    cv2.imwrite(os.path.join(OUT, f'{sid}_bg.jpg'), cv2.cvtColor(np.clip(bg, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 93])
    rgba = np.dstack([rgb, (a * 255).astype(np.uint8)])
    Image.fromarray(rgba).save(os.path.join(OUT, f'{sid}_person.png'), optimize=True)
    ys, xs = np.where(core > 0)
    meta[sid] = {'w': w, 'h': h, 'top': int(ys.min()), 'cx': float(xs.mean())}
    print(sid, meta[sid])
json.dump(meta, open(os.path.join(OUT, 'hero.json'), 'w'), indent=1)
