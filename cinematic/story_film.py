"""Join a story film: its own words, voice, music and shop card. python story_film.py plan.json frames_dir out.mp4"""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageFilter

from assemble import END, FPS, H, SR, W, check, ease, layer, logo, put
from tunes import Band

HERE = Path(__file__).parent


def script(name):
    """The words and the tune of a story, read without loading Blender."""
    source = (HERE / 'stories' / f'{name}.py').read_text()
    tree = ast.parse(source)
    keep = [n for n in tree.body if isinstance(n, (ast.Assign, ast.FunctionDef))]
    import math
    clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
    scope = {'np': np, 'math': math, 'clamp': clamp}
    exec(compile(ast.Module(keep, []), name, 'exec'), scope)
    return scope


def voice(lines, total, name='bf_emma'):
    out = np.zeros(int(total * SR))
    if not lines:
        return out
    root = Path.home() / '.cache/cwuc-voice-assets'
    from kokoro_onnx import Kokoro
    k = Kokoro(str(root / 'kokoro-v1.0.onnx'), str(root / 'voices-v1.0.bin'))
    for n, (start, line) in enumerate(lines):
        room = (lines[n + 1][0] if n + 1 < len(lines) else total) - start - .1
        for speed in (1.0, 1.08, 1.16, 1.25):
            a, sr = k.create(line, voice=name, lang='en-gb', speed=speed)
            loud = np.where(np.abs(a) > .012)[0]
            a = a[max(0, loud[0] - 300):loud[-1] + 1500]
            if len(a) / sr < room:
                break
        else:
            raise SystemExit(f'"{line}" takes {len(a) / sr:.1f} s and has {room:.1f} s')
        a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
        j = int(start * SR)
        a = a[:len(out) - j]
        out[j:j + len(a)] += a / np.abs(a).max() * .8
    return out


def main():
    plan, frames, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    s = script(plan['story'])
    n = round(s['SECONDS'] * FPS)
    names = [frames / f's-{i:03d}.png' for i in range(n)]
    missing = [p.name for p in names if not p.exists()]
    assert not missing, f'{len(missing)} pictures missing: {missing[:5]}'
    for p in names[::24]:
        assert np.asarray(Image.open(p).convert('L')).std() > 4, f'{p.name} looks empty'
    total = (n + END) / FPS
    brand = plan.get('brand')
    badge = logo(74, brand)
    layers = [(a, b, layer(rows, y, 900, panel=panel)) for a, b, y, panel, rows in s['WORDS']]
    card = plan['end']
    gold, soft = (255, 194, 58), (223, 230, 242)
    end = layer([(card[0], 104, True, (255, 255, 255), 2), (card[1], 76, True, gold, 2)] + [(x, 34, False, soft, 2) for x in card[2:]], 800)
    lines = s['SAY'] + [(s['SECONDS'] + .2, plan['end_say'])]
    talk = voice(lines, total, s.get('VOICE', 'bf_emma'))
    band = Band(total)
    s['music'](band)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'mix.wav'
        sf.write(wav, band.mix(talk, s.get('ROOM', .18)), SR)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', str(wav),
                               '-vf', 'noise=alls=4:allf=t,format=yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-c:v', 'libx264', '-crf', '20', '-preset', 'medium',
                               '-maxrate', '8M', '-bufsize', '16M', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(out)], stdin=subprocess.PIPE)
        for i, p in enumerate(names):
            t = i / FPS
            f = Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS)
            f.paste(badge, ((W - badge.width) // 2, 96), badge)
            for a, b, im in layers:
                if a <= t < b:
                    k = min(1 if a == 0 else ease((t - a) / .35), clamp01((b - t) / .15))
                    put(f, im, k, (1 - k) * 30 if t - a < .5 else 0)
            ff.stdin.write(f.tobytes())
        last = Image.open(names[-1]).convert('RGB').resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC)
        dark = Image.blend(last.point(lambda v: int(v * .32)), Image.new('RGB', (W, H), s['TINT']), .62)
        big = logo(360 if brand == 'paperlane' else 150, brand, big=True)
        for i in range(END):
            k = ease(i / 10)
            f = Image.blend(last, dark, k)
            f.paste(big, ((W - big.width) // 2, 734 - big.height), big)
            put(f, end, k, (1 - k) * 40)
            ff.stdin.write(f.tobytes())
        ff.stdin.close()
        assert ff.wait() == 0, 'video encoding failed'
    check(out, total)
    out.with_suffix('.json').write_text(json.dumps({**plan, 'spoken': [x for _, x in lines], 'seconds': total}, indent=2, ensure_ascii=False) + '\n')
    print('film ready', out, round(total, 1), 's', out.stat().st_size, 'bytes')


def clamp01(x):
    return max(0.0, min(1.0, x))


if __name__ == '__main__':
    main()
