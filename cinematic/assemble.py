"""Join the rendered pictures into the finished film: words, voice, sound, checks.

python assemble.py plan.json frames_dir out.mp4
"""
import datetime as dt
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.signal import butter, fftconvolve, sosfilt

import data_deal  # noqa: E402
import lines as words_for  # noqa: E402
import place_sounds  # noqa: E402

HERE = Path(__file__).parent
W, H, FPS = 1080, 1920, 24
CLOSE, SHOT, HIT, PRICE_HIT, END = 30, 108, 7, 46, 58
LIFT = 16                  # a present opens at this frame (gifts.py)
OPEN = CLOSE / FPS        # seconds of close-up before the first deal
STARTS = []              # the frame where each deal begins; a deal stays longer when the voice has more to say
GOLD, SOFT = (255, 194, 58), (223, 230, 242)
SR = 48000


def font(size, heavy=True):
    return ImageFont.truetype(str(HERE / 'assets' / ('bric800.ttf' if heavy else 'inter600.ttf')), size)


def wrap(d, words, f, width):
    lines, cur = [], ''
    for w in words.split():
        if cur and d.textlength(cur + ' ' + w, font=f) > width:
            lines.append(cur); cur = w
        else:
            cur = (cur + ' ' + w).strip()
    return lines + [cur]


def layer(rows, y, width=900, panel=False):
    """rows: (text, size, heavy, colour, most lines). Words shrink to fit; they are never cut off."""
    im = Image.new('RGBA', (W, H))
    d = ImageDraw.Draw(im)
    top = y
    for words, size, heavy, colour, most in rows:
        f = font(size, heavy)
        lines = wrap(d, words, f, width)
        while (len(lines) > most or max(d.textlength(x, font=f) for x in lines) > width) and size > 22:
            size -= 2
            f = font(size, heavy)
            lines = wrap(d, words, f, width)
        for x in lines:
            d.text((W / 2, y), x, font=f, fill=colour, anchor='ma')
            y += int(size * 1.12)
        y += int(size * .22)
    if panel:       # small words need a calm background
        plate = Image.new('RGBA', (W, H))
        ImageDraw.Draw(plate).rounded_rectangle((70, top - 34, W - 70, y + 22), 36, fill=(3, 10, 24, 205), outline=(255, 194, 58, 90), width=2)
        return Image.alpha_composite(plate, im)
    small = im.resize((W // 4, H // 4)).getchannel('A').filter(ImageFilter.GaussianBlur(5))
    shade = Image.new('RGBA', (W, H), (0, 4, 12, 255))
    shade.putalpha(small.resize((W, H)).point(lambda v: min(255, int(v * 1.5))))
    return Image.alpha_composite(shade, im)


def logo(height, brand=None, big=False):
    if brand == 'paperlane':        # the shop's own logo: the name alone when small, the whole picture at the end
        im = Image.open(HERE / 'assets' / 'paperlane-logo.jpg').convert('RGBA')
        im = im.crop((190, 0, 910, 725) if big else (235, 440, 870, 622))
    else:
        im = Image.open(HERE / 'assets' / 'cwuc-logo.png').convert('RGBA')
    im = im.resize((round(im.width * height / im.height), height), Image.LANCZOS)
    plate = Image.new('RGBA', (im.width + 44, height + 24))
    ImageDraw.Draw(plate).rounded_rectangle((0, 0, plate.width - 1, plate.height - 1), 20, fill=(255, 248, 236, 255))
    plate.alpha_composite(im, (22, 12))
    return plate


def shaded():
    """Dark top and bottom for the close-up, so its words read on any product, white paper too."""
    y = np.arange(H)
    a = np.maximum(np.clip((430 - y) / 330, 0, 1) * 215, np.clip((y - 980) / 420, 0, 1) * 225).astype(np.uint8)
    im = Image.new('RGBA', (W, H), (0, 4, 14, 255))
    im.putalpha(Image.fromarray(np.repeat(a[:, None], W, 1)))
    return im


def veil():
    """A soft dark top for the bright places, so the product's name reads on full shelves, trees and curtains."""
    a = (np.clip((640 - np.arange(H)) / 340, 0, 1) * 185).astype(np.uint8)
    im = Image.new('RGBA', (W, H), (0, 6, 18, 255))
    im.putalpha(Image.fromarray(np.repeat(a[:, None], W, 1)))
    return im


def stamp(deal):
    t = dt.datetime.fromisoformat(deal['checked'])
    return f'checked {t.day} {t:%b}, {t:%H:%M}'


def ease(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 4


def put(frame, im, k, dy=0):
    if k <= 0:
        return
    if k < 1:
        im = im.copy()
        im.putalpha(im.getchannel('A').point(lambda v: int(v * k)))
    frame.paste(im, (0, int(dy)), im)


def voice(plan):
    """The voice for each deal, and how many frames every deal needs so nobody is cut off."""
    root = Path.home() / '.cache/cwuc-voice-assets'
    from kokoro_onnx import Kokoro
    k = Kokoro(str(root / 'kokoro-v1.0.onnx'), str(root / 'voices-v1.0.bin'))
    deals, own = plan['deals'], plan.get('words')
    said = [d['say'] for d in deals] if own else words_for.lines_for(deals)
    said = said + [plan.get('end_say', 'Check before you buy.')]
    clips = []
    for i, line in enumerate(said):
        most = SHOT / FPS - .4 if own or i == len(deals) else 7.6
        for speed in ((1.0, 1.1, 1.2, 1.3) if own else (1.05, 1.12, 1.2)):
            a, sr = k.create(line, voice='bf_emma', lang='en-gb', speed=speed)
            loud = np.where(np.abs(a) > .012)[0]
            a = a[max(0, loud[0] - 300):loud[-1] + 1500]
            if len(a) / sr < most:
                break
        a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
        clips.append(a / np.abs(a).max() * .8)
    slots = [SHOT if own else max(SHOT, int(np.ceil((len(a) / SR + .75) * FPS))) for a in clips[:-1]]
    starts = [CLOSE + sum(slots[:i]) for i in range(len(slots) + 1)]
    total = (starts[-1] + END) / FPS
    out, ends = np.zeros(int(total * SR)), 0
    for i, a in enumerate(clips):
        start = starts[i] / FPS + (.15 if i == len(deals) else .25)
        j = int(max(start, ends + .1) * SR)
        a = a[:len(out) - j]
        out[j:j + len(a)] += a
        ends = (j + len(a)) / SR
    return out, said, starts, total


CAROL = [(1, 'C5')] + [(b, n) for bar in (
    ((1, 'F5'), (.5, 'F5'), (.5, 'G5'), (.5, 'F5'), (.5, 'E5')), ((1, 'D5'), (1, 'D5'), (1, 'D5')), ((1, 'G5'), (.5, 'G5'), (.5, 'A5'), (.5, 'G5'), (.5, 'F5')),
    ((1, 'E5'), (1, 'C5'), (1, 'C5')), ((1, 'A5'), (.5, 'A5'), (.5, 'B5'), (.5, 'A5'), (.5, 'G5')), ((1, 'F5'), (1, 'D5'), (.5, 'C5'), (.5, 'C5')),
    ((1, 'D5'), (1, 'G5'), (1, 'E5')), ((2, 'F5'),)) for b, n in bar]      # traditional, long out of copyright
PITCH = {'C5': 523.25, 'D5': 587.33, 'E5': 659.26, 'F5': 698.46, 'G5': 783.99, 'A5': 880.0, 'B5': 932.33}


def christmas(count, total, talk):
    """Music box carol, sleigh bells, rustling paper and a pop as each present opens."""
    rng = np.random.default_rng(8)
    n = int(total * SR)
    L = np.zeros((n, 2))
    tt = lambda d: np.arange(int(SR * d)) / SR
    bp = lambda x, a, b: sosfilt(butter(2, [a, b], 'bandpass', fs=SR, output='sos'), x)

    def add(x, t, g, p=0):
        i = int(t * SR)
        x = x[:max(0, n - i)]
        L[i:i + len(x), 0] += x * g * (1 - max(0, p))
        L[i:i + len(x), 1] += x * g * (1 + min(0, p))

    def pluck(f, t, g, p=0, long=1.6):
        u = tt(long)
        add(sum(a * np.sin(2 * np.pi * f * m * u) * np.exp(-u * d) for m, a, d in ((1, 1, 2.6), (2, .35, 4), (4.07, .22, 9), (6.9, .08, 16))) * np.minimum(1, u / .002), t, g, p)
    beat = (total - .9) / 48
    t = .05
    for _ in range(2):
        for length, note in CAROL:
            pluck(PITCH[note] * 2, t, .13, rng.uniform(-.25, .25))
            t += length * beat
    for bar, root in enumerate((174.6, 146.8, 196.0, 130.8, 220.0, 146.8, 130.8, 174.6) * 2):
        at = .05 + beat + bar * 3 * beat
        pluck(root, at, .16, -.1, 2.2)
        for k in (1, 2):
            for m in (2, 2.52, 3):
                pluck(root * m, at + k * beat, .035, .15, .8)
    for i in range(int((total - 1) / beat)):        # sleigh bells
        u = tt(.22)
        add(bp(rng.standard_normal(len(u)), 6500, 13000) * np.exp(-u * 24), .05 + i * beat, .10 if i % 3 == 1 else .05, .3)
    for i in range(count):
        a, b = (STARTS[i]) / FPS, (STARTS[i] + LIFT) / FPS
        for k in range(5):                          # rustle while it shakes
            u = tt(.10)
            add(bp(rng.standard_normal(len(u)), 1800, 9000) * np.exp(-u * 30), a + k * .11, .16, rng.uniform(-.5, .5))
        u = tt(.35)
        add(np.sin(2 * np.pi * (180 * u + 9 * (1 - np.exp(-u * 40)))) * np.exp(-u * 16), b, .75)
        u = tt(.9)
        add(bp(rng.standard_normal(len(u)), 900, 7000) * np.exp(-u * 5) * np.minimum(1, u / .03), b, .28)
        for k in range(12):                         # sparkle
            pluck(1568 * 2 ** (rng.choice([0, 2, 4, 7, 9, 12]) / 12), b + .05 + k * .06, .035, rng.uniform(-.7, .7), .6)
        c = (STARTS[i] + PRICE_HIT) / FPS
        for f in (1046.5, 1318.5, 1568):
            pluck(f, c, .11, 0, 1.8)
    ir = rng.standard_normal(int(SR * 1.1)) * np.exp(-tt(1.1) * 5)
    ir /= np.sqrt((ir ** 2).sum())
    M = np.tanh(L + .18 * np.stack([fftconvolve(L[:, c], ir)[:n] for c in (0, 1)], 1))
    w = int(.08 * SR)
    level = np.sqrt(np.convolve(talk ** 2, np.ones(w) / w, 'same'))
    M *= (1 - .6 * np.clip(level / .08, 0, 1))[:, None] * .8
    M += talk[:, None]
    M[-int(.4 * SR):] *= np.linspace(1, 0, int(.4 * SR))[:, None]
    return M * .9 / np.abs(M).max()


def sound(count, total, talk, marks=None):
    rng = np.random.default_rng(4)
    n = int(total * SR)
    L = np.zeros((n, 2))
    tt = lambda d: np.arange(int(SR * d)) / SR
    bp = lambda x, a, b: sosfilt(butter(2, [a, b], 'bandpass', fs=SR, output='sos'), x)
    lp = lambda x, a: sosfilt(butter(2, a, 'low', fs=SR, output='sos'), x)
    nz = lambda d: rng.standard_normal(int(SR * d))

    def add(x, t, g, p=0):
        i = int(t * SR)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:n - i]
        L[i:i + len(x), 0] += x * g * (1 - max(0, p))
        L[i:i + len(x), 1] += x * g * (1 + min(0, p))

    def boom(t0, g):
        u = tt(1.6)
        add(np.sin(2 * np.pi * (36 * u + 3.4 * (1 - np.exp(-u * 16)))) * np.exp(-u * 2.8), t0, g)
        add(lp(nz(.4), 900) * np.exp(-tt(.4) * 14), t0, g * .7)

    def splash(t0, g):
        u = tt(2.0)
        add(bp(nz(2.0), 500, 3500) * np.exp(-u * 3.4) * np.minimum(1, u / .02), t0, .38 * g, -.15)
        add(bp(nz(2.0), 2500, 11000) * np.exp(-u * 2.4) * np.minimum(1, u / .05), t0 + .02, .26 * g, .2)
        for _ in range(80):
            q, v, f = rng.exponential(.5) + .1, tt(.05 + .04 * rng.random()), 700 + 2600 * rng.random()
            add(np.sin(2 * np.pi * (f * v + f * 4 * v * v)) * np.exp(-v * 70), t0 + q, .04 * g, rng.uniform(-.8, .8))

    def metal(t0, g):
        u = tt(1.1)
        for f, a in ((1240, 1), (2310, .7), (3170, .5), (4890, .35)):
            add(np.sin(2 * np.pi * f * u) * np.exp(-u * (5 + f / 900)), t0, .05 * g * a, rng.uniform(-.3, .3))
    t = tt(total)
    for f, p in ((55, -.3), (55.4, .3), (82.5, 0), (110.3, .2)):
        x = np.sin(2 * np.pi * f * t)
        add(lp(x + .4 * np.sign(x), 500) * (.7 + .3 * np.sin(2 * np.pi * t / 4.5)), 0, .045, p)
    chords = ((220, 277.2, 329.6), (246.9, 311.1, 370), (261.6, 329.6, 392))
    marks = marks or [(s / FPS, (s + PRICE_HIT) / FPS) for s in STARTS[:count]]
    if marks[0][0] is not None:
        u = tt(OPEN + .3)
        add(bp(nz(OPEN + .3), 300, 6000) * (u / u[-1]) ** 3, 0, .20)
    for i in range(6):      # single drops during the close-up
        v, f = tt(.06), 900 + 900 * rng.random()
        add(np.sin(2 * np.pi * (f * v + f * 5 * v * v)) * np.exp(-v * 60), .12 + i * .19, .10, rng.uniform(-.6, .6))
    for i, (a, b) in enumerate(marks):
        u = tt(.8)
        add(bp(nz(.8), 400, 5000) * (u / .8) ** 4, b - .8, .22)
        if a is not None:
            a += HIT / FPS
            boom(a, .7); splash(a, 1); metal(a, .6)
        boom(b, .85); splash(b, .7); metal(b, 1.5)
        v = tt(2.6)
        for f in chords[i % 3]:
            add(np.sin(2 * np.pi * f * v) * np.exp(-v * 1.4) * np.minimum(1, v / .02), b, .04)
    ir = nz(1.4) * np.exp(-tt(1.4) * 3.8)
    ir /= np.sqrt((ir ** 2).sum())
    wet = np.stack([fftconvolve(L[:, c], ir)[:n] for c in (0, 1)], 1)
    M = np.tanh((L + .25 * wet) * 1.05)
    w = int(.08 * SR)
    level = np.sqrt(np.convolve(talk ** 2, np.ones(w) / w, 'same'))
    M *= (1 - .55 * np.clip(level / .08, 0, 1))[:, None] * .75
    M += talk[:, None]
    M[-int(.4 * SR):] *= np.linspace(1, 0, int(.4 * SR))[:, None]
    return M * .9 / np.abs(M).max()


def check(path, seconds):
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)]))
    v = next(s for s in probe['streams'] if s['codec_type'] == 'video')
    assert any(s['codec_type'] == 'audio' for s in probe['streams']), 'no sound'
    assert (v['width'], v['height'], v['codec_name'], v['pix_fmt']) == (W, H, 'h264', 'yuv420p'), 'wrong picture format'
    assert abs(float(probe['format']['duration']) - seconds) < .2, 'wrong length'
    assert 1_000_000 < path.stat().st_size < 36_000_000, 'wrong file size'        # the store for post videos refuses files over about 40 MB
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(path), '-f', 'null', '-'], check=True)


def facts_of(d):
    """The words over and under one deal: its name and shop, and what our checks found."""
    if d.get('data'):
        facts, note = data_deal.panel(d, data_deal.day_stamp(d))
        top = layer([(d['amount'] + ' of data', 84, True, (255, 255, 255), 1), ('from ' + d['shop'], 54, True, GOLD, 1)], 258)
        return top, layer([(facts[0], 50, True, (255, 255, 255), 1)] + [(x, 38, False, SOFT, 1) for x in facts[1:]] + [(note, 28, False, SOFT, 1)], 1462, 840, panel=True)
    if d['options'].get('board'):    # a white photo board stands behind these words: smaller, on the calm dark panel
        top = layer([(words_for.screen_name(d['name']), 52, True, (255, 255, 255), 2), ('at ' + d['shop'], 46, True, GOLD, 1)], 288, 840, panel=True)
    else:
        top = layer([(words_for.screen_name(d['name']), 74, True, (255, 255, 255), 2), ('at ' + d['shop'], 54, True, GOLD, 1)], 258)
    less = words_for.rand(d['usual']) - words_for.rand(d['price_label'])
    less = f'R{less:.2f}'.replace('.00', '')
    picture = f"Photo: {d['shop']}" if d['kind'] == 'photo' else 'Illustration, not the exact product'
    return top, layer([(f'{less} less than usual', 62, True, (255, 255, 255), 1),
                       (f"Usually {d['usual']} in our checks since {d['since']}", 38, False, SOFT, 1),
                       (d['total'], 48, True, GOLD, 2) if words_for.dear_delivery(d) else (d['total'], 38, False, SOFT, 2),
                       (f'{stamp(d)} · {picture}', 28, False, SOFT, 1)], 1462, 840, panel=True)


def main():
    global STARTS
    plan, frames, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    if plan.get('story'):
        import story_film
        return story_film.main()
    if plan.get('hook'):
        import traceback
        import hook_film
        try:
            return hook_film.film(plan, frames, out)
        except Exception:  # noqa: BLE001 - the slot is never empty: the film as we made it before goes out instead
            traceback.print_exc()
            print('::warning::The film with the hook could not be made; this is the film without it.', flush=True)
    deals = plan['deals']
    names = [[frames / f'd{d}-{i:03d}.png' for i in range(SHOT)] for d in range(len(deals))]
    close = [frames / f'dc-{i:03d}.png' for i in range(CLOSE)]
    missing = [p.name for row in [close] + names for p in row if not p.exists()]
    assert not missing, f'{len(missing)} pictures missing: {missing[:5]}'
    for row in names:       # a black or blank picture means the render failed
        for i in (30, 90):
            assert np.asarray(Image.open(row[i]).convert('L')).std() > 12, f'{row[i].name} looks empty'
    day = dt.date.fromisoformat(plan['day'])
    brand = plan.get('brand')
    badge = logo(74, brand)
    own = plan.get('words')          # our own product films bring their own words
    tops, bottoms = [], []
    for d in deals:
        if own:
            tops.append(layer([(d['top'][0], 84, True, (255, 255, 255), 2), (d['top'][1], 50, True, GOLD, 2)], 270))
            bottoms.append(layer([(d['bottom'][0], 54, True, (255, 255, 255), 2)] + [(x, 34, False, SOFT, 2) for x in d['bottom'][1:]], 1462, 840, panel=True))
            continue
        top, bottom = facts_of(d)
        tops.append(top)
        bottoms.append(bottom)
    if own:
        hook = layer([(own['hook'], 38, False, SOFT, 1)], 205)
        end = layer([(own['end'][0], 104, True, (255, 255, 255), 2), (own['end'][1], 76, True, GOLD, 2)] + [(x, 34, False, SOFT, 2) for x in own['end'][2:]], 800)
    else:
        hook = layer([(words_for.count_words(deals), 40, False, SOFT, 1)], 205)
        end = layer([('Check before', 118, True, (255, 255, 255), 1), ('you buy.', 118, True, GOLD, 1),
                     ('cwhereucheaper.co.za', 56, True, (255, 255, 255), 1),
                     (f'Prices checked {words_for.checked_on(deals)} and can change. AI voice.', 28, False, SOFT, 2)], 800)
    first = own.get('open', deals[0]['top']) if own else (words_for.count_words(deals), 'Real savings, checked by us' if any(d.get('data') for d in deals) else 'Below its usual price' if len(deals) == 1 else 'Below their usual price')
    if plan.get('setting') == 'gifts' and not own:
        first = ('Merry Christmas!', words_for.count_words(deals) + ' to unwrap')
    place = plan.get('setting') if not own else None
    if place in place_sounds.OPENING:
        first = (place_sounds.OPENING[place], words_for.count_words(deals))
    opening = Image.alpha_composite(shaded(), layer([(first[0], 124, True, (255, 255, 255), 2), (first[1], 64, True, GOLD, 2)], 1300))
    opening = Image.alpha_composite(opening, hook)
    if place in place_sounds.OPENING:
        hook = Image.alpha_composite(veil(), hook)
    talk, lines, STARTS, total = voice(plan)
    place_sounds.STARTS = STARTS
    make_sound = christmas if plan.get('setting') == 'gifts' else place_sounds.tune(place) or sound
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'mix.wav'
        sf.write(wav, make_sound(len(deals), total, talk), SR)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                               '-i', str(wav), '-vf', 'noise=alls=5:allf=t,format=yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000',
                               '-c:v', 'libx264', '-crf', '20' if own else '18', '-preset', 'medium', '-maxrate', '8M' if own else '6M', '-bufsize', '16M' if own else '12M', '-c:a', 'aac', '-b:a', '192k',
                               '-movflags', '+faststart', '-shortest', str(out)], stdin=subprocess.PIPE)
        for i, p in enumerate(close):
            f = Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS)
            put(f, opening, 1)
            f.paste(badge, ((W - badge.width) // 2, 96), badge)
            ff.stdin.write(f.tobytes())
        for d, row in enumerate(names):
            for i in range(STARTS[d + 1] - STARTS[d]):
                if i < SHOT:
                    f = Image.open(row[i]).convert('RGB').resize((W, H), Image.LANCZOS)
                    still = f.copy()       # the picture before any words go on it
                else:           # the camera keeps creeping in while the voice finishes
                    z = 1 - .045 * (1 - math.exp(-(i - SHOT + 1) / 70))
                    f = still.resize((W, H), Image.BICUBIC, box=(W * (1 - z) / 2, H * (1 - z) * .55, W * (1 + z) / 2, H * z + H * (1 - z) * .55))
                put(f, hook, 1)
                f.paste(badge, ((W - badge.width) // 2, 96), badge)
                a = ease((i - 2) / 9)
                put(f, tops[d], a, (1 - a) * -30)
                b = ease((i - PRICE_HIT - 5) / 10)
                put(f, bottoms[d], b, (1 - b) * 40)
                ff.stdin.write(f.tobytes())
        last = Image.open(names[-1][-1]).convert('RGB').resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC)
        dark = last.point(lambda v: int(v * .32))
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
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(out), '-vf', f'fps={7 / total},scale=270:480,tile=7x1', '-frames:v', '1', str(out.with_suffix('.jpg'))], check=True)
    out.with_suffix('.json').write_text(json.dumps({**plan, 'spoken': lines, 'seconds': total}, indent=2) + '\n')
    print('film ready', out, round(total, 1), 's', out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
