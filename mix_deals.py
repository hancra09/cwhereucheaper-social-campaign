"""08:00 'Today's deals' video: the day's top deal cards from /savings, one card per deal.

Drawn with Pillow (cards drawn once, then slid in), narrated with the same offline Kokoro voice.
No retailer photos are used; every card shows when its price was checked.
"""
import datetime as dt
import re
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 24000
ROOT = Path(__file__).parent
FONTS = ROOT / 'creative-assets' / 'fonts'
NAVY = (28, 43, 79)
GREEN = (41, 158, 92)
CORAL = (237, 107, 97)
YEL = (255, 214, 64)
CREAM = (252, 243, 225)
WHITE = (255, 255, 255)
GREY = (120, 128, 140)


def font(size, display=False, weight='Bold'):
    if display:
        return ImageFont.truetype(str(FONTS / 'Anton-Regular.ttf'), size)
    f = ImageFont.truetype(str(FONTS / 'Montserrat-Variable.ttf'), size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def wrap(draw, text, fnt, width, max_lines=3):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=fnt) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(',.') + '…'
    return lines


def gradient(c1, c2):
    a = np.linspace(0, 1, H)[:, None, None]
    img = (np.array(c1)[None, None, :] * (1 - a) + np.array(c2)[None, None, :] * a)
    img = np.broadcast_to(img, (H, W, 3)).astype(np.uint8)
    return Image.fromarray(img.copy())


def spoken_text(line):
    line = re.sub(r'\.co\.za\b', '', line)
    line = line.replace('&', 'and')
    return line


def narrate(lines, work):
    import onnxruntime as ort
    from kokoro_onnx import Kokoro
    from creative_engine import model_assets, spoken, VOICE
    assets = model_assets(); options = ort.SessionOptions(); options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(assets / 'kokoro-v1.0.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
    engine = Kokoro.from_session(session, str(assets / 'voices-v1.0.bin'))
    parts, starts, t = [], [], 0.4
    pad = np.zeros(int(SR * 0.4), dtype=np.float32); parts.append(pad)
    for line in lines:
        audio, rate = engine.create(spoken(spoken_text(line)), voice=VOICE, lang='en-us', speed=1.0)
        assert rate == SR
        starts.append(t)
        gap = np.zeros(int(SR * 0.35), dtype=np.float32)
        parts += [audio.astype(np.float32), gap]
        t += len(audio) / SR + 0.35
    audio = np.concatenate(parts + [np.zeros(int(SR * 1.2), dtype=np.float32)])
    audio *= 0.9 / max(1e-6, float(np.max(np.abs(audio))))
    with wave.open(str(work / 'deals-voice.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    return starts, len(audio) / SR


def card(deal, i, n, render_day):
    img = Image.new('RGBA', (920, 1100), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 919, 1099), 56, fill=WHITE)
    d.rounded_rectangle((0, 0, 919, 150), 56, fill=NAVY)
    d.rectangle((0, 100, 919, 150), fill=NAVY)
    d.text((60, 75), f'DEAL {i} OF {n}', font=font(46), fill=YEL, anchor='lm')
    d.text((860, 75), deal['shop'], font=font(42), fill=WHITE, anchor='rm')
    save = re.sub(r'\.00\b', '', deal['save'].replace('cheaper than usual', 'off the usual price'))
    sf = font(44)
    sw = d.textlength(save, font=sf)
    d.rounded_rectangle((60, 200, 60 + sw + 70, 290), 45, fill=GREEN)
    d.text((95, 245), save, font=sf, fill=WHITE, anchor='lm')
    nf = font(60)
    y = 340
    for line in wrap(d, deal['name'], nf, 800, 4):
        d.text((60, y), line, font=nf, fill=NAVY); y += 76
    py = max(y + 40, 680)
    d.text((60, py), re.sub(r'\.00$', '', deal['price']), font=font(170, display=True), fill=CORAL)
    if deal.get('usual'):
        uf = font(46, weight='Medium')
        usual = 'usually ' + re.sub(r'\.00$', '', deal['usual'])
        d.text((60, py + 230), usual, font=uf, fill=GREY)
        x0 = 60 + d.textlength('usually ', font=uf); x1 = 60 + d.textlength(usual, font=uf)
        d.line((x0, py + 258, x1, py + 258), fill=GREY, width=5)
    m = re.search(r'(\d{1,2}:\d\d)', deal.get('checked', ''))
    checked_label = f'Price checked {render_day.day} {render_day:%b}' + (f', {m.group(1)}' if m and 'today' in deal.get('checked', '').lower() else '')
    d.text((60, 1040), checked_label, font=font(34, weight='Medium'), fill=GREY, anchor='lm')
    return img


def render(deals, script, date_iso, work, destination):
    work = Path(work)
    starts, total = narrate(script, work)
    day = dt.date.fromisoformat(date_iso)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=2)))
    bg = gradient((252, 160, 110), (232, 92, 102))
    bgd = ImageDraw.Draw(bg)
    # title layer
    title = Image.new('RGBA', (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(title)
    td.rounded_rectangle((60, 80, 640, 170), 45, fill=WHITE)
    td.text((350, 125), 'CWhereUCheaper', font=font(46), fill=NAVY, anchor='mm')
    td.rounded_rectangle((700, 80, 1020, 170), 45, fill=NAVY)
    td.text((860, 125), f'{day.day} {day:%b}', font=font(46), fill=WHITE, anchor='mm')
    intro = Image.new('RGBA', (W, H), (0, 0, 0, 0)); idr = ImageDraw.Draw(intro)
    idr.text((W // 2, 700), "TODAY'S", font=font(200, display=True), fill=WHITE, anchor='mm')
    idr.text((W // 2, 930), 'TOP DEALS', font=font(200, display=True), fill=YEL, anchor='mm')
    idr.text((W // 2, 1120), f'{len(deals)} price drops, checked by us', font=font(52), fill=WHITE, anchor='mm')
    outro = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(outro)
    od.text((W // 2, 720), 'CHECK BEFORE', font=font(150, display=True), fill=WHITE, anchor='mm')
    od.text((W // 2, 900), 'YOU BUY', font=font(150, display=True), fill=YEL, anchor='mm')
    od.text((W // 2, 1080), 'cwhereucheaper.co.za/savings', font=font(50), fill=WHITE, anchor='mm')
    od.text((W // 2, 1170), "Follow for tomorrow's deals", font=font(46, weight='Medium'), fill=WHITE, anchor='mm')
    base = bg.convert('RGBA'); base.alpha_composite(title)
    cards = [card(dl, i + 1, len(deals), now.date()) for i, dl in enumerate(deals)]
    nframes = int(total * FPS)
    out = work / 'deals.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-i', str(work / 'deals-voice.wav'), '-c:v', 'libx264',
                          '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k',
                          '-ar', '48000', '-shortest', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    previews = []
    for f in range(nframes):
        t = f / FPS
        seg = max([k for k, s in enumerate(starts) if t >= s - 0.2] or [0])
        frame = base.copy()
        lt = t - (starts[seg] - 0.2)
        e = 1 - (1 - min(1.0, max(0.0, lt / 0.35))) ** 3
        if seg == 0:
            frame.alpha_composite(intro, (0, int((1 - e) * 80)))
        elif seg <= len(deals):
            c = cards[seg - 1]
            frame.alpha_composite(c, (80 + int((1 - e) * 900), 330))
            # progress dots
            fd = ImageDraw.Draw(frame)
            for k in range(len(deals)):
                x = W // 2 + (k - (len(deals) - 1) / 2) * 50
                r = 16 if k == seg - 1 else 10
                fd.ellipse((x - r, 1500 - r, x + r, 1500 + r), fill=YEL if k == seg - 1 else WHITE)
            fd.text((W // 2, 1600), 'More deals: cwhereucheaper.co.za/savings', font=font(40), fill=WHITE, anchor='mm')
        else:
            frame.alpha_composite(outro, (0, int((1 - e) * 80)))
        rgb = frame.convert('RGB')
        if f % int(FPS * 5) == 0 and len(previews) < 6:
            previews.append(rgb.resize((270, 480)))
        p.stdin.write(rgb.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError('Deals video encode failed')
    out.rename(destination)
    return {'renderer': 'mix-deals-v1', 'deal_count': len(deals), 'rendered_sast': now.isoformat(timespec='minutes')}
