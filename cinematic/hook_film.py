"""Puts a deals film with a hook and rehooks together. The words and the order come from hook.py.

What the viewer gets, and it works with the sound off:
  0 s    the first product, Susie's face and two real prices: which one is today's?
  3 s    the answer: the usual price is crossed out
  8 s    the promise: the biggest saving comes last, with the shape of that product in the dark
  11 s   the next product with its price hidden, then the answer
  20 s   the last product: its usual price, 3-2-1, and today's price
  end    which one would you buy?
"""
import datetime as dt
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence

import assemble as A
import hook
import lines as words_for
import place_sounds
from tunes import Band

W, H, FPS, SR = A.W, A.H, A.FPS, A.SR
SHOT, HIT = A.SHOT, A.PRICE_HIT
WHITE, GOLD, SOFT, CREAM = (255, 255, 255), A.GOLD, A.SOFT, (255, 248, 236)
NAVY, CORAL, TEAL, GREY = (6, 55, 95), (238, 95, 80), (31, 162, 148), (150, 158, 170)
LONGEST = 42.0              # seconds: longer than this and something is wrong with the words
CALM, BRISK = (1.12, 1.18, 1.25), (1.22, 1.28, 1.32)       # how fast the voice speaks; brisk when long names make a long film
AIM = 34.0
HERE = Path(__file__).parent


# ------------------------------------------------------------------ small moving parts
def back(x):
    """Fast in, a little past the mark, and back."""
    x = min(1, max(0, x))
    return 1 + 2.9 * (x - 1) ** 3 + 1.9 * (x - 1) ** 2


def stick(frame, im, x, y, size=1.0, turn=0.0, clear=1.0):
    """Put a small picture with its middle at x, y."""
    if size <= .02 or clear <= 0:
        return
    if abs(size - 1) > .002:
        im = im.resize((max(1, round(im.width * size)), max(1, round(im.height * size))), Image.BICUBIC)
    if abs(turn) > .05:
        im = im.rotate(turn, Image.BICUBIC, expand=True)
    if clear < 1:
        im = im.copy()
        im.putalpha(im.getchannel('A').point(lambda v: int(v * clear)))
    frame.paste(im, (round(x - im.width / 2), round(y - im.height / 2)), im)


def down(f, by, sky=None):
    """The picture moved down; its own top, mirrored, fills the gap (dark under the veil, behind the words).
    sky: take that top from this picture instead, where something is falling through the real one."""
    if by <= 0:
        return f
    out = Image.new('RGB', f.size)
    out.paste(f, (0, by))
    if sky is None:
        out.paste(f.crop((0, 0, f.width, by)).transpose(Image.FLIP_TOP_BOTTOM), (0, 0))
    else:
        soft = 90                                                 # the two run into each other here
        mask = Image.new('L', (1, by + soft), 255)
        for y in range(soft):
            mask.putpixel((0, by + y), 255 - 255 * (y + 1) // soft)
        out.paste(sky.crop((0, 0, f.width, by + soft)).transpose(Image.FLIP_TOP_BOTTOM), (0, 0), mask.resize((f.width, by + soft)))
    return out


def fit(d, words, size, width):
    f = A.font(size)
    while d.textlength(words, font=f) > width and size > 30:
        size -= 2
        f = A.font(size)
    return f


def tag(words, w=470, h=146, fill=CREAM, ink=NAVY, label=None, struck=False):
    """A price tag with a hole and a shadow. struck: crossed out."""
    pad = 34
    im = Image.new('RGBA', (w + 2 * pad, h + 2 * pad + (46 if label else 0)))
    shade = Image.new('RGBA', im.size)
    ImageDraw.Draw(shade).rounded_rectangle((pad, pad + 10, pad + w, pad + h + 10), 30, fill=(0, 6, 18, 170))
    im = Image.alpha_composite(im, shade.filter(ImageFilter.GaussianBlur(12)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), 30, fill=(*fill, 255))
    d.ellipse((pad + 20, pad + h / 2 - 14, pad + 48, pad + h / 2 + 14), fill=(*NAVY, 255))
    f = fit(d, words, 106, w - 96)
    d.text((pad + w / 2 + 16, pad + h / 2), words, font=f, fill=(*ink, 255), anchor='mm')
    if struck:
        long = d.textlength(words, font=f) / 2 + 26
        d.line((pad + w / 2 + 16 - long, pad + h / 2 + 20, pad + w / 2 + 16 + long, pad + h / 2 - 20), fill=(*CORAL, 255), width=13)
    if label:
        lf = A.font(36)
        lw = d.textlength(label, font=lf) / 2 + 24
        d.rounded_rectangle((pad + w / 2 - lw, pad + h - 14, pad + w / 2 + lw, pad + h + 42), 26, fill=(*(CORAL if struck else TEAL), 255))
        d.text((pad + w / 2, pad + h + 13), label, font=lf, fill=WHITE, anchor='mm')
    return im


class Susie:
    """Her head and shoulders in a round frame; hair and hands may stick out over the top."""
    R = 178

    def __init__(self, mood):
        with Image.open(HERE / 'susie' / f'{mood}.webp') as clip:
            self.clip = [f.convert('RGBA') for f in ImageSequence.Iterator(clip)]
        r, (w, h) = self.R, self.clip[0].size
        self.box = (w + 40, h + 50)
        self.mid = (self.box[0] // 2 + 31, self.box[1] - r - 22)          # the clip has more room on her right hand's side
        cx, cy = self.mid
        inside = Image.new('L', self.box)
        d = ImageDraw.Draw(inside)
        d.ellipse((cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8), fill=255)
        d.rectangle((0, 0, self.box[0], cy), fill=255)                      # free above the middle
        if mood == 'show':
            d.rectangle((0, 0, cx, cy + 105), fill=255)                     # and her pointing arm comes out of the frame
            d.rectangle((0, 0, cx - 118, cy + 160), fill=255)
        self.inside = inside
        self.plate = Image.new('RGBA', self.box)
        soft = Image.new('RGBA', self.box)
        ImageDraw.Draw(soft).ellipse((cx - r, cy - r + 10, cx + r, cy + r + 10), fill=(0, 6, 18, 170))
        self.plate = Image.alpha_composite(self.plate, soft.filter(ImageFilter.GaussianBlur(12)))
        ImageDraw.Draw(self.plate).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*TEAL, 255), outline=(*GOLD, 255), width=11)
        self.ring = Image.new('RGBA', self.box)
        ImageDraw.Draw(self.ring).arc((cx - r, cy - r, cx + r, cy + r), 0, 128 if mood == 'show' else 180, fill=(*GOLD, 255), width=11)

    def at(self, i):
        """Her picture number i; after the last one it goes back and forth, so nothing jumps."""
        n = len(self.clip)
        i = i if i < n else n - 1 - abs((i - n) % 48 - 24)
        im = self.plate.copy()
        her = Image.new('RGBA', self.box)
        her.paste(self.clip[i], (20, self.box[1] - self.clip[i].height - 14))
        her.putalpha(ImageChops.multiply(her.getchannel('A'), self.inside))
        return Image.alpha_composite(Image.alpha_composite(im, her), self.ring)

    def show(self, frame, i, x, y, size=1.0, clear=1.0):
        """x, y: where the middle of the round frame goes."""
        im = self.at(max(0, i))
        stick(frame, im, x + (self.box[0] / 2 - self.mid[0]) * size, y + (self.box[1] / 2 - self.mid[1]) * size, size, 0, clear)


def numeral(n):
    im = Image.new('RGBA', (420, 420))
    d = ImageDraw.Draw(im)
    d.ellipse((20, 20, 400, 400), fill=(3, 10, 24, 205), outline=(*GOLD, 255), width=14)
    d.text((210, 206), str(n), font=A.font(290), fill=(*GOLD, 255), anchor='mm')
    return im


def confetti(frame, t, seed=3):
    """Paper from above for the biggest saving. t: seconds since its price came."""
    if not 0 <= t < 2.2:
        return
    rng, d = np.random.default_rng(seed), ImageDraw.Draw(frame)
    for k in range(120):
        x, v, w, p = rng.uniform(0, W), rng.uniform(520, 1050), rng.uniform(9, 19), rng.uniform(0, 6.3)
        y = -60 - rng.uniform(0, 620) + v * t + 150 * t * t
        if not -30 < y < 1420:
            continue
        x += 46 * math.sin(3.1 * t + p)
        a, b, q = w, w * (.25 + .75 * abs(math.sin(7 * t + p))), .8 * math.sin(4 * t + p)
        c, s = math.cos(q), math.sin(q)
        d.polygon([(x + u * a * c - z * b * s, y + u * a * s + z * b * c) for u, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], fill=(GOLD, CORAL, TEAL, CREAM)[k % 4])


# ------------------------------------------------------------------ the voice
class Voice:
    def __init__(self):
        from kokoro_onnx import Kokoro
        root = Path.home() / '.cache/cwuc-voice-assets'
        self.k = Kokoro(str(root / 'kokoro-v1.0.onnx'), str(root / 'voices-v1.0.bin'))

    def say(self, line, most=99.0, speeds=CALM):
        for speed in speeds:
            a, sr = self.k.create(line, voice='bf_emma', lang='en-gb', speed=speed)
            loud = np.where(np.abs(a) > .012)[0]
            a = a[max(0, loud[0] - 300):loud[-1] + 1500]
            if len(a) / sr < most:
                break
        a = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a)
        return a / np.abs(a).max() * .8


def timeline(plan, say):
    """Every scene with its number of pictures, and every spoken line with its place. Frames, from the start of the film."""
    deals, script, rest = plan['deals'], hook.script(plan), hook.REST[plan['setting']]
    scenes, spoken, at = [], [], 0
    for i, (deal, s) in enumerate(zip(deals, script)):
        enter = 0 if i == 0 else rest                        # pictures in which the product comes in
        ready = enter + plan['hook']['waits'][i] + HIT - rest       # where the price comes when every waiting picture plays once
        ask = say(s['ask'], 4.5)
        start = 2 if i == 0 else 6
        talk = start + math.ceil(len(ask) / SR * FPS)
        beats = hook.BEAT * hook.COUNT if s.get('count') else 0
        need = talk + 4 + beats
        # a little spare time is suspense; more is a hole, so then the wait plays a bit faster. Too little: a bit slower.
        hit = max(need, min(ready, need + 9))
        if i == 0:
            hit = max(hit, 60)                               # two prices and a name need two and a half seconds to be read
        reply = say(s['answer'], 6.0)
        length = max(hit + SHOT - HIT, hit + 3 + math.ceil(len(reply) / SR * FPS) + 9)
        spoken.append((at + start, s['ask'], ask))
        count = [hit - hook.BEAT * (hook.COUNT - k) for k in range(hook.COUNT)] if beats else []
        for k, f in enumerate(count):
            w = ('Three!', 'Two!', 'One!')[k]
            spoken.append((at + f, w, say(w)))
        spoken.append((at + hit + 3, s['answer'], reply))
        scenes.append({'what': 'deal', 'n': i, 'at': at, 'enter': enter, 'hit': hit, 'count': count, 'length': length})
        at += length
        if i == 0 and hook.tease(plan):
            t = hook.tease(plan)
            a = say(t['say'], 4.0)
            n = max(48, 5 + math.ceil(len(a) / SR * FPS) + 8)
            spoken.append((at + 5, t['say'], a))
            scenes.append({'what': 'tease', 'at': at, 'length': n, **t})
            at += n
    a = say(hook.end(plan))
    n = max(66, 5 + math.ceil(len(a) / SR * FPS) + 14)
    spoken.append((at + 5, hook.end(plan), a))
    scenes.append({'what': 'end', 'at': at, 'length': n})
    return scenes, spoken, at + n


def pictures(plan, frames, scene):
    """The rendered pictures of one deal in playing order, up to the moment its own pictures run out."""
    n, setting = scene['n'], plan['setting']
    rest, again, wait = hook.REST[setting], hook.REDO.get(setting, ()), plan['hook']['waits'][scene['n']]
    row = [(frames / f'd{n}-{i:03d}.png', None, 0) for i in range(scene['enter'])]
    slots = scene['hit'] - scene['enter'] - (HIT - rest)          # room for the waiting pictures
    for k in range(slots):
        x = k * (wait - 1) / max(1, slots - 1)
        a, part = int(x), x - int(x)
        close = part < .08 or a + 1 >= wait
        row.append((frames / f'h{n}-{min(wait - 1, a):03d}.png', None if close else frames / f'h{n}-{a + 1:03d}.png', 0 if close else part))
    return row + [(frames / (f'r{n}-{i:03d}.png' if i in again else f'd{n}-{i:03d}.png'), None, 0) for i in range(rest, SHOT)]


def load(p):
    return Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------------ the scenes
class Look:
    def __init__(self, plan, frames):
        self.plan, self.frames, self.deals, self.script = plan, frames, plan['deals'], hook.script(plan)
        self.badge = A.logo(74)
        self.veil = A.veil()
        self.susie = {m: Susie(m) for m in ('surprised', 'think', 'show')}
        self.numerals = [numeral(n) for n in (3, 2, 1)]
        self.last = None

    def words(self, n):
        d, s, count = self.deals[n], self.script[n], len(self.deals)
        name = d['amount'] + ' of data' if d.get('data') else words_for.screen_name(d['name'])
        ask = A.layer([(s['line'], 80, True, WHITE, 1), (name, 44, False, CREAM, 2)], 236, 980)
        self.free = ask.crop((60, 236, W - 60, 700)).getchannel('A').point(lambda v: 255 if v > 250 else 0).getbbox()[3] + 236 + 22     # below the words
        if count > 1:            # how far we are, without words
            d = ImageDraw.Draw(ask)
            for j in range(count):
                x = W / 2 + (j - count / 2) * 122
                d.rounded_rectangle((x + 6, 214, x + 116, 222), 4, fill=(*(GOLD if j <= n else WHITE), 255 if j <= n else 110))
        return ask, *A.facts_of(self.deals[n])

    def tags(self, n):
        """The tags of a question: before the answer, after it, and whether it is the right one (it grows, the others shrink)."""
        d, s = self.deals[n], self.script[n]
        if s['kind'] == 'two':
            now = d['price_label']
            return [(tag(x), tag(x, fill=GOLD, label='today') if x == now else tag(x, fill=(226, 222, 214), ink=GREY, struck=True, label='usually'), x == now) for x in s['tags']]
        if s['kind'] == 'border':
            right = s['verdict'].strip('!')
            return [(tag(x + '?'), tag(x + '!', fill=GOLD) if x == right else tag(x + '?', fill=(226, 222, 214), ink=GREY, struck=True), x == right) for x in ('More', 'Less')]
        if s['kind'] == 'count':
            return [(tag(d['usual'], 560, label='usually'), tag(d['usual'], 560, fill=(226, 222, 214), ink=GREY, struck=True, label='usually'), False)]
        return [(tag('R ? ? ?'), tag(d['price_label'], fill=GOLD, label='today'), True)]

    def deal(self, scene):
        n, hit = scene['n'], scene['hit']
        s, first = self.script[n], n == 0
        ask, top, facts = self.words(n)
        tags = self.tags(n)
        side = -1 if (n + dt.date.fromisoformat(self.plan['day']).toordinal()) % 2 else 1         # Susie stands on the other side every time
        sx, tx = (W / 2 + side * 278, W / 2 - side * 240)
        her, big = self.susie['surprised' if first else 'think'], 1 if first else .86
        if self.plan['setting'] == 'studio':                  # there the product stands higher
            big *= .88
        row = pictures(self.plan, self.frames, scene)
        come = 0 if first else 14                             # a later question waits until its product has nearly arrived
        gone = hit + (32 if first else 24)                    # the answer has been read
        free, low = self.free, self.lower(n)
        sky = load(self.frames / f'd{n}-{SHOT - 1:03d}.png') if self.plan['setting'] == 'studio' else None
        near = 1 - .7 * min(1, max(0, (self.tall(n) - .7) / .4))                      # a tall product has little room left under its name
        for i in range(scene['length']):
            if i < len(row):
                p, q, part = row[i]
                f = load(p)
                if q:
                    f = Image.blend(f, load(q), part)
                self.last = still = f.copy()
            else:                   # while the voice finishes: one quick step closer to product and price, then slowly on
                j = i - len(row) + 1
                z = 1 - near * (.07 * A.ease(j / 6) + .045 * (1 - math.exp(-j / 70)))
                f = still.resize((W, H), Image.LANCZOS, box=(W * (1 - z) / 2, H * (1 - z) * .74, W * (1 + z) / 2, H * z + H * (1 - z) * .74))
            f = down(f, round(low * (1 - A.ease((i - gone) / 12))), sky)
            A.put(f, self.veil, 1)
            f.paste(self.badge, ((W - self.badge.width) // 2, 96), self.badge)
            leave = 1 - A.ease((i - gone) / 7)                      # how much of the question is still there
            if leave > 0:
                come_in = 1 if first else A.ease((i - 4) / 8)
                A.put(f, ask, come_in * leave)
                answered = i >= hit
                for j, (before, after, good) in enumerate(tags):
                    pop = 1 + .10 * math.exp(-i / 5) if first else back((i - come - 4 * j) / 9)
                    swing = 5 * math.exp(-i / 16) * math.sin(i / 3.2 + j * 2) if first else 0
                    tilt = (-3.5 if j % 2 == 0 else 3) + swing
                    im = before
                    if answered:
                        im, q = after, (i - hit) / FPS
                        pop = 1 + (.16 if good else -.08) * min(1, (i - hit) / 3) + (.10 * math.exp(-6 * q) if good else 0)
                    if s['kind'] in ('two', 'border'):
                        x, y = tx, free + big * (92 + j * 222)
                    else:
                        x, y = (tx, free + 190) if s['kind'] == 'guess' else (W / 2, free + 96)
                    stick(f, im, x, y + (1 - leave) * -30, big * pop * (.6 + .4 * leave) if s['kind'] != 'count' else pop * (.6 + .4 * leave), tilt, leave)
                if s['kind'] != 'count':
                    k = 1 + .04 * math.exp(-i / 5) if first else back((i - come + 2) / 9)
                    her.show(f, i + 8 if first else i - come, sx, free + 288 * big, big * k * (.5 + .5 * leave), leave)
            for k, at in enumerate(scene['count']):
                q = i - at
                if 0 <= q < hook.BEAT:
                    stick(f, self.numerals[k], W / 2, 830, .62 + .38 * back(q / 5), 0, 1 - A.ease((q - 11) / 5))
            if s['kind'] == 'count' and i >= hit:
                confetti(f, (i - hit) / FPS)
            a = A.ease((i - gone + 1) / 9)
            A.put(f, top, a, (1 - a) * -30)
            b = A.ease((i - (gone + 3 if low else hit + 5)) / 10)
            A.put(f, facts, b, (1 - b) * 40)
            yield f

    def tall(self, n):
        """How tall a product is for its width; a drawn one counts as tall."""
        d = self.deals[n]
        if d['kind'] == 'photo' and Path(d['options']['path']).exists():
            with Image.open(d['options']['path']) as im:
                return im.height / im.width
        return 1.2

    def lower(self, n):
        """How far the picture sinks during the question, so that a tall product stays in view under the words."""
        d, tall = self.deals[n], self.tall(n)
        least, most = {'till': (0, 200), 'studio': (230, 420), 'market': (0, 110), 'window': (0, 90)}.get(self.plan['setting'], (0, 0))
        if d['kind'] != 'photo':
            most = min(most, 260)
        return round(least + max(0, min(1, (tall - .4) / .6)) * (most - least))

    def shape(self):
        """The last product as a dark shape with a gold edge: enough to wonder about, not enough to know."""
        d = self.deals[-1]
        if d['kind'] == 'photo':
            path = Path(d['options']['path'])
            if path.exists() and not d['options'].get('board'):
                a = Image.open(path).convert('RGBA').getchannel('A')
                full = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(np.asarray(a) > 128, 30), iterations=12))
                a = Image.fromarray((full * 255).astype(np.uint8))
                k = min(620 / a.width, 500 / a.height)
                a = a.resize((round(a.width * k), round(a.height * k)), Image.LANCZOS)
                m = Image.new('L', (a.width + 120, a.height + 120))
                m.paste(a, (60, 60))
                im = Image.new('RGBA', m.size, (*GOLD, 0))
                im.putalpha(m.filter(ImageFilter.GaussianBlur(22)).point(lambda v: min(255, int(v * 1.3))))
                edge = Image.new('RGBA', m.size, (*GOLD, 0))
                edge.putalpha(m.filter(ImageFilter.MaxFilter(9)))
                dark = Image.new('RGBA', m.size, (4, 14, 30, 0))
                dark.putalpha(m)
                im = Image.alpha_composite(Image.alpha_composite(im, edge), dark)
                ImageDraw.Draw(im).text((im.width / 2, im.height / 2), '?', font=A.font(230), fill=(*GOLD, 255), anchor='mm')
                return im
        im = Image.new('RGBA', (620, 620))
        ImageDraw.Draw(im).text((310, 310), '?', font=A.font(560), fill=(*GOLD, 255), anchor='mm')
        return im

    def dark(self, amount=.30):
        """The last picture, blurred and dark, as a calm background."""
        soft = self.last.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC)
        return soft, Image.blend(soft.point(lambda v: int(v * amount)), Image.new('RGB', (W, H), (4, 24, 46)), .45)

    def tease(self, scene):
        soft, dark = self.dark()
        shape = self.shape()
        words = A.layer([(scene['top'], 84, True, WHITE, 2)], 250, 920)
        big = A.layer([(scene['big'], 156, True, GOLD, 1)], 1104, 960)
        her = self.susie['show']
        for i in range(scene['length']):
            k = A.ease(i / 7)
            f = Image.blend(soft, dark, .35 + .65 * k)
            A.put(f, words, A.ease((i - 1) / 6), (1 - A.ease((i - 1) / 6)) * -40)
            q = back((i - 3) / 10)
            stick(f, shape, W / 2, 768 + 8 * math.sin(i / 9), q * (1 + .0012 * i), 2.2 * math.sin(i / 11))
            q = A.ease((i - 12) / 7)
            A.put(f, big, q, (1 - q) * 50)
            her.show(f, i - 6, W / 2 + 60, 1590, 1.06 * back((i - 6) / 9))
            f.paste(self.badge, ((W - self.badge.width) // 2, 96), self.badge)
            yield f

    def small(self, n, w=300, h=340):
        """One deal as a small numbered picture with its price."""
        d, path = self.deals[n], Path(self.deals[n]['options'].get('path') or '-')
        if d['kind'] == 'photo' and path.exists():               # the product itself, whole, whatever the place looks like
            im, p = Image.new('RGB', (w, h), (255, 247, 233)), Image.open(path).convert('RGBA')
            p = p.crop(p.getchannel('A').point(lambda v: 255 * (v > 20)).getbbox() or (0, 0, *p.size))
            k = min((w - 44) / p.width, (h - 60) / p.height)
            p = p.resize((max(1, round(p.width * k)), max(1, round(p.height * k))), Image.LANCZOS)
            at = ((w - p.width) // 2, (h - p.height) // 2 + 8)
            shade = Image.new('L', (w, h))
            shade.paste(p.getchannel('A').point(lambda v: v * 90 // 255), (at[0], at[1] + 8))
            im.paste((90, 70, 50), (0, 0), shade.filter(ImageFilter.GaussianBlur(9)))
            im.paste(p, at, p)
        else:
            im = load(self.frames / f'd{n}-{SHOT - 1:03d}.png').crop((190, 420, 890, 420 + round(700 * h / w))).resize((w, h), Image.LANCZOS)
        mask = Image.new('L', (w, h))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 34, fill=255)
        out = Image.new('RGBA', (w + 60, h + 150))
        out.paste(im, (30, 40), mask)
        d = ImageDraw.Draw(out)
        d.rounded_rectangle((30, 40, 29 + w, 39 + h), 34, outline=(*GOLD, 255), width=6)
        d.ellipse((6, 10, 92, 96), fill=(*GOLD, 255))
        d.text((49, 52), str(n + 1), font=A.font(60), fill=(*NAVY, 255), anchor='mm')
        price = self.deals[n]['price_label']
        d.text((30 + w / 2, h + 92), price, font=fit(d, price, 66, w + 20), fill=WHITE, anchor='mm')
        return out

    def end(self, scene):
        deals, (soft, dark) = self.deals, self.dark()
        n = len(deals)
        ask = A.layer([('Which one would you buy?' if n > 1 else 'Would you buy it?', 104, True, WHITE, 2)], 300, 940)
        cards = [self.small(j) for j in range(n)]
        note = A.layer([('Check before you buy.', 74, True, GOLD, 1), ('cwhereucheaper.co.za', 52, True, WHITE, 1),
                        (f'Prices checked {words_for.checked_on(deals)} and can change. AI voice.', 28, False, SOFT, 2)], 1150)
        for i in range(scene['length']):
            f = Image.blend(soft, dark, A.ease(i / 8))
            k = A.ease(i / 7)
            A.put(f, ask, k, (1 - k) * 30)
            for j, c in enumerate(cards):
                stick(f, c, W / 2 + (j - (n - 1) / 2) * 340, 820, back((i - 3 - 4 * j) / 9))
            k = A.ease((i - 18) / 9)
            A.put(f, note, k, (1 - k) * 40)
            f.paste(self.badge, ((W - self.badge.width) // 2, 96), self.badge)
            yield f


# ------------------------------------------------------------------ the sound
def effects(plan, scenes, total):
    """Small sounds that go with the tags, the count and the promise."""
    b, script = Band(total, 11), hook.script(plan)
    for s in scenes:
        t = s['at'] / FPS
        if s['what'] == 'deal':
            kind = script[s['n']]['kind']
            come = 0 if s['n'] == 0 else 14 / FPS
            if s['n'] == 0:
                b.noise(0, .30, .20, 700, 7000, .05)
            for j in range(2 if kind in ('two', 'border') else 1):
                b.pop(t + come + .10 + j * .16, .42, 380 + 130 * j)
            for k, f in enumerate(s['count']):
                b.blip(('G4', 'A4', 'B4')[k], t + f / FPS, .16, .16)
                b.thud(t + f / FPS, .34, 95)
            hit = t + s['hit'] / FPS
            for k, note in enumerate(('E5', 'G5', 'C6') if kind != 'count' else ('C5', 'E5', 'G5', 'C6', 'E6')):
                b.bell(note, hit + .05 + k * .07, .13, 1.1, 0)
            if kind == 'count':
                b.noise(hit, 1.1, .16, 2500, 12000, .02)
        elif s['what'] == 'tease':
            b.rise(t - .22, .34, .30, 500, 7000)
            b.thud(t + .14, .55, 62)
            b.pop(t + 12 / FPS, .40, 300)
        else:
            for j in range(len(plan['deals'])):
                b.pop(t + (5 + 4 * j) / FPS, .36, 360 + 90 * j)
    return b.L


def mix(plan, scenes, spoken, total):
    talk = np.zeros(int(total * SR))
    for f, _, a in spoken:
        j = int(f / FPS * SR)
        a = a[:len(talk) - j]
        talk[j:j + len(a)] += a
    marks = [(None if s['n'] == 0 else s['at'] / FPS, (s['at'] + s['hit']) / FPS) for s in scenes if s['what'] == 'deal']
    music = (place_sounds.tune(plan['setting']) or A.sound)(len(marks), total, talk, marks)
    out = music + .55 * effects(plan, scenes, total)
    return out * .9 / np.abs(out).max()


def film(plan, frames, out):
    needed = [f'd{d}-{i:03d}.png' for d in range(len(plan['deals'])) for i in range(SHOT)]
    needed += [f'{name}-{i:03d}.png' for row in hook.pictures(plan).values() for name, i in row]
    missing = [n for n in needed if not (frames / n).exists()]
    assert not missing, f'{len(missing)} pictures missing: {missing[:5]}'
    for n in range(len(plan['deals'])):
        for name in (f'h{n}-010.png', f'd{n}-090.png'):
            assert np.asarray(Image.open(frames / name).convert('L')).std() > 12, name + ' looks empty'
    voice = Voice()
    scenes, spoken, count = timeline(plan, voice.say)
    if count / FPS > AIM:
        scenes, spoken, count = timeline(plan, lambda line, most=99.0: voice.say(line, most, BRISK))
    total = count / FPS
    assert total < LONGEST, f'{total:.1f} seconds is too long'
    look = Look(plan, frames)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'mix.wav'
        sf.write(wav, mix(plan, scenes, spoken, total), SR)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                               '-i', str(wav), '-vf', 'noise=alls=4:allf=t,format=yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000',
                               '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-maxrate', '6M', '-bufsize', '12M', '-c:a', 'aac', '-b:a', '192k',
                               '-movflags', '+faststart', '-shortest', str(out)], stdin=subprocess.PIPE)
        for s in scenes:
            for f in getattr(look, s['what'])(s):
                ff.stdin.write(f.tobytes())
        ff.stdin.close()
        assert ff.wait() == 0, 'video encoding failed'
    A.check(out, total)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(out), '-vf', f'fps={7 / total},scale=270:480,tile=7x1', '-frames:v', '1', str(out.with_suffix('.jpg'))], check=True)
    out.with_suffix('.json').write_text(json.dumps({**plan, 'spoken': [x[1] for x in spoken], 'seconds': total,
                                                    'scenes': [{k: v for k, v in s.items() if k != 'say'} for s in scenes]}, indent=2) + '\n')
    print('film with hook ready', out, round(total, 1), 's', out.stat().st_size, 'bytes')
