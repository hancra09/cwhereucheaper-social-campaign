"""Choose the deals for one morning's film from the live /savings page.

Only deals our own price checks can prove are used: the card must say how far the price is
below its usual price in our checks. Every price, shop and check time comes from the page.
"""
import argparse
import datetime as dt
import html
import json
import re
import urllib.request
from pathlib import Path

import kinds

SAST = dt.timezone(dt.timedelta(hours=2))
PAGE = 'https://www.cwhereucheaper.co.za/savings'
COUNT = 3
MONEY = r'R\d[\d \u00a0,]*(?:\.\d\d)?'


def text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).replace('\u00a0', ' ')).strip()


def rand(label):
    return float(re.sub(r'[R ,]', '', label))


def checked_at(words, now):
    """'checked today, 19:18' / 'checked 21 Dec, 17:39' -> the real date and time."""
    m = re.search(r'checked (today|yesterday|\d{1,2} [A-Z][a-z]{2}),? (\d\d):(\d\d)', words, re.I)
    if not m:
        return None
    day = m.group(1).lower()
    if day == 'today':
        date = now.date()
    elif day == 'yesterday':
        date = now.date() - dt.timedelta(days=1)
    else:
        date = dt.datetime.strptime(f'{m.group(1)} {now.year}', '%d %b %Y').date()
        if date > now.date():
            date = date.replace(year=now.year - 1)
    return dt.datetime.combine(date, dt.time(int(m.group(2)), int(m.group(3))), SAST)


def parse(page, now):
    deals = []
    for block in re.findall(r'<article class="h3-deal[^"]*">(.*?)</article>', page, re.S):
        name = text((re.search(r'<h3>(.*?)</h3>', block, re.S) or [0, ''])[1])
        price = text((re.search(r'<span class="pr"><strong>(.*?)</strong>', block, re.S) or [0, ''])[1])
        shop = text((re.search(r'</strong>\s*<span>at (.*?)</span>', block, re.S) or [0, ''])[1])
        why = text(' '.join(re.findall(r'<p[^>]*>(.*?)</p>', block, re.S)))
        words = text(block)
        proof = re.search(r'(\d+)% below its usual price of (' + MONEY + r') in our checks since (\d{1,2} [A-Z][a-z]{2})', why)
        total = next((s for s in map(text, re.findall(r'<small[^>]*>(.*?)</small>', block, re.S)) if s.startswith(price + ' ')), '')
        when = checked_at(total, now)
        if not (name and shop and re.fullmatch(MONEY, price) and proof and total and when):
            continue
        if kinds.never_posted(words) or 'durban' in words.lower():
            continue
        if kinds.wrong_reading(shop, when):
            continue
        if re.search(r'cheaper at ', words):      # another shop beats it, so it is not the deal to show
            continue
        ends = re.split(r'\s+·\s+checked', total)[0]
        # A shop that doesn't say it delivers in the whole country: the film and the caption say so too.
        if re.search(r'ask th(?:is|e) shop if it delivers', words, re.I) and not re.search(r'ask th(?:is|e) shop', ends, re.I):
            ends += ' · ask the shop if it delivers to you'
        if kinds.battery_unsaid(name):
            ends += ' · check if the battery is included'
        kind, options = kinds.kind_for(name)
        photo = re.search(r'<img[^>]+src="(https://[^"]+)"', block)
        link = re.search(r'<a class="see" href="(https://[^"]+)"', block)
        deals.append({
            'name': name, 'shop': shop.replace('.co.za', ''), 'price_label': price.replace(',', ' ').strip(),
            'usual': proof.group(2).strip(), 'below': int(proof.group(1)), 'since': proof.group(3),
            'total': ends, 'checked': when.isoformat(), 'kind': kind, 'options': options,
            'photo': html.unescape(photo.group(1)) if photo else None, 'link': html.unescape(link.group(1)) if link else None})
    return deals


def key(deal):
    return re.sub(r'[^a-z0-9]+', ' ', deal['name'].lower()).strip()


def saved(deal):
    return rand(deal['usual']) - rand(deal['price_label'])


def fresh_drops(deals, used, now, recent):
    """An order, not a limit: a kind of product shown in the last days comes after all others, and easily misread names after clear ones."""
    fresh = [d for d in deals if now - dt.datetime.fromisoformat(d['checked']) < dt.timedelta(hours=36)
             and key(d) not in used and rand(d['price_label']) < rand(d['usual'])]
    return sorted(fresh, key=lambda d: (kinds.thing(d['name']) in recent, kinds.easily_misread(d['name']), -saved(d)))


def choose(deals, used, now, count=COUNT, recent=frozenset()):
    """Fresh, real drops: a mix of shops and products. recent: the kinds of product (kinds.thing) filmed in the last 7 days."""
    fresh = fresh_drops(deals, used, now, recent)
    out = []
    # A clear saving counts more than a third shop, and a new kind of product more than either.
    for repeat in (False, True):
        for strict, least in ((3, 20), (2, 20), (3, 0), (2, 0), (1, 0), (0, 0)):
            for d in fresh:
                if len(out) == count:
                    break
                if d in out or (not repeat and kinds.thing(d['name']) in recent):
                    continue
                if least and (saved(d) < least or kinds.easily_misread(d['name'])):
                    continue
                same_shop = sum(d['shop'] == o['shop'] for o in out)
                same_kind = any(kinds.thing(d['name']) == kinds.thing(o['name']) or (d['kind'] != 'parcel' and d['kind'] == o['kind'] and d['options'] == o['options']) for o in out)
                if (strict == 3 and (same_shop or same_kind)) or (strict == 2 and (same_shop > 1 or same_kind)) or (strict == 1 and same_kind):
                    continue
                out.append(d)
    if len(out) < count:
        raise SystemExit(f'Only {len(out)} proven deals today; the film is held and the planned video stays.')
    return sorted(out, key=lambda d: -saved(d))      # most rand saved opens the film


def spares(deals, used, now, chosen, recent=frozenset()):
    """The other fresh drops, in the same order: photos.py takes one when a chosen deal has no picture that fits."""
    return fresh_drops(deals, used | {key(d) for d in chosen}, now, recent | {kinds.thing(d['name']) for d in chosen})


def drawn_right(plan):
    """False when a film shows a drawn model that doesn't fit the deal's name (any more)."""
    return all(d.get('data') or d['kind'] == 'photo' or kinds.kind_for(d['name'])[0] == d['kind'] for d in plan['deals'])


PLACES = ('till', 'studio', 'market', 'window')       # a new place every morning, in turn


def setting_for(day):
    """Where the film plays. Christmas has its own scene; after that the places take turns."""
    if (day.month, day.day) == (12, 25):
        return 'gifts'
    return PLACES[(day - dt.date(2026, 12, 26)).days % len(PLACES)] if day > dt.date(2026, 12, 25) else 'studio'


def fetch():
    req = urllib.request.Request(PAGE, headers={'User-Agent': 'CWhereUCheaper-social/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def still_true(plan, deals):
    now = {key(d): d for d in deals}
    return all(key(d) in now and now[key(d)]['price_label'] == d['price_label'] and now[key(d)]['shop'] == d['shop'] for d in plan['deals'])


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--day', required=True)
    a.add_argument('--used', default='[]', help='JSON list of product keys shown the day before')
    a.add_argument('--current', help='plan already in the film, kept when its prices are still true')
    a.add_argument('--out', default='plan.json')
    args = a.parse_args()
    now = dt.datetime.now(SAST)
    deals = parse(fetch(), now)
    if args.current and Path(args.current).exists():
        plan = json.loads(Path(args.current).read_text())
        if still_true(plan, deals):
            print('unchanged')
            return
    plan = {'day': args.day, 'setting': setting_for(dt.date.fromisoformat(args.day)), 'made': now.isoformat(), 'deals': choose(deals, set(json.loads(args.used)), now)}
    Path(args.out).write_text(json.dumps(plan, indent=2) + '\n')
    print('new')


if __name__ == '__main__':
    main()
