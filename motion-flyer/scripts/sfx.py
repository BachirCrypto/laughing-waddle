"""Synthesised sound design, timed on the cues exported by the animation (sfx.json)."""
import json, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
cues = json.load(open(sys.argv[1]))
DUR = cues['duration'] + 0.6
N = int(DUR * SR)
mix = np.zeros((N, 2), np.float32)
rng = np.random.default_rng(11)


def add(t, mono, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= N:
        return
    m = mono[:N - i] * gain
    l = np.cos((pan + 1) * np.pi / 4); r = np.sin((pan + 1) * np.pi / 4)
    mix[i:i + len(m), 0] += m * l * 1.414
    mix[i:i + len(m), 1] += m * r * 1.414


def env_ar(n, a, total):
    e = np.ones(n, np.float32)
    na = max(1, int(a * SR))
    e[:na] = np.linspace(0, 1, na) ** 2
    rest = n - na
    e[na:] = np.exp(-np.linspace(0, 6, rest)) if rest > 0 else 1
    return e


def bandsweep(dur, f0, f1, f2, q=1.2, shape=None):
    """noise through a band-pass whose centre goes f0 -> f1 -> f2 (block-wise)."""
    n = int(dur * SR); x = rng.standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32); B = 256
    zi = None
    for k in range(0, n, B):
        u = k / n
        f = f0 * (f1 / f0) ** (u / 0.5) if u < 0.5 else f1 * (f2 / f1) ** ((u - 0.5) / 0.5)
        f = min(f, SR * 0.45)
        b, a = signal.iirpeak(f, q, fs=SR)
        if zi is None:
            zi = signal.lfilter_zi(b, a) * 0
        out[k:k + B], zi = signal.lfilter(b, a, x[k:k + B], zi=zi)
    if shape is None:
        t = np.linspace(0, 1, n)
        shape = np.sin(np.pi * np.clip(t, 0, 1)) ** 1.6
    return out * shape


def whoosh(soft=False, low=False):
    d = 0.55 if not soft else 0.45
    t = np.linspace(0, 1, int(d * SR))
    shape = (t / 0.62) ** 2 * (t < 0.62) + np.exp(-(t - 0.62) * 9) * (t >= 0.62)
    w = bandsweep(d, 350 if low else 500, 2200 if not soft else 1600, 700 if low else 900, q=0.9, shape=shape)
    return w / (np.abs(w).max() + 1e-6) * (0.55 if soft else 0.8)


def impact(soft=False):
    d = 0.7; n = int(d * SR); t = np.arange(n) / SR
    f = 95 * np.exp(-t * 7) + 42
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * (9 if soft else 6))
    click = rng.standard_normal(n) * np.exp(-t * 180)
    b, a = signal.butter(2, [900, 5000], 'band', fs=SR)
    click = signal.lfilter(b, a, click)
    s = body * 0.9 + click * 0.35
    return s * (0.55 if soft else 0.9)


def boom(big=False):
    d = 2.6 if big else 1.8; n = int(d * SR); t = np.arange(n) / SR
    f = 70 * np.exp(-t * 4) + 32
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    nz = rng.standard_normal(n) * np.exp(-t * 3.5)
    b, a = signal.butter(2, 2500, 'low', fs=SR)
    nz = signal.lfilter(b, a, nz)
    shimmer = sum(np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) for fr in (2093, 2637, 3136, 4186)) * np.exp(-t * 2.5) * 0.06
    s = sub * 1.0 + nz * 0.5 + shimmer
    return s * (1.0 if big else 0.8)


def riser(dur):
    n = int(dur * SR); t = np.linspace(0, 1, n)
    shape = t ** 2.2
    w = bandsweep(dur, 400, 1800, 7000, q=1.5, shape=shape)
    w = w / (np.abs(w).max() + 1e-6)
    tone = np.sin(2 * np.pi * np.cumsum(220 * 2 ** (t * 2)) / SR) * shape * 0.25
    return (w * 0.6 + tone)


def tick(level=1.0, f=3200):
    d = 0.05; n = int(d * SR); t = np.arange(n) / SR
    nz = rng.standard_normal(n) * np.exp(-t * 260)
    b, a = signal.butter(2, [f * 0.6, min(f * 1.6, 20000)], 'band', fs=SR)
    s = signal.lfilter(b, a, nz) + np.sin(2 * np.pi * f * 0.5 * t) * np.exp(-t * 120) * 0.3
    return s * 0.35 * level


def key(level=1.0):
    d = 0.04; n = int(d * SR); t = np.arange(n) / SR
    nz = rng.standard_normal(n) * np.exp(-t * 400)
    f = rng.uniform(3500, 6000)
    b, a = signal.butter(2, [f * 0.7, min(f * 1.4, 20000)], 'band', fs=SR)
    return signal.lfilter(b, a, nz) * 0.22 * level


def sparkle(dur=0.9):
    n = int(dur * SR); out = np.zeros(n, np.float32); t = np.arange(n) / SR
    for k in range(14):
        on = rng.uniform(0, dur * 0.6); i = int(on * SR)
        f = rng.choice([2637, 3136, 3520, 4186, 4699, 5274, 6272])
        tt = t[:n - i]
        out[i:] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * rng.uniform(6, 12)) * rng.uniform(0.3, 1)
    return out * 0.09


def coin():
    d = 1.3; n = int(d * SR); t = np.arange(n) / SR
    parts = [(1318, 1.0, 3.5), (2795, 0.55, 5), (4160, 0.35, 7), (5530, 0.2, 9), (659, 0.3, 4)]
    s = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, a, k in parts)
    return s * 0.18


def pop():
    d = 0.12; n = int(d * SR); t = np.arange(n) / SR
    f = 380 + 700 * (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 30) * 0.3


def sweep(soft=False):
    w = bandsweep(0.6, 1500, 5000, 2500, q=1.0)
    return w / (np.abs(w).max() + 1e-6) * (0.22 if soft else 0.32)


def intro():
    d = 2.4; n = int(d * SR); t = np.arange(n) / SR
    pad = sum(np.sin(2 * np.pi * f * t) for f in (174.6, 261.6, 349.2, 440.0, 523.3)) / 5
    e = np.minimum(1, t / 1.2) * np.exp(-np.maximum(0, t - 1.2) * 2)
    air = bandsweep(d, 800, 3000, 1500, q=0.7) * 0.15
    return (pad * 0.18 + air) * e


for c in cues['cues']:
    t, k = c['t'], c['kind']
    pan = float(c.get('pan', 0))
    if k == 'whoosh':
        add(t - 0.12, whoosh(c.get('soft'), c.get('low')), 0.75, pan)
    elif k == 'impact':
        add(t, impact(c.get('soft')), 0.85, pan * 0.4)
    elif k == 'boom':
        add(t, boom(c.get('big')), 0.9)
    elif k == 'riser':
        add(t, riser(c['dur']), 0.55)
    elif k == 'stamp':
        lv = float(c.get('loud', 1))
        for i in range(c['n']):
            add(t + i * c['stagger'] + 0.03, tick(lv * rng.uniform(0.7, 1.0), rng.uniform(2600, 3800)), 0.8, rng.uniform(-0.3, 0.3))
        add(t, impact(True), 0.25 * lv)
    elif k == 'type':
        for i in range(c['n']):
            add(t + i * c['stagger'], key(rng.uniform(0.6, 1.0)), 0.7, rng.uniform(-0.2, 0.2))
    elif k == 'shine':
        add(t, sparkle(), 0.9, 0.2)
    elif k == 'coin':
        add(t, coin(), 0.9, 0.5)
    elif k == 'pop':
        add(t, pop(), 0.8)
    elif k == 'sweep':
        add(t, sweep(c.get('soft')), 0.8)
    elif k == 'intro':
        add(t, intro(), 0.9)
        add(t + 0.2, sparkle(1.6), 1.2)

# short room reverb for glue
ir_n = int(0.9 * SR); tt = np.arange(ir_n) / SR
ir = rng.standard_normal((ir_n, 2)) * np.exp(-tt * 6)[:, None] * 0.03
wet = np.stack([signal.fftconvolve(mix[:, ch], ir[:, ch])[:N] for ch in range(2)], 1)
out = mix + wet * 0.6
# gentle bus compression + limiter
out = np.tanh(out * 1.4) / np.tanh(1.4)
out = out / (np.abs(out).max() + 1e-6) * 0.89
fade = int(0.4 * SR); out[-fade:] *= np.linspace(1, 0, fade)[:, None]
wavfile.write(sys.argv[2], SR, (out * 32767).astype(np.int16))
print('wrote', sys.argv[2], f'{DUR:.2f}s', len(cues['cues']), 'cues')
