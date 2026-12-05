"""Word timings from syllable counts spread over the voiced frames of each segment."""
import json, re, wave, unicodedata, numpy as np, sys
wav, edl_p, out_p = sys.argv[1:4]
w = wave.open(wav); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
hop = 160; n = len(a) // hop
db = 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-9)
db = np.convolve(db, np.ones(3) / 3, mode='same')
FIX = {'sojea': 3, 'sojea.': 3}
def syl(word):
    k = word.lower().strip('.,!?')
    if k in FIX: return FIX[k]
    s = unicodedata.normalize('NFC', k)
    s = re.sub(r"[^a-zàâäéèêëîïôöùûüÿç'-]", '', s)
    parts = re.split(r"[-']", s); tot = 0
    for p in parts:
        if not p: continue
        g = len(re.findall(r'[aeiouyàâäéèêëîïôöùûüÿ]+', p))
        if g > 1 and re.search(r'(e|es)$', p) and not re.search(r'(é|ée|ées)$', p): g -= 1
        tot += max(g, 1) if re.search(r'[aeiouyàâäéèêëîïôöùûüÿ]', p) else 0
    return max(tot, 1)
E = json.load(open(edl_p)); out = []
for si, s in enumerate(E):
    t0, t1 = s['t0'], s['t1']; i0, i1 = int(t0 * 100), int(t1 * 100)
    seg = db[i0:i1]; thr = np.median(seg) - 7
    voiced = (seg > thr).astype(float); voiced[:2] = 0
    first = np.argmax(voiced > 0); last = len(voiced) - np.argmax(voiced[::-1] > 0)
    cum = np.cumsum(voiced); total = cum[-1]
    words = s['text'].split(' '); sy = np.array([syl(x) for x in words]); cs = np.concatenate([[0], np.cumsum(sy)])
    def at(frac):
        idx = np.searchsorted(cum, frac * total); return t0 + min(idx, len(cum) - 1) / 100
    W = []
    for j, wd in enumerate(words):
        st = at(cs[j] / cs[-1]) if j else t0 + first / 100
        en = at(cs[j + 1] / cs[-1]) if j < len(words) - 1 else t0 + last / 100
        W.append({'w': wd, 's': round(st, 3), 'e': round(max(en, st + 0.08), 3)})
    out.append({'seg': si + 1, 't0': t0, 't1': t1, 'words': W})
    print(si + 1, ' '.join(f"{x['w']}@{x['s']:.2f}" for x in W))
json.dump(out, open(out_p, 'w'), ensure_ascii=False, indent=1)
open(out_p.replace('.json', '.js'), 'w').write('window.WORDS = ' + json.dumps(out, ensure_ascii=False) + ';\n')
