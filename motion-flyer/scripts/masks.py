"""Group masks for light sweeps + extended background for camera overscan."""
import json, sys, numpy as np, cv2
from PIL import Image
A = sys.argv[1]
m = json.load(open(f'{A}/manifest.json'))
W, H = m['w'], m['h']
def alpha_of(p):
    im = np.asarray(Image.open(f"{A}/{p['src']}").convert('RGBA')).astype(np.float32)[..., 3] / 255
    full = np.zeros((H, W), np.float32)
    full[p['y']:p['y'] + p['h'], p['x']:p['x'] + p['w']] = im
    return full
def group(layers=(), texts=()):
    a = np.zeros((H, W), np.float32)
    for l in layers: a = np.maximum(a, alpha_of(m['layers'][l]))
    for t in texts:
        for p in m['texts'][t]['pieces']: a = np.maximum(a, alpha_of(p))
    return a
T = m['texts'].keys()
groups = {
    'logo': group(['logo_icon'], [t for t in T if t.startswith('logo_')]),
    'theme': group([], ['theme_t1', 'theme_t2']),
    'org': group(['organizer']),
    'badge': group(['badge_coin', 'badge_pill']),
    'date': group([], [t for t in T if t.startswith('d_')]),
    'orat': group(['orat_pill'], ['orat_sub']),
    'all': group(['logo_icon', 'badge_coin', 'badge_pill', 'theme_pill'], list(T)),
}
m['masks'] = {}
for k, a in groups.items():
    ys, xs = np.where(a > 0.01)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgba = np.zeros((y1 - y0, x1 - x0, 4), np.uint8); rgba[..., :3] = 255
    rgba[..., 3] = (a[y0:y1, x0:x1] * 255).astype(np.uint8)
    Image.fromarray(rgba, 'RGBA').save(f'{A}/mask_{k}.png', optimize=True)
    m['masks'][k] = {'src': f'mask_{k}.png', 'x': int(x0), 'y': int(y0), 'w': int(x1 - x0), 'h': int(y1 - y0)}
# extended background (overscan for camera moves / parallax)
P = 160
bg = cv2.imread(f'{A}/bg.jpg')
ext = cv2.copyMakeBorder(bg, P, P, P, P, cv2.BORDER_REFLECT)
blur = cv2.GaussianBlur(ext, (0, 0), 18)
mask = np.zeros(ext.shape[:2], np.float32); mask[P:-P, P:-P] = 1
mask = cv2.GaussianBlur(mask, (0, 0), 6)[..., None]
mask[P:-P, P:-P] = 1
ext = (ext * mask + blur * (1 - mask)).astype(np.uint8)
cv2.imwrite(f'{A}/bg_ext.jpg', ext, [cv2.IMWRITE_JPEG_QUALITY, 94])
m['layers']['bg_ext'] = {'src': 'bg_ext.jpg', 'x': -P, 'y': -P, 'w': W + 2 * P, 'h': H + 2 * P}
json.dump(m, open(f'{A}/manifest.json', 'w'), indent=1)
print('masks', list(m['masks']))
