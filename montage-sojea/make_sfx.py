"""Synthesize simple transition sound effects (whoosh, impact, pop) as 48 kHz stereo WAV."""
import numpy as np, wave
SR = 48000
rng = np.random.default_rng(7)
def save(name, x):
    x = x / (np.abs(x).max() + 1e-9) * 0.9
    st = np.stack([x, x], -1) if x.ndim == 1 else x
    with wave.open(f'assets/sfx/{name}.wav', 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
def onepole(x, a):  # time-varying low-pass, a in (0,1)
    y = np.zeros_like(x); s = 0.0
    for i in range(len(x)): s += a[i] * (x[i] - s); y[i] = s
    return y
# whoosh: noise through a sweeping low-pass, bell envelope, slight stereo pan sweep
d = 0.55; n = int(SR * d); t = np.linspace(0, 1, n)
noise = rng.standard_normal(n)
cut = 0.02 + 0.35 * np.sin(np.pi * t) ** 2
w = onepole(noise, cut) - 0.5 * onepole(noise, cut * 0.15)
env = np.sin(np.pi * t ** 0.8) ** 2
w = w * env
pan = np.clip(t, 0, 1)
save('whoosh', np.stack([w * (1.1 - pan), w * (0.1 + pan)], -1))
# impact: low sine drop + short noise click
d = 0.9; n = int(SR * d); tt = np.arange(n) / SR
f = 55 + 90 * np.exp(-tt * 18)
boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 4.5)
click = onepole(rng.standard_normal(n), np.full(n, 0.25)) * np.exp(-tt * 60) * 0.6
save('impact', boom + click)
# pop: quick pitched blip
d = 0.12; n = int(SR * d); tt = np.arange(n) / SR
pop = np.sin(2 * np.pi * (900 - 2500 * tt) * tt) * np.exp(-tt * 40)
save('pop', pop)
print('ok')
