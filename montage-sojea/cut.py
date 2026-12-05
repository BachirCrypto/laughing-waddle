"""Assemble the cleaned A-roll from edl.json: 1920x1080/30fps, plain cuts (zooms are added in the composition)."""
import json, subprocess, sys
edl = json.load(open('edl.json'))
out = sys.argv[1] if len(sys.argv) > 1 else 'build/aroll.mp4'
zooms = [1.00]  # no punch-ins: the two zooms the client wants are animated in the composition
fc = []; cat = []
for i, s in enumerate(edl):
    z = zooms[i % len(zooms)]
    W, H = int(1920 * z), int(1080 * z)
    d = s['out'] - s['in']
    fc.append(f"[0:v]trim={s['in']}:{s['out']},setpts=PTS-STARTPTS,"
              f"scale={W}:-2:flags=lanczos,crop={W}:{H},scale=1920:1080:flags=lanczos,setsar=1[v{i}]"
              if False else
              f"[0:v]trim={s['in']}:{s['out']},setpts=PTS-STARTPTS,"
              f"scale=-2:{H}:flags=lanczos,crop=1920:1080:(iw-1920)/2:(ih-1080)*0.42,setsar=1,fps=30[v{i}]")
    fc.append(f"[0:a]atrim={s['in']}:{s['out']},asetpts=PTS-STARTPTS,"
              f"afade=t=in:d=0.012,afade=t=out:st={d-0.02:.3f}:d=0.02[a{i}]")
    cat.append(f"[v{i}][a{i}]")
fc.append("".join(cat) + f"concat=n={len(edl)}:v=1:a=1[vc][ac]")
fc.append("[vc]unsharp=5:5:0.6:5:5:0,eq=contrast=1.04:saturation=1.08[vout]")
fc.append("[ac]highpass=f=80,afftdn=nf=-30,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-15:TP=-1.5:LRA=9[aout]")
cmd = ['ffmpeg', '-v', 'error', '-y', '-i', 'src/main.mp4', '-filter_complex', ';'.join(fc),
       '-map', '[vout]', '-map', '[aout]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16',
       '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', out]
subprocess.run(cmd, check=True)
t = 0
for s in edl:
    d = s['out'] - s['in']; s['t0'] = round(t, 3); t += d; s['t1'] = round(t, 3)
json.dump(edl, open('build/edl_timeline.json', 'w'), ensure_ascii=False, indent=1)
print('total', round(t, 2))
