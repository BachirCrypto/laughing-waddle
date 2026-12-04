import json, sys, numpy as np
from PIL import Image
A = sys.argv[1]
m = json.load(open(f'{A}/manifest.json'))
W, H = m['w'], m['h']
canvas = np.asarray(Image.open(f"{A}/bg.jpg").convert('RGB')).astype(np.float32)
def over(p):
    global canvas
    im = np.asarray(Image.open(f"{A}/{p['src']}").convert('RGBA')).astype(np.float32)
    x, y = p['x'], p['y']; h, w = im.shape[:2]
    a = im[..., 3:4] / 255
    canvas[y:y+h, x:x+w] = im[..., :3] * a + canvas[y:y+h, x:x+w] * (1 - a)
for k, p in m['layers'].items():
    if k in ('bg', 'original', 'bg_ext'): continue
    over(p)
for t, d in m['texts'].items():
    for p in d['pieces']: over(p)
orig = np.asarray(Image.open(f"{A}/original.jpg").convert('RGB')).astype(np.float32)
err = np.abs(canvas - orig).mean(2)
mse = ((canvas - orig) ** 2).mean()
print('PSNR', 10 * np.log10(255 ** 2 / mse), 'mean abs', err.mean(), 'p99', np.percentile(err, 99), 'max', err.max())
Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8)).save(sys.argv[2])
Image.fromarray(np.clip(err * 4, 0, 255).astype(np.uint8)).save(sys.argv[3])
