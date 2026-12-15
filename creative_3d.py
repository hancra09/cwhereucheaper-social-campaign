"""3D video ads (creative renderer 3d-v1, owner 14 Dec 2026: "the new video style only going forward").

Replaces the photo-slideshow renderer. A three.js scene (creative3d/scene.html) is filled from the
slot's item and drawn frame by frame in headless Chromium, so every frame is exact however slow the
runner is. Narration comes from creative_engine.narrate (same offline Kokoro voice).

* Deal posts: real CWUC prices for the same product at two shops, the real product photo from
  Open Food Facts / Open Products Facts / Open Beauty Facts (CC BY-SA, credited on screen) with
  its background removed. No photo found means price cards only: never an invented pack.
* Other posts (story bank, January draw): the same 3D look with headline cards, no product photo.
* There is no slideshow fallback. If this render fails the slot is not posted.
"""
from __future__ import annotations

import base64
import time
import io
import json
import re
import shutil
import subprocess
import urllib.parse
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / 'creative3d'
RENDERER = '3d-v1'
FPS = 30
UA = 'CWhereUCheaper-campaign/1.0 (+https://www.cwhereucheaper.co.za)'
PHOTO_SITES = (
    ('https://world.openfoodfacts.org', 'Open Food Facts'),
    ('https://world.openproductsfacts.org', 'Open Products Facts'),
    ('https://world.openbeautyfacts.org', 'Open Beauty Facts'),
)
_SIZE = re.compile(r'(\d+(?:[.,]\d+)?)\s*(kg|g|gr|ml|l|lt)\b', re.I)


# ---------------------------------------------------------------- product photo
def _words(text):
    plain = text.lower().replace('ö', 'o').replace('é', 'e').replace('&', ' ')
    return {w for w in re.findall(r'[a-z0-9]+', plain) if len(w) > 1 and w not in {'the', 'and', 'with', 'for'}}


def _size(text):
    m = _SIZE.search(text or '')
    if not m:
        return None
    value, unit = float(m.group(1).replace(',', '.')), m.group(2).lower()
    return {'kg': value * 1000, 'g': value, 'gr': value, 'l': value * 1000, 'lt': value * 1000, 'ml': value}[unit]


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _known(name, fetch):
    """A barcode we already know for this product (creative3d/product-photos.json)."""
    want, size = _words(name), _size(name)
    try:
        known = json.loads((SCENE / 'product-photos.json').read_text())['products']
    except (OSError, ValueError, KeyError):
        return None
    for entry in known:
        if not set(entry['words']) <= want or (size and entry.get('size_g') and abs(size - entry['size_g']) > size * .06):
            continue
        own = ROOT / 'creative-assets' / 'products' / (entry['code'] + '.png')
        if own.is_file():
            return {'score': 1.0, 'code': entry['code'], 'name': name, 'own_file': str(own), 'credit': 'CWhereUCheaper',
                    'page': 'https://www.cwhereucheaper.co.za'}
        url = f"{entry['site']}/api/v2/product/{entry['code']}?fields=product_name,image_front_url"
        try:
            product = json.loads(fetch(url)).get('product') or {}
        except Exception:  # noqa: BLE001
            return None
        image = product.get('image_front_url') or ''
        if image.startswith('https://images.open'):
            return {'score': 1.0, 'code': entry['code'], 'name': product.get('product_name'),
                    'image': re.sub(r'\.\d+\.jpg$', '.full.jpg', image), 'credit': entry['credit'],
                    'page': f"{entry['site']}/product/{entry['code']}"}
    return None


def find_photo(name, *, fetch=_get):
    """Best matching open-database product for a CWUC product name, or None.

    A known barcode wins; otherwise the brand word and the size must match, and most of the
    name's words must appear."""
    want = _words(name)
    size = _size(name)
    if len(want) < 2:
        return None
    known = _known(name, fetch)
    if known:
        return known
    query = ' '.join(re.sub(r'\b\d+(?:[.,]\d+)?\s*(?:kg|g|gr|ml|l|lt)\b', ' ', name, flags=re.I).split())
    best = None
    for site, credit in PHOTO_SITES:
        url = (site + '/cgi/search.pl?' + urllib.parse.urlencode({
            'search_terms': query, 'search_simple': 1, 'action': 'process', 'json': 1, 'page_size': 24,
            'fields': 'code,product_name,brands,quantity,image_front_url'}))
        data = None
        for _attempt in range(2):  # the search sometimes answers 503 when busy
            try:
                data = json.loads(fetch(url))
                break
            except Exception:  # noqa: BLE001 - one site down must not stop the others
                data = None
        if not data:
            continue
        for p in data.get('products') or []:
            image = p.get('image_front_url') or ''
            if not image.startswith('https://images.open'):
                continue
            text = ' '.join(str(p.get(k) or '') for k in ('brands', 'product_name', 'quantity'))
            have = _words(text)
            brand = _words(str(p.get('brands') or ''))
            if not brand or not (brand & want):
                continue
            psize = _size(str(p.get('quantity') or '')) or _size(str(p.get('product_name') or ''))
            if size and (not psize or abs(psize - size) > size * 0.06):
                continue
            score = len(want & have) / len(want)
            if score >= 0.6 and (best is None or score > best['score']):
                best = {'score': round(score, 2), 'code': p.get('code'), 'name': p.get('product_name'),
                        'image': re.sub(r'\.\d+\.jpg$', '.full.jpg', image), 'credit': credit,
                        'page': f"{site}/product/{p.get('code')}"}
        if best and best['score'] >= 0.85:
            break
    return best


def cut_out(raw, destination):
    """Remove the background (rembg, open-source). Returns width/height ratio, or None if unusable."""
    from PIL import Image
    try:
        from rembg import new_session, remove
    except ImportError:
        return None
    image = Image.open(io.BytesIO(raw)).convert('RGB')
    image.thumbnail((1400, 1400))
    cut = remove(image, session=new_session('isnet-general-use'))
    alpha = cut.getchannel('A')
    box = alpha.point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return None
    cut = cut.crop(box)
    a = cut.getchannel('A')
    coverage = sum(1 for v in a.getdata() if v > 128) / (a.width * a.height)
    ratio = cut.width / cut.height
    # A product fills most of its own box; a sliver or a whole scene means the cut-out failed.
    if coverage < 0.45 or not 0.25 <= ratio <= 1.6:
        return None
    scale = 1100 / cut.height
    cut = cut.resize((max(1, round(cut.width * scale)), 1100), Image.LANCZOS)
    cut.save(destination)
    return round(cut.width / cut.height, 4)


def product_photo(name, work):
    try:
        match = find_photo(name)
        if not match:
            return None
        if match.get('own_file'):
            from PIL import Image
            own = Image.open(match['own_file']).convert('RGBA')
            own.save(work / 'product.png')
            return {**match, 'ratio': round(own.width / own.height, 4), 'file': 'product.png'}
        ratio = cut_out(_get(match['image'], timeout=40), work / 'product.png')
        if not ratio:
            return None
        return {**match, 'ratio': ratio, 'file': 'product.png'}
    except Exception as error:  # noqa: BLE001 - no photo is fine; a made-up pack is not
        print('::warning::Product photo skipped: ' + type(error).__name__, flush=True)
        return None


# ---------------------------------------------------------------- spec
def _money(text):
    m = re.search(r'R\s?(\d[\d ,]*(?:\.\d{2})?)', str(text or ''))
    return 'R' + m.group(1).replace(' ', '').replace(',', '') if m else ''


def _fmt(value):
    return f'R{float(value):,.2f}'


def _parts(x):
    """'R440.00 + R80.00 delivery' / 'R383.00 + free delivery' (owner 15 Dec 2026, evening)."""
    if x.get('total') is None:
        return ''
    fee = round(float(x['total']) - float(x['price']), 2)
    short = lambda v: _fmt(v).replace('.00', '')
    return f"{short(x['price'])} + free delivery" if fee < 0.005 else f"{short(x['price'])} + {short(fee)} delivery"


def _short(name, limit=34):
    name = ' '.join(str(name).split())
    if len(name) <= limit:
        return name
    size = _SIZE.search(name)
    words = []
    for w in name.split():
        if len(' '.join(words + [w])) > limit - (len(size.group(0)) + 1 if size else 0):
            break
        words.append(w)
    head = ' '.join(words)
    return f'{head} {size.group(0)}' if size and size.group(0) not in head else head


def _date(found, checked):
    try:
        from deals import absolute
        return 'checked ' + absolute(checked, found)
    except Exception:  # noqa: BLE001
        return 'checked recently'


def build_spec(cfg, narration, photo):
    cuts = narration['cuts']
    beats = [[round(cuts[i], 3), round(cuts[i + 1], 3)] for i in range(len(cuts) - 1)]
    if len(beats) != 5:
        raise ValueError('3D video needs exactly five beats')
    lines = [line for _, line in cfg['beats']]
    heads = [head for head, _ in cfg['beats']]
    duration = round(cuts[-1] + 0.5, 3)
    legal = ['AI voice. Not sponsored by any shop or brand.']
    if cfg.get('synthetic_test'):
        legal.insert(0, 'TEST: simulated viewer request, not a real viewer.')
    deal = cfg.get('deal')
    if deal and deal.get('dear', {}).get('shop') not in (None, 'usual price'):
        cheap, dear = deal['cheap'], deal['dear']
        name = cheap.get('name') or deal.get('query')
        short = _short(name)
        gap = float(deal['gap'])
        spec = {
            'kind': 'deal',
            'product': {'name': name, 'short': short, 'photo': photo and photo['file'], 'ratio': photo and photo['ratio']},
            # Owner 15 Dec 2026: the shown prices are price + each shop's delivery fee.
            'dear': {'shop': dear['shop'], 'price': _fmt(dear.get('total') or dear['price']), 'parts': _parts(dear), 'when': _date(deal['found_sast'], dear.get('checked', ''))},
            'cheap': {'shop': cheap['shop'], 'price': _fmt(cheap.get('total') or cheap['price']), 'parts': _parts(cheap), 'when': _date(deal['found_sast'], cheap.get('checked', ''))},
            'flip': {'top': 'CHEAPEST', 'shop': cheap['shop'], 'price': _fmt(cheap.get('total') or cheap['price']), 'line': 'save ' + _fmt(gap), 'small': 'delivery included'},
            'hook': [['SAME ITEM.', 'white'], ['DIFFERENT PRICE.', 'sun']],
            'reveal': [[f'R{round(gap)} CHEAPER', 'sun'], ['with delivery', 'white']],
            'rows': [[cheap['shop'], _fmt(cheap.get('total') or cheap['price']), 'Cheapest', _parts(cheap)], [dear['shop'], _fmt(dear.get('total') or dear['price']), '', _parts(dear)]],
            'query': (cfg.get('site_query') or deal.get('query') or short).lower()[:28],
        }
        when = ' and '.join(dict.fromkeys(x.replace('checked ', '') for x in (spec['dear']['when'], spec['cheap']['when'])))
        legal.insert(0, f"Prices incl. each shop's standard delivery: CWhereUCheaper checks, {when}. Prices change; confirm at the shop.")
    else:
        tags = cfg.get('tags') or ()
        example = bool(cfg.get('is_example'))
        def shop(name):
            name = str(name).strip()
            if name.lower() in ('usually', 'was'):
                return 'Usual price'
            if name == name.upper() or name == name.lower():  # "HIRSCH'S" -> "Hirsch's", "usually" -> "Usually"
                name = ' '.join(w[:1].upper() + w[1:].lower() for w in name.split())
            return name
        special = any(str(t[0]).strip().lower() in ('usually', 'usual price', 'was') for t in tags)
        def card(i, head, line):
            if i < len(tags):
                return {'shop': shop(tags[i][0])[:22], 'price': str(tags[i][1]), 'when': 'example price' if example else ''}
            return {'shop': head.title()[:22], 'price': _money(line), 'when': ''}
        first, second = card(0, heads[1], lines[1]), card(1, heads[2], lines[2])
        spec = {
            'kind': 'promo',
            'product': {'name': '', 'short': (_short(cfg['site_query']).strip(' -–:,') if (cfg.get('site_query') or '').strip() else cfg.get('title', '')[:34]),
                        'photo': None, 'ratio': None},
            'dear': first, 'cheap': second,
            'flip': {'top': heads[2][:20], 'shop': '', 'price': second['price'] or '', 'line': '', 'small': ''},
            'hook': [[heads[0], 'white']],
            'reveal': [[heads[2], 'sun']],
            'rows': [[shop(t[0])[:16], str(t[1]), ('Now' if special else 'Cheapest') if i == len(tags[:2]) - 1 else '']
                     for i, t in enumerate(tags[:2])],
            'query': (cfg.get('site_query') or 'cheapest price')[:28],
            'titles': heads[:3],
        }
        if example:
            legal.insert(0, 'Illustrative example prices. Real prices change daily; search them free.')
        if cfg.get('giveaway'):
            legal.insert(0, 'January Pro draw: free entry, rules at cwhereucheaper.co.za/pro/january-draw')
    if photo and photo.get('credit') != 'CWhereUCheaper':
        legal.append(f"Product photo: {photo['credit']} contributors, CC BY-SA ({photo['page'].split('//')[1]})")
    end_head = heads[4]
    spec.update({
        'beats': beats, 'duration': duration, 'captions': lines, 'legal': legal[:3], 'seed': sum(map(ord, cfg.get('title', 'x'))) % 1000,
        'end': [['Search free.', 'white'], ['Link in bio.', 'sun']] if not cfg.get('giveaway') else [[end_head.title(), 'white'], ['Link in bio.', 'sun']],
    })
    # Paid ads (owner 15 Dec 2026): their own end card and price note; the ad's button replaces "link in bio".
    if cfg.get('end_card'):
        spec['end'] = [list(row) for row in cfg['end_card']]
    if cfg.get('legal_note'):
        spec['legal'] = [cfg['legal_note']] + [line for line in spec['legal'] if 'Illustrative' not in line][:2]
    return spec


# ---------------------------------------------------------------- sound
def _sound(narration_wav, spec, destination):
    import numpy as np
    with wave.open(str(narration_wav)) as w:
        rate = w.getframerate()
        voice = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32767
        if w.getnchannels() > 1:
            voice = voice.reshape(-1, w.getnchannels()).mean(1)
    total = int(rate * spec['duration'])
    mix = np.zeros(total)
    mix[:min(total, len(voice))] += voice[:total]
    rng = np.random.default_rng(spec['seed'])

    def place(sig, t, gain):
        i = int(t * rate); j = min(total, i + len(sig))
        if i < total:
            mix[i:j] += sig[:j - i] * gain

    def whoosh(length=.5):
        m = int(length * rate); x = rng.standard_normal(m)
        y = np.convolve(x, np.ones(12) / 12, 'same') * np.sin(np.linspace(0, np.pi, m)) ** 2
        return y / np.abs(y).max()

    def ping(f, length=.6):
        t = np.arange(int(length * rate)) / rate
        return np.sin(2 * np.pi * f * t) * np.exp(-t * 7)

    def kick():
        t = np.arange(int(.25 * rate)) / rate
        return np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 18) + 45) / rate) * np.exp(-t * 14)

    b = spec['beats']
    for t in (b[1][0], (b[1][0] + b[1][1]) / 2, b[3][0]):
        place(whoosh(), t, .22)
    for k, t in enumerate(np.arange(b[2][0] + .1, b[2][0] + 1.3, .09)):
        place(ping(2400 + (k * 397) % 900), t, .09)
    for t in np.arange(b[3][0] + .3, b[3][0] + 1.4, .08):
        place(ping(5200, .04), t, .05)
    for t in np.arange(0, b[4][0], .5):
        place(kick(), t, .08)
    place(ping(880, 1.2) + ping(1320, 1.2), b[4][0], .12)
    mix /= max(1.0, np.abs(mix).max() / .95)
    with wave.open(str(destination), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- render
def render(cfg, narration, work, destination):
    work = Path(work)
    scene = work / 'scene3d'
    if scene.exists():
        shutil.rmtree(scene)
    shutil.copytree(SCENE, scene)
    photo = None
    deal = cfg.get('deal')
    if deal and deal.get('dear', {}).get('shop') not in (None, 'usual price'):
        photo = product_photo(deal['cheap'].get('name') or deal.get('query', ''), scene)
    spec = build_spec(cfg, narration, photo)
    (scene / 'spec.js').write_text('window.SPEC = ' + json.dumps(spec) + ';\n')
    _sound(work / 'narration.wav', spec, work / 'mix.wav')
    ff = shutil.which('ffmpeg')
    cmd = [ff, '-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', str(FPS), '-i', '-',
           '-i', str(work / 'mix.wav'), '-map', '0:v', '-map', '1:a:0', '-c:v', 'libx264', '-preset', 'veryfast',
           '-crf', '20', '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-c:a', 'aac', '-b:a', '160k',
           '-ar', '48000', '-t', str(spec['duration']), '-movflags', '+faststart', str(destination)]
    frames = round(spec['duration'] * FPS)
    previews = {round(((a + b) / 2) * FPS) for a, b in spec['beats']}
    for old in work.glob('preview-*.jpg'):
        old.unlink()
    from playwright.sync_api import sync_playwright
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                                              '--allow-file-access-from-files', '--disable-web-security'])
            page = browser.new_page(viewport={'width': 1080, 'height': 1920})
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto((scene / 'scene.html').as_uri())
            page.evaluate('window.ready')
            started = time.monotonic()
            for i in range(frames):
                if i and i % 150 == 0:
                    print(f'3D frames {i}/{frames} in {time.monotonic() - started:.0f}s', flush=True)
                data = base64.b64decode(page.evaluate(f'renderAt({i / FPS})').split(',', 1)[1])
                if i in previews:
                    (work / f'preview-{i:04d}.jpg').write_bytes(data)
                proc.stdin.write(data)
            browser.close()
            if errors:
                raise RuntimeError('3D scene error: ' + errors[0][:200])
    finally:
        proc.stdin.close()
    if proc.wait():
        raise RuntimeError('3D video encoding failed')
    return {'renderer': RENDERER, 'kind': spec['kind'], 'duration_with_end': spec['duration'],
            'product_photo': ({k: photo[k] for k in ('code', 'name', 'credit', 'page', 'score')} if photo else None),
            'legal_lines': spec['legal']}
