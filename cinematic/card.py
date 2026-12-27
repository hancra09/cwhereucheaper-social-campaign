"""The simple deal card for the 08:00 slot: the shop's own photo, the price and the facts on a clean card, with the same
voice as the film. It is made next to every deals film, so the slot always has something true to show.

python card.py plan.json photos_dir out.mp4
"""
import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

import assemble as A
import data_deal
import lines as words_for
import place_sounds

W, H, FPS = A.W, A.H, A.FPS
NAVY, INK, GOLD, RED, GREY, PAPER = (14, 40, 78), (16, 32, 58), (255, 194, 58), (206, 38, 44), (92, 104, 124), (255, 255, 255)


def backdrop():
    im = Image.new('RGB', (1, H))
    for y in range(H):
        k = y / H
        im.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip((24, 78, 140), (8, 22, 48))))
    im = im.resize((W, H))
    d = ImageDraw.Draw(im, 'RGBA')
    for k in range(-6, 14):          # quiet diagonal stripes
        d.polygon([(k * 180, 0), (k * 180 + 70, 0), (k * 180 - 730, H), (k * 180 - 800, H)], fill=(255, 255, 255, 7))
    return im


def fit(d, words, size, width, most=1, heavy=True):
    while True:
        f = A.font(size, heavy)
        rows = A.wrap(d, words, f, width)
        if size <= 24 or (len(rows) <= most and max(d.textlength(x, font=f) for x in rows) <= width):
            return f, rows, size
        size -= 2


def deal_card(deal, photo):
    """One white card: photo, name, shop, price, the usual price struck through, the saving, the total and when we checked."""
    w, h = 960, 1440
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 48, fill=PAPER)
    if photo and photo.exists():
        p = Image.open(photo).convert('RGBA')
        k = min(800 / p.width, 590 / p.height)
        p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS)
        im.alpha_composite(p, ((w - p.width) // 2, 52 + (604 - p.height) // 2))
        y = 682
    else:
        y = 330
    f, rows, size = fit(d, words_for.screen_name(deal['name']), 58, 840, 2)
    for x in rows:
        d.text((w / 2, y), x, font=f, fill=INK, anchor='ma')
        y += int(size * 1.14)
    d.text((w / 2, y + 6), 'at ' + deal['shop'], font=A.font(46), fill=(20, 96, 180), anchor='ma')
    y += 84
    f, _, size = fit(d, deal['price_label'], 190, 800)
    d.text((w / 2, y), deal['price_label'], font=f, fill=RED, anchor='ma')
    y += int(size * 1.12)
    usual = f"Usually {deal['usual']}"
    f = A.font(46, False)
    d.text((w / 2, y), usual, font=f, fill=GREY, anchor='ma')
    long, price = d.textlength(usual, font=f), d.textlength(deal['usual'], font=f)
    d.line((w / 2 + long / 2 - price - 4, y + 32, w / 2 + long / 2 + 4, y + 26), fill=RED, width=5)
    y += 74
    less = f"R{words_for.rand(deal['usual']) - words_for.rand(deal['price_label']):.2f}".replace('.00', '')
    f = A.font(50)
    b = d.textlength(f'Save {less}', font=f) / 2 + 44
    d.rounded_rectangle((w / 2 - b, y, w / 2 + b, y + 84), 42, fill=GOLD)
    d.text((w / 2, y + 42), f'Save {less}', font=f, fill=INK, anchor='mm')
    y += 104
    f, rows, size = fit(d, deal['total'], 34, 860, 2, False)
    for x in rows:
        d.text((w / 2, y), x, font=f, fill=INK, anchor='ma')
        y += int(size * 1.2)
    note = f"Our checks since {deal['since']} · {A.stamp(deal)}" + (f" · photo: {deal['shop']}" if photo and photo.exists() else '')
    f, _, _ = fit(d, note, 27, 880, 1, False)
    d.text((w / 2, h - 52), note, font=f, fill=GREY, anchor='ma')
    out = Image.new('RGBA', (W, H))
    shadow = Image.new('RGBA', (W, H))
    ImageDraw.Draw(shadow).rounded_rectangle((66, 292, 1014, 1746), 52, fill=(0, 0, 0, 150))
    out.alpha_composite(shadow.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H)))
    out.alpha_composite(im, (60, 262))
    return out


def data_card(deal):
    """The same white card for the data deal of the week: how much, from whom, the price and what comes with it."""
    w, h = 960, 1440
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 48, fill=PAPER)
    for i in range(5):                       # signal bars, drawn
        d.rounded_rectangle((w / 2 - 170 + i * 72, 300 - 46 * (i + 1), w / 2 - 118 + i * 72, 300), 14, fill=(20, 96, 180))
    f, _, size = fit(d, deal['amount'] + ' of data', 130, 840)
    d.text((w / 2, 350), deal['amount'] + ' of data', font=f, fill=INK, anchor='ma')
    d.text((w / 2, 510), 'from ' + deal['shop'], font=A.font(54), fill=(20, 96, 180), anchor='ma')
    f, _, size = fit(d, deal['price_label'], 250, 800)
    d.text((w / 2, 610), deal['price_label'], font=f, fill=RED, anchor='ma')
    facts, _ = data_deal.panel(deal, data_deal.day_stamp(deal))
    f, _, _ = fit(d, facts[0], 48, 800)
    b = d.textlength(facts[0], font=f) / 2 + 44
    d.rounded_rectangle((w / 2 - b, 930, w / 2 + b, 1014), 42, fill=GOLD)
    d.text((w / 2, 972), facts[0], font=f, fill=INK, anchor='mm')
    y = 1056
    for x in facts[1:]:
        f, rows, size = fit(d, x, 42, 860, 2, False)
        for r in rows:
            d.text((w / 2, y), r, font=f, fill=INK, anchor='ma')
            y += int(size * 1.3)
    d.text((w / 2, h - 60), 'Price ' + data_deal.day_stamp(deal), font=A.font(30, False), fill=GREY, anchor='ma')
    out = Image.new('RGBA', (W, H))
    shadow = Image.new('RGBA', (W, H))
    ImageDraw.Draw(shadow).rounded_rectangle((66, 292, 1014, 1746), 52, fill=(0, 0, 0, 150))
    out.alpha_composite(shadow.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(7)).resize((W, H)))
    out.alpha_composite(im, (60, 262))
    return out


def main():
    plan, photos, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    deals = plan['deals']
    day = dt.date.fromisoformat(plan['day'])
    base = backdrop()
    badge = A.logo(92)
    base.paste(badge, ((W - badge.width) // 2, 100), badge)
    first = 'Merry Christmas!' if plan.get('setting') == 'gifts' else "Today's price drop" if len(deals) == 1 else "Today's price drops"
    cover = base.copy()
    title = A.layer([(first, 116, True, PAPER, 2), (words_for.count_words(deals), 62, True, GOLD, 1)], 330)
    cover.paste(title, (0, 0), title)
    pics = [photos / f'{i}.png' for i in range(len(deals))]
    for i, p in enumerate(pics):             # all products together, so the first second already shows what is on offer
        y = 700 + i * 340
        d = ImageDraw.Draw(cover)
        d.rounded_rectangle((90, y, 990, y + 310), 40, fill=PAPER)
        if p.exists():
            q = Image.open(p).convert('RGBA')
            k = min(330 / q.width, 262 / q.height)
            q = q.resize((round(q.width * k), round(q.height * k)), Image.LANCZOS)
            cover.paste(q, (290 - q.width // 2, y + 155 - q.height // 2), q)
        elif deals[i].get('data'):
            d.text((290, y + 128), deals[i]['amount'], font=A.font(100), fill=INK, anchor='mm')
            d.text((290, y + 218), 'of data', font=A.font(40), fill=INK, anchor='mm')
        f, _, _ = fit(d, deals[i]['price_label'], 92, 430)
        d.text((720, y + 128), deals[i]['price_label'], font=f, fill=RED, anchor='mm')
        where = ('from ' if deals[i].get('data') else 'at ') + deals[i]['shop']
        f, _, _ = fit(d, where, 40, 430)
        d.text((720, y + 218), where, font=f, fill=INK, anchor='mm')
    cards = [data_card(x) if x.get('data') else deal_card(x, p) for x, p in zip(deals, pics)]
    end = A.layer([('Check before', 118, True, PAPER, 1), ('you buy.', 118, True, GOLD, 1), ('cwhereucheaper.co.za', 56, True, PAPER, 1),
                   (f'Prices checked before {day.day} {day:%b} and can change. AI voice.', 28, False, A.SOFT, 2)], 760)
    talk, said, starts, total = A.voice(plan)
    A.STARTS = starts
    place_sounds.STARTS = starts
    make = A.christmas if plan.get('setting') == 'gifts' else A.sound
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'mix.wav'
        sf.write(wav, make(len(deals), total, talk), A.SR)
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                               '-i', str(wav), '-vf', 'format=yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium',
                               '-maxrate', '8M', '-bufsize', '16M', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(out)], stdin=subprocess.PIPE)

        def show(under, card, i):
            k = A.ease(i / 9)
            if k > .999:
                k = 1
            f = under.copy()
            f.paste(card, (int((1 - k) * W), 0), card)
            return f
        for i in range(A.CLOSE):
            ff.stdin.write(cover.tobytes())
        for n, card in enumerate(cards):
            under = cover if n == 0 else done
            done = base.copy()
            done.paste(card, (0, 0), card)
            for i in range(starts[n + 1] - starts[n]):
                ff.stdin.write((show(under, card, i) if i < 12 else done).tobytes())
        dark = base.copy()
        dark.paste(end, (0, 0), end)
        for i in range(A.END):
            ff.stdin.write(Image.blend(done, dark, A.ease(i / 9)).tobytes())
        ff.stdin.close()
        assert ff.wait() == 0, 'video encoding failed'
    print('card ready', out, round(total, 1), 's', out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
