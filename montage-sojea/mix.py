"""Mux the rendered video with the A-roll voice (offset by the intro) and the sound-effect cues."""
import json, subprocess, sys
video, out = sys.argv[1], sys.argv[2]
d = json.load(open('build/sfx.json'))
ev = d['sfx'] + [{'name': 'impact', 't': 0.5, 'gain': 0.16}, {'name': 'impact', 't': d['dur'] - 3.0 + 0.35, 'gain': 0.2}]
inputs = ['-i', video, '-i', 'build/aroll.mp4']
off = int(d['intro'] * 1000)
fc = [f'[1:a]adelay={off}|{off}[voice]']
for i, e in enumerate(ev):
    inputs += ['-i', f"assets/sfx/{e['name']}.wav"]; ms = max(0, int(e['t'] * 1000))
    fc.append(f"[{i + 2}:a]volume={e['gain']},adelay={ms}|{ms}[s{i}]")
fc.append('[voice]' + ''.join(f'[s{i}]' for i in range(len(ev))) +
          f"amix=inputs={len(ev) + 1}:normalize=0:duration=longest,apad,atrim=0:{d['dur']:.3f},afade=t=out:st={d['dur'] - 0.6:.3f}:d=0.6,alimiter=limit=0.95[a]")
subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(fc), '-map', '0:v', '-map', '[a]',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out], check=True)
print('ok', out)
