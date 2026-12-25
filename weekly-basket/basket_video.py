"""Weekly basket video: Susie + same 10 items at Amazon, Makro and Takealot."""
import subprocess, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO = Path('/home/user/cwhereucheaper-social-campaign')
sys.path.insert(0, str(REPO))
from mix_deals import font, gradient, W, H, FPS, SR, NAVY, GREEN, CORAL, YEL, WHITE, GREY  # noqa
from creative_engine import spoken, model_assets  # noqa

WORK = Path('/tmp/bv'); WORK.mkdir(exist_ok=True)
OUT = Path(sys.argv[1])
LIB = REPO / 'mix-library'

ITEMS = [  # name, amazon, makro, takealot
    ('Baby Soft 2-ply toilet paper 18 rolls', 139, 149.95, 139),
    ('Nescafé Ricoffy 400g', 104.95, 104.95, 109),
    ('Nescafé Classic Crema 200g', 119.95, 119.95, 139),
    ('Black Cat Crunchy Peanut Butter 800g', 84.95, 84.95, 95),
    ('Sunlight dishwashing refill 750ml', 27.95, 27.95, 32),
    ('Jik Lemon bleach 1.5L', 34.99, 46.95, 47),
    ('Dettol Antiseptic Liquid 750ml', 89.45, 89.45, 105),
    ('Colgate Maximum Cavity 2x100ml', 46.95, 46.95, 50),
    ('Aquafresh Kids Big Teeth 50ml', 26.39, 31.95, 35),
    ('Nivea Men Cool Kick roll-on 50ml', 33, 34.95, 33),
]
SHOPS = ['Amazon', 'Makro', 'Takealot']
tot = [round(sum(i[k] for i in ITEMS), 2) for k in (1, 2, 3)]
assert tot == [707.58, 738.0, 784.0], tot
DELIV = [0, 0, 0]  # Amazon free over R500, Makro over R650, Takealot over R750
final = [round(t + d, 2) for t, d in zip(tot, DELIV)]
DIFF = round(max(final) - min(final), 2)
CHECKED = 'Prices checked 24-25 Dec 2026'

def r(v):
    return f'R{v:,.2f}'.replace('.00', '')

# (voice, text, scene)
SCRIPT = [
    ('bf_emma', "Christmas is over, and Susie needs ten everyday basics.", 'worried'),
    ('af_heart', 'Same ten things. But which shop is cheapest?', 'phone'),
    ('bf_emma', 'We checked the same brand and size at Amazon, Makro and Takealot.', 'list1'),
    ('bf_emma', 'Coffee, toilet paper, toothpaste, bleach and more.', 'list2'),
    ('bf_emma', f'Amazon: {r(final[0])}, with free delivery.', 'tot0'),
    ('bf_emma', f'Makro: {r(final[1])}, also free delivery.', 'tot1'),
    ('bf_emma', f'Takealot: {r(final[2])}. Free delivery there too.', 'tot2'),
    ('af_heart', f'{r(DIFF)} difference, for the exact same basket!', 'happy'),
    ('bf_emma', 'Same items. Different shop. Check before you buy, at C where U cheaper dot co dot za.', 'end'),
]

def narrate():
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    a = model_assets(); o = ort.SessionOptions(); o.intra_op_num_threads = 2
    eng = Kokoro.from_session(ort.InferenceSession(str(a / 'kokoro-v1.0.onnx'), sess_options=o,
                                                   providers=['CPUExecutionProvider']), str(a / 'voices-v1.0.bin'))
    parts = [np.zeros(int(SR * .4), np.float32)]; starts = []; t = .4
    for voice, text, _ in SCRIPT:
        lang = 'en-gb' if voice.startswith('b') else 'en-us'
        audio, rate = eng.create(spoken(text), voice=voice, lang=lang, speed=1.0)
        assert rate == SR
        starts.append(t); gap = np.zeros(int(SR * .35), np.float32)
        parts += [audio.astype(np.float32), gap]; t += len(audio) / SR + .35
    audio = np.concatenate(parts + [np.zeros(int(SR * 1.5), np.float32)])
    audio *= .9 / max(1e-6, float(np.abs(audio).max()))
    with wave.open(str(WORK / 'voice.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    return starts, len(audio) / SR

def susie_frame(ep, t, top=300):
    p = WORK / f'susie-{ep}-{t}.png'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(LIB / f'susie-ep{ep:02d}.mp4'),
                    '-frames:v', '1', str(p)], check=True)
    im = Image.open(p).convert('RGB').resize((W, H))
    # cover the original badges and caption with our own bands (blurred copy of the background)
    a = np.array(im)
    edge = a[:, 8:9].copy()          # plain background colour of each row
    a[0:top] = edge[0:top]           # top badges / story pill
    a[1340:] = edge[1340:]           # old caption
    if ep == 1 and t == 8:           # leftover thought bubble (air fryer, 'Mom')
        a[top:606, 592:] = edge[top:606]
        part = a[top:606, 540:592]; e = np.broadcast_to(edge[top:606], part.shape)
        bright = part.min(axis=2).astype(int) > e.min(axis=2).astype(int) + 8
        part[bright] = e[bright]
    im = Image.fromarray(a)
    return im.convert('RGBA')

def header(d):
    d.rounded_rectangle((60, 60, 600, 150), 45, fill=WHITE)
    d.text((330, 105), 'Susie the Shopper', font=font(44), fill=NAVY, anchor='mm')
    d.rounded_rectangle((640, 60, 1020, 150), 45, fill=NAVY)
    d.text((830, 105), 'WEEKLY BASKET', font=font(40), fill=WHITE, anchor='mm')

def caption(img, text, speaker=None):
    d = ImageDraw.Draw(img); f = font(58)
    from mix_deals import wrap
    lines = wrap(d, text, f, 920, 3)
    y = 1470 - (len(lines) - 1) * 36
    if speaker:
        tw = d.textlength(speaker, font=font(34)) + 50
        d.rounded_rectangle((W / 2 - tw / 2, y - 95, W / 2 + tw / 2, y - 40), 28, fill=CORAL)
        d.text((W / 2, y - 67), speaker, font=font(34), fill=WHITE, anchor='mm')
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=WHITE, anchor='mm', stroke_width=5, stroke_fill=(30, 30, 40)); y += 72

def list_card(rows, first):
    img = Image.new('RGBA', (980, 1180), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 979, 1179), 50, fill=WHITE)
    d.rounded_rectangle((0, 0, 979, 140), 50, fill=NAVY); d.rectangle((0, 90, 979, 140), fill=NAVY)
    d.text((40, 70), f'ITEMS {first}-{first + len(rows) - 1} OF 10', font=font(42), fill=YEL, anchor='lm')
    xs = [583, 734, 885]
    for x, s in zip(xs, SHOPS):
        d.text((x, 190), s, font=font(32), fill=GREY, anchor='mm')
    y = 250
    for name, *p in rows:
        from mix_deals import wrap
        ls = wrap(d, name, font(38), 470, 2)
        for k, ln in enumerate(ls):
            d.text((40, y + 20 + k * 46), ln, font=font(38), fill=NAVY, anchor='lm')
        lo = min(p)
        for x, v in zip(xs, p):
            if v == lo:
                d.rounded_rectangle((x - 70, y - 8, x + 70, y + 48), 26, fill=GREEN)
            d.text((x, y + 20), r(v), font=font(34 if v < 100 or v == int(v) else 30), fill=WHITE if v == lo else NAVY, anchor='mm')
        y += 180
        d.line((40, y - 45, 940, y - 45), fill=(230, 230, 235), width=3)
    d.text((40, 1135), 'Green = cheapest  ·  ' + CHECKED, font=font(30, weight='Medium'), fill=GREY, anchor='lm')
    return img

def totals_card(show):
    img = Image.new('RGBA', (980, 1180), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 979, 1179), 50, fill=WHITE)
    d.text((490, 90), 'SAME 10 ITEMS', font=font(120, display=True), fill=NAVY, anchor='mm')
    lo = min(final)
    for k in range(show + 1):
        y = 230 + k * 300
        best = final[k] == lo
        d.rounded_rectangle((40, y, 940, y + 260), 40, fill=(232, 247, 238) if best else (246, 246, 249))
        d.text((80, y + 70), SHOPS[k], font=font(56), fill=NAVY, anchor='lm')
        sub = f'{r(tot[k])} + {r(DELIV[k])} delivery' if DELIV[k] else 'free delivery'
        d.text((80, y + 160), sub, font=font(38, weight='Medium'), fill=GREY, anchor='lm')
        d.text((900, y + 130), r(final[k]), font=font(120, display=True), fill=GREEN if best else CORAL, anchor='rm')
    d.text((40, 1135), CHECKED + '  ·  standard delivery', font=font(30, weight='Medium'), fill=GREY, anchor='lm')
    return img

def main():
    starts, total = narrate()
    worried = susie_frame(1, 15, 360); phone = susie_frame(1, 8, 240); happy = susie_frame(7, 20)
    for im in (worried, phone, happy):
        header(ImageDraw.Draw(im))
    worried_c = worried.copy(); caption(worried_c, SCRIPT[0][1])
    phone_c = phone.copy(); caption(phone_c, SCRIPT[1][1], 'SUSIE')
    happy_c = happy.copy(); caption(happy_c, SCRIPT[7][1], 'SUSIE')
    bg = gradient((252, 160, 110), (232, 92, 102)).convert('RGBA'); header(ImageDraw.Draw(bg))
    l1, l2 = list_card(ITEMS[:5], 1), list_card(ITEMS[5:], 6)
    tots = [totals_card(k) for k in range(3)]
    end = bg.copy(); ed = ImageDraw.Draw(end)
    ed.text((W // 2, 650), 'SAME ITEMS.', font=font(150, display=True), fill=WHITE, anchor='mm')
    ed.text((W // 2, 830), 'DIFFERENT SHOP.', font=font(150, display=True), fill=YEL, anchor='mm')
    ed.text((W // 2, 1010), 'Check before you buy', font=font(60), fill=WHITE, anchor='mm')
    ed.rounded_rectangle((140, 1110, 940, 1220), 55, fill=WHITE)
    ed.text((W // 2, 1165), 'cwhereucheaper.co.za', font=font(56), fill=NAVY, anchor='mm')
    ed.text((W // 2, 1330), CHECKED, font=font(40, weight='Medium'), fill=WHITE, anchor='mm')
    scenes = {'worried': worried_c, 'phone': phone_c, 'happy': happy_c, 'end': end}
    out = WORK / 'basket.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                          '-i', '-', '-i', str(WORK / 'voice.wav'), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                          '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000',
                          '-shortest', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    cache = {}
    for f in range(int(total * FPS)):
        t = f / FPS
        seg = max([k for k, s in enumerate(starts) if t >= s - .2] or [0])
        name = SCRIPT[seg][2]
        e = 1 - (1 - min(1., max(0., (t - starts[seg] + .2) / .35))) ** 3
        step = round(e * 10)
        key = (name, step)
        if key not in cache:
            if name in scenes:
                fr = scenes[name]
                if step < 10:
                    fr = Image.blend(scenes[SCRIPT[seg - 1][2]] if seg and SCRIPT[seg - 1][2] in scenes else fr, fr, e) if seg else fr
            else:
                fr = bg.copy()
                card = {'list1': l1, 'list2': l2, 'tot0': tots[0], 'tot1': tots[1], 'tot2': tots[2]}[name]
                same = name.startswith('tot') and name != 'tot0'
                x = 50 if same else 50 + int((1 - e) * 1000)
                fr.alpha_composite(card, (x, 260))
            cache = {key: fr.convert('RGB').tobytes()} if len(cache) > 40 else {**cache, key: fr.convert('RGB').tobytes()}
        p.stdin.write(cache[key])
    p.stdin.close()
    assert p.wait() == 0
    out.rename(OUT)
    print('done', total, OUT)

if __name__ == '__main__':
    main()
