"""Daily mix (owner, 17 Dec 2026), from 19 Dec 2026:

  08:00  Today's deals: the day's top deal cards from /savings in one video (rendered here).
  12:30  Susie the Shopper: one episode a day (made in advance, kept in the mix-library release).
  18:30  No. 21 Paper Lane and The Drop Club on alternate evenings (videos in the mix-library release).

The 15:00 Drop Club posts stop from the same date (their videos now go out at 18:30).
"""
import datetime as dt
import functools
import hashlib
import html
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

import post_tags
from cinematic import tiktok
from cinematic.kinds import battery_unsaid, easily_misread, never_posted, thing, whole_prices

ROOT = Path(__file__).parent
MIX_FROM = dt.date(2026, 12, 19)
POLICY = 'daily-mix-20261217'
LIBRARY_DIR = ROOT / 'mix-library'   # videos made in advance, kept in this repository
REPO = os.environ.get('GITHUB_REPOSITORY', 'local/video-maker')      # the page this runs on
ORIGIN = 'https://www.cwhereucheaper.co.za'
EARLY_LEAD_HOURS = 19     # posts exist by mid-afternoon, so the cinematic film can go in (film_swap.py)
EARLY_LEAD_BY_DAY = {dt.date(2026, 12, 25): 43}   # Christmas Day is ready by the afternoon of 23 Dec
DEALS_COUNT = 5
LIBRARY_KINDS = ('susie', 'dropclub', 'paperlane')


@functools.lru_cache(maxsize=1)
def _names_in_repository():
    done = subprocess.run(['git', 'ls-files', LIBRARY_DIR.name], cwd=ROOT, capture_output=True, text=True, timeout=30)
    return frozenset(Path(line).name for line in done.stdout.splitlines())


def in_library(name):
    """True for a video we keep, also when this run has not downloaded it."""
    return (LIBRARY_DIR / name).is_file() or name in _names_in_repository()


def library_file(name, tries=3, seconds=120):
    """The video itself. A run on GitHub starts without the 1.5 GB library and fetches only the video it needs."""
    path = LIBRARY_DIR / name
    for attempt in range(1, tries + 1):
        if path.is_file():
            break
        try:
            data = subprocess.run(['git', 'cat-file', 'blob', f'HEAD:{LIBRARY_DIR.name}/{name}'], cwd=ROOT, check=True,
                                  capture_output=True, timeout=seconds).stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            print(f'library: {name}: try {attempt} of {tries} failed ({type(error).__name__})', flush=True)
            continue
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        print(f'library: fetched {name} ({len(data) / 1e6:.0f} MB)', flush=True)
    return path


def library():
    return json.loads((ROOT / 'mix-library.json').read_text())


def kind_for(day, slot):
    if slot == 'early':
        return 'deals'
    if slot == 'am':
        return 'susie'
    # Owner: alternate evenings. 19 Dec already has the 15:00 Drop Club flask post, so Paper Lane first.
    return 'paperlane' if (day - MIX_FROM).days % 2 == 0 else 'dropclub'


SHIPS = dt.date(2027, 1, 31)        # the shop's own "Expected to ship" date (owner, 28 Dec 2026); change the two together


def ships(day):
    """The date a Drop Club page shows on that day: never closer than 14 days, as in the shop."""
    date = max(SHIPS, day + dt.timedelta(days=14))
    return f'{date.day} {date:%B %Y}'


SCHOOLS_OPEN = dt.date(2027, 1, 13)


def words_for(entry, day):
    """The caption, with the shop page's own line about schools opening for as long as that day is still ahead."""
    line = entry.get('before_school') if day <= SCHOOLS_OPEN else None
    return entry['caption'] + (' ' + line if line else '')


def mix_item(day, slot, version):
    assert day >= MIX_FROM
    kind = kind_for(day, slot)
    idx = (day - MIX_FROM).days
    base = {'creative_version': version, 'creative_policy': POLICY, 'mix_kind': kind,
            'date': day.isoformat(), 'slot': slot}
    if kind == 'deals':
        label = f'{day.day} {day:%b}'
        return {**base, 'title': f"Today's top price drops in South Africa ({label})",
                'caption': 'The biggest price drops we found across South African online shops.',
                'asset': 'deals-' + day.isoformat(), 'beats': [('DEALS', 'deals-' + day.isoformat())],
                'script': 'deals ' + day.isoformat(), 'landing': '/savings',
                'hashtags': '#Deals #Specials #SouthAfrica #CWhereUCheaper', **post_tags.for_deals([])}
    lib = library()
    if kind == 'susie':
        ep = idx + 1
        entry = next((e for e in lib['susie'] if e['ep'] == ep), None)
        if not entry or not in_library(entry['asset']):
            return {**base, 'title': f'Susie the Shopper episode {ep}', 'mix_hold': f'Susie episode {ep} is not made yet'}
    else:
        rows = lib[kind]
        entry = rows[(idx // 2) % len(rows)]
    # One date can have its own version of the film (owner, 23 Dec 2026: new openings). Repeats keep the library film.
    special = lib.get('one_day_films', {}).get(f'{day.isoformat()} {slot}')
    if special and special['instead_of'] == entry['asset'] and in_library(special['asset']):
        entry = {**entry, 'asset': special['asset']}
    if not in_library(entry['asset']):
        return {**base, 'title': entry['title'], 'mix_hold': entry['asset'] + ' is not in mix-library yet'}
    return {**base, 'title': entry['title'], 'caption': words_for(entry, day), 'asset': entry['asset'],
            'beats': [(kind.upper(), entry['asset'])], 'script': kind + ' ' + entry['asset'],
            'landing': entry['landing'], 'search': entry['search'], 'hashtags': entry['hashtags'],
            'tags': entry.get('tags', {}), 'question': entry.get('question', ''),
            'disclosure': entry.get('disclosure', '').replace('{ships}', ships(day))}


# Owner, 27 Dec 2026: Facebook and TikTok captions ask people to follow. Every Susie caption already does, in its own words.
FOLLOW = 'Follow us for new deals every morning.'
FOLLOW_FROM = '20261227-pm'


def caption(item, service, tag):
    kind = item['mix_kind']
    disclosure = item.get('disclosure') or {
        'deals': 'Prices checked shortly before posting and can change. AI voice.',
        'susie': 'Susie is a cartoon character; the story is illustrative. AI voices.',
    }.get(kind, 'AI narration.')
    # Each channel has its own hashtags (owner, 24 Dec 2026). Posts without them keep the older shared set.
    own = (item.get('tags') or {}).get(service)
    hashtags = post_tags.test_tags(service, tag, item) or post_tags.five(own or item['hashtags'], item, tag)
    words = item['caption'] + ('\n' + item['question'] if own and item.get('question') else '')      # one easy question for the comments
    if service in ('facebook', 'tiktok') and kind != 'susie' and tag >= FOLLOW_FROM:
        words += '\n' + FOLLOW
    if service == 'tiktok':
        return f"{item['search']}\n{item['title']}\n\n{words}\nLink in bio.\n{disclosure} {hashtags} (ref {tag})"
    # No #fragment: the slot tag must end the link (audits match 'utm_content=<tag>' at a word end).
    path = item['landing'].partition('#')[0]
    sep = '&' if '?' in path else '?'
    link = f"{ORIGIN}{path}{sep}utm_source={service}&utm_medium=organic_social&utm_campaign=daily_{kind}&utm_content={tag}"
    first = f"{item['search']}\n" if service == 'instagram' and own else ''     # the words people search for
    return f"{first}{item['title']}\n\n{words}\n{link}\n{disclosure} {hashtags}"


# ------------------------------------------------------------------ deals from /savings
def parse_deals(page):
    page, deals = whole_prices(page), []
    for block in re.findall(r'<article class="h3-deal">(.*?)</article>', page, re.S):
        def grab(pattern):
            m = re.search(pattern, block, re.S)
            return html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip() if m else ''
        name = grab(r'<h3>(.*?)</h3>')
        price = grab(r'<span class="pr"><strong>(.*?)</strong>')
        spans = re.findall(r'<span class="pr"><strong>.*?</strong>(.*?)</span></span>', block, re.S)
        parts = [html.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.split(r'</span>', spans[0])] if spans else []
        shop = next((p[3:] for p in parts if p.startswith('at ')), '')
        usual = next((p[8:] for p in parts if p.startswith('usually ')), '')
        save = grab(r'<span class="save">(.*?)</span>')
        checked = grab(r'<small>(.*?)</small>')
        if not usual:       # layout since Dec 2026: 'x% below its usual price of R45 in our checks'
            proof = re.search(r'(?:below its usual price of|it was usually) (R[\d ,]+(?:\.\d\d)?) in our checks', grab(r'<p>(.*?)</p>'))
            if not proof or re.search(r'cheaper at ', block):
                continue
            usual = proof.group(1).strip()
            amount = lambda label: float(re.sub(r'[R ,]', '', label))
            save = f'R{amount(usual) - amount(price):.2f}'.replace('.00', '') + ' cheaper than usual'
            shop = shop.replace('.co.za', '')
        if not (name and price.startswith('R') and shop and not never_posted(name, shop)):
            continue
        deals.append({'name': name, 'price': price, 'shop': shop, 'usual': usual, 'save': save, 'checked': checked})
    # An item another shop beats on one card is not a deal on any other card either.
    beaten = {html.unescape(re.sub(r'<[^>]+>', '', n)).strip().lower() for b in re.findall(r'<article class="h3-deal">(.*?)</article>', page, re.S)
              if re.search(r'cheaper at ', b) for n in re.findall(r'<h3>(.*?)</h3>', b, re.S)}
    deals = [d for d in deals if d['name'].lower() not in beaten]
    seen, out = set(), []
    for d in deals:
        key = d['name'].lower()
        if key not in seen:
            seen.add(key); out.append(d)
    return out


def fetch_deals():
    """The page is empty for a few minutes whenever its list is made again (27 Dec 2026), so an empty one is read again."""
    for wait in (45,) * 5 + (0,):
        req = urllib.request.Request(ORIGIN + '/savings?show=96', headers={'User-Agent': 'CWhereUCheaper-social/1.0'})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = r.read().decode('utf-8', 'replace')
        if '<article class="h3-deal' in page or not wait:
            return parse_deals(page)
        print('the deals page is empty; reading it again in', wait, 'seconds', flush=True)
        time.sleep(wait)


def short_name(name, limit=46):
    name = re.sub(r'\s*\([^)]*\)', '', name).strip()
    if len(name) <= limit:
        return name
    cut = name[:limit].rsplit(' ', 1)[0].rstrip(',-–')
    return cut


def money_words(text):
    m = re.match(r'R([\d,]+)(?:\.(\d\d))?', text.replace(' ', ''))
    if not m:
        return text
    rand = int(m.group(1).replace(',', '')); cents = int(m.group(2) or 0)
    return f'{rand} rand' + (f' {cents}' if cents else '')


def deals_script(deals):
    lines = [f"Good morning! Here are today's top {len(deals)} price drops from South African shops."]
    for i, d in enumerate(deals):
        saving = re.sub(r'cheaper than usual', '', d['save']).strip()
        spoken_name = short_name(d['name'].split(' - ')[0].split(',')[0], 40)
        lines.append(f"{spoken_name}. {money_words(d['price'])} at {d['shop']}. "
                     f"That's {money_words(saving)} less than usual.")
    lines.append('Prices change fast, so check before you buy, on See Where You Cheaper. See you tomorrow!')
    return lines


# ------------------------------------------------------------------ rendering
def _probe(path):
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                                               '-of', 'json', str(path)]))
    v = next(s for s in info['streams'] if s['codec_type'] == 'video')
    assert any(s['codec_type'] == 'audio' for s in info['streams']), 'Mix video has no sound'
    return int(v['width']), int(v['height']), float(info['format']['duration'])


def _sheet(video, work):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
                    'fps=1/5,scale=270:480,tile=3x2', '-frames:v', '1', str(work / 'contact-sheet.jpg')],
                   check=True, timeout=120)


def for_the_card(deals, count=DEALS_COUNT):
    """The deals for the spare card, in the page's order and by the film's rules: one of each kind (four of five were the same
    toothpaste on 30 Dec 2026), no part that reads like the whole product, no cordless tool unless we know what is in the box."""
    clear = [d for d in deals if not battery_unsaid(d['name']) and not easily_misread(d['name'])]
    kinds_seen, out = set(), []
    for d in clear:
        if thing(d['name']) not in kinds_seen:
            kinds_seen.add(thing(d['name'])); out.append(d)
    if len(out) < 3:            # better two of a kind than an empty slot
        out += [d for d in clear if d not in out][:3 - len(out)]
    return out[:count]


def render_mix(item, tag, destination, work, *, fetch=None):
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    destination = Path(destination)
    kind = item['mix_kind']
    meta = {'mix_kind': kind, 'creative_version': item['creative_version'], 'creative_policy': item['creative_policy'],
            'opening_asset': item.get('asset'), 'script_segments': [line for _, line in item['beats']]}
    if kind in LIBRARY_KINDS:
        source = library_file(item['asset'])
        data = source.read_bytes()
        assert data[4:8] == b'ftyp', 'Library video is not an MP4'
        destination.write_bytes(data)
        meta.update(voice='library', source='mix-library/' + item['asset'])
    else:
        import mix_deals
        found = (fetch or fetch_deals)()
        deals = for_the_card(found)
        if len(deals) < 3:
            raise RuntimeError('Fewer than 3 deals on /savings; deals video held.')
        script = deals_script(deals)
        extra = mix_deals.render(deals, script, item['date'], work, destination)
        meta.update(voice='af_heart', deals=deals, narration_script=script, **extra)
        if any(tiktok.banned(d['name']) for d in deals):       # TikTok gets its own card; the others keep theirs (owner, 30 Dec 2026)
            allowed = for_the_card([d for d in found if not tiktok.banned(d['name'])])
            if len(allowed) < 3:
                raise RuntimeError('Fewer than 3 deals that TikTok allows; deals video held.')
            apart = destination.with_name('tiktok.mp4')
            (work / 'tiktok').mkdir(exist_ok=True)
            mix_deals.render(allowed, deals_script(allowed), item['date'], work / 'tiktok', apart)
            assert _probe(apart)[:2] == (1080, 1920)
            meta.update(tiktok_video=apart.name, tiktok_deals=allowed)
    w, h, dur = _probe(destination)
    assert (w, h) == (1080, 1920), f'Unexpected size {w}x{h}'
    assert 10 <= dur <= 90, f'Unexpected duration {dur}'
    subprocess.run(['ffmpeg', '-v', 'error', '-i', str(destination), '-f', 'null', '-'], check=True, timeout=180)
    _sheet(destination, work)
    meta.update(width=w, height=h, duration=round(dur, 2), bytes=destination.stat().st_size,
                sha256=hashlib.sha256(destination.read_bytes()).hexdigest(), ai_visual_disclosure=True, warnings=[])
    (work / 'creative-result.json').write_text(json.dumps(meta, indent=2) + '\n')
    return meta
