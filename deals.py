"""creative-v7 deal alerts (Owner request, 1 December 2026).

Videos show a real find instead of a lesson: the same product at two shops on
CWhereUCheaper, with the prices and the time CWUC checked them. Nothing implies the
viewer cannot do maths; CWUC simply did the searching.

Safety:
  * Only listings from the public CWUC search page are used, never invented prices.
  * Both listings must be the same product: identical word set after unit clean-up
    (same rule as comparison_response.same_product) with at least four words.
  * Two different shops, no regional-only listing, checked today or yesterday.
  * The caption gives both prices, both shops, the check time and says prices change.
  * Any fetch or parse failure returns None and the slot falls back to the story bank.
Live lookups run only inside the GitHub Actions campaign job, never in unit tests.
"""
import datetime as dt
import functools
import os
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser

SITE = 'https://www.cwhereucheaper.co.za/'
SAST = dt.timezone(dt.timedelta(hours=2))
MIN_GAP = 5.0          # rand
MIN_GAP_SHARE = 0.05   # of the dearer price
MAX_QUERIES = 80       # per slot; pages are cached for the whole run
USED = set()           # product keys already used in this run, so queued slots differ

# National grocery and household searches. (query, opening photo)
QUERIES = (
    ('jacobs kronung', 'cupboard.jpg'), ('nescafe gold', 'cupboard.jpg'), ('ricoffy', 'cupboard.jpg'),
    ('omo washing powder', 'pouches.png'), ('sunlight dishwashing liquid', 'bottles.png'),
    ('colgate toothpaste', 'cupboard.jpg'), ('huggies nappies', 'basket.png'), ('pampers', 'basket.png'),
    ('cooking oil', 'bottles.png'), ('tastic rice', 'pouches.png'), ('koo baked beans', 'cupboard.jpg'),
    ('five roses tea', 'cupboard.jpg'), ('freshpak rooibos', 'cupboard.jpg'), ('handy andy', 'bottles.png'),
    ('domestos', 'bottles.png'), ('jik', 'bottles.png'), ('dove soap', 'basket.png'), ('nivea', 'basket.png'),
    ('vaseline', 'basket.png'), ('dettol', 'bottles.png'), ('ariel', 'pouches.png'), ('skip washing powder', 'pouches.png'),
    ('sunlight soap', 'basket.png'), ('pedigree', 'pouches.png'), ('whiskas', 'pouches.png'), ('purity', 'basket.png'),
    ('nestle cerelac', 'basket.png'), ('kelloggs', 'cupboard.jpg'), ('jungle oats', 'cupboard.jpg'),
    ('lucky star', 'cupboard.jpg'), ('all gold tomato sauce', 'cupboard.jpg'), ('mrs balls chutney', 'cupboard.jpg'),
    ('energade', 'bottles.png'), ('coca cola 2l', 'bottles.png'), ('duracell', 'basket.png'),
    ('nescafe gold 200g', 'cupboard.jpg'), ('ricoffy 750g', 'cupboard.jpg'), ('frisco', 'cupboard.jpg'),
    ('douwe egberts', 'cupboard.jpg'), ('lipton', 'cupboard.jpg'), ('milo', 'cupboard.jpg'),
    ('nutella', 'cupboard.jpg'), ('black cat peanut butter', 'cupboard.jpg'), ('weet-bix', 'cupboard.jpg'),
    ('pronutro', 'cupboard.jpg'), ('maggi', 'cupboard.jpg'), ('royco', 'cupboard.jpg'), ('knorr', 'cupboard.jpg'),
    ('spekko rice', 'pouches.png'), ('white star maize meal', 'pouches.png'), ('ace maize meal', 'pouches.png'),
    ('huletts sugar', 'pouches.png'), ('selati sugar', 'pouches.png'), ('sunfoil', 'bottles.png'),
    ('clover', 'basket.png'), ('nespray', 'basket.png'), ('purity baby food', 'basket.png'),
    ('pampers baby wipes', 'basket.png'), ('johnsons baby', 'basket.png'), ('always pads', 'basket.png'),
    ('lifebuoy', 'basket.png'), ('protex', 'basket.png'), ('shield deodorant', 'basket.png'),
    ('gillette', 'basket.png'), ('aquafresh', 'cupboard.jpg'), ('sensodyne', 'cupboard.jpg'),
    ('pantene', 'bottles.png'), ('head and shoulders', 'bottles.png'), ('sta-soft', 'bottles.png'),
    ('surf washing powder', 'pouches.png'), ('finish dishwasher tablets', 'pouches.png'), ('mortein', 'bottles.png'),
    ('doom', 'bottles.png'), ('baby soft toilet paper', 'basket.png'), ('twinsaver', 'basket.png'),
    ('eveready batteries', 'basket.png'), ('hills pet food', 'pouches.png'), ('royal canin', 'pouches.png'),
)


class _Results(HTMLParser):
    """Collect each <h3> product name and the text that follows it."""
    def __init__(self):
        super().__init__()
        self.items, self._in_h3, self._buf = [], False, []

    def handle_starttag(self, tag, attrs):
        if self.items and not self._in_h3:
            self.items[-1]['rest'] += ' '
        if tag == 'h3':
            self._in_h3 = True
            self.items.append({'name': '', 'rest': ''})
            self._buf = []

    def handle_endtag(self, tag):
        if self.items and not self._in_h3:
            self.items[-1]['rest'] += ' '
        if tag == 'h3' and self._in_h3:
            self._in_h3 = False
            self.items[-1]['name'] = ' '.join(''.join(self._buf).split())
            self._buf = []

    def handle_data(self, data):
        if self._in_h3:
            self._buf.append(data)
        elif self.items:
            self.items[-1]['rest'] += data


def parse(html):
    """Return listings: name, shop, price, checked, regional."""
    if not re.search(r'\d+ of \d+ matching prices', re.sub(r'<[^>]+>', ' ', html)):
        return []
    p = _Results()
    p.feed(html)
    out = []
    for item in p.items:
        rest = ' '.join(item['rest'].split())
        shop = re.search(r'\bat (.+?) · checked ((?:today|yesterday|\d{1,2} [A-Za-z]{3}),? \d{1,2}:\d{2})', rest)
        price = re.search(r'R\s?(\d[\d,]*\.\d{2})', rest)
        if not (item['name'] and shop and price):
            continue
        out.append({'name': item['name'], 'shop': shop.group(1).strip(), 'checked': shop.group(2).strip(),
                    'price': float(price.group(1).replace(',', '')),
                    'regional': bool(re.search(r'\bonly\b', rest, re.I))})
    return out


def key(name):
    words = re.sub(r'(\d)\s*(gr|grams?)\b', r'\1g', name.lower())
    words = re.sub(r'(\d)\s*(ml|l|kg|g)\b', r'\1\2', words)
    tokens = re.findall(r'[a-z0-9]+(?:\.[0-9]+)?', words.replace('ö', 'o'))
    return tuple(sorted(tokens)) if len(tokens) >= 4 else None


def recent(checked, now):
    text = checked.lower()
    if text.startswith(('today', 'yesterday')):
        return True
    m = re.match(r'(\d{1,2}) ([a-z]{3})', text)
    if not m:
        return False
    for year in (now.year, now.year - 1):
        try:
            day = dt.datetime.strptime(f'{m.group(1)} {m.group(2)} {year}', '%d %b %Y').date()
        except ValueError:
            return False
        if 0 <= (now.date() - day).days <= 1:
            return True
    return False


def best_pair(listings, now, exclude=()):
    groups = {}
    for x in listings:
        k = key(x['name'])
        if k and k not in exclude and not x['regional'] and recent(x['checked'], now):
            groups.setdefault(k, []).append(x)
    best = None
    for items in groups.values():
        by_shop = {}
        for x in items:
            if x['shop'] not in by_shop or x['price'] < by_shop[x['shop']]['price']:
                by_shop[x['shop']] = x
        if len(by_shop) < 2:
            continue
        cheap = min(by_shop.values(), key=lambda x: x['price'])
        dear = max(by_shop.values(), key=lambda x: x['price'])
        gap = round(dear['price'] - cheap['price'], 2)
        if gap >= MIN_GAP and gap >= MIN_GAP_SHARE * dear['price'] and (not best or gap > best[2]):
            best = (cheap, dear, gap)
    return best


@functools.lru_cache(maxsize=64)
def fetch(query):
    url = SITE + 'search?q=' + urllib.parse.quote_plus(query)
    req = urllib.request.Request(url, headers={'User-Agent': 'CWUC-Campaign/1.0 deal-alert'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'replace')


def live_enabled():
    return os.environ.get('GITHUB_ACTIONS') == 'true' and 'unittest' not in sys.modules \
        and os.environ.get('CWUC_DEALS', '1') != '0'


def money(v):
    return f'R{v:.2f}'.replace('.00', '') if v == int(v) else f'R{v:.2f}'


def find_deal(day, slot, *, fetcher=None, now=None):
    if fetcher is None:
        if not live_enabled():
            return None
        fetcher = fetch
    now = now or dt.datetime.now(SAST)
    start = (day.toordinal() * 3 + ('early', 'am', 'pm').index(slot)) * 5 % len(QUERIES)
    tried = []
    for i in range(MAX_QUERIES):
        query, asset = QUERIES[(start + i) % len(QUERIES)]
        try:
            listings = parse(fetcher(query))
            pair = best_pair(listings, now, USED)
            tried.append(f'{query}={len(listings)}')
        except Exception as error:
            tried.append(f'{query}!{type(error).__name__}')
            continue
        if pair:
            cheap, dear, gap = pair
            USED.add(key(cheap['name']))
            print(f'DEAL ALERT {day}-{slot}: {query}: {cheap["name"]} {cheap["shop"]} R{cheap["price"]} vs '
                  f'{dear["shop"]} R{dear["price"]}', flush=True)
            return {'query': query, 'asset': asset, 'cheap': cheap, 'dear': dear, 'gap': gap,
                    'found_sast': now.isoformat(timespec='minutes')}
    print(f'DEAL ALERT {day}-{slot}: none found ({", ".join(tried)}); story bank used', flush=True)
    return None


def short_name(name):
    words = name.split()
    size = next((w for w in reversed(words) if re.fullmatch(r'\d+(?:[.,]\d+)?(?:g|gr|kg|ml|l|s)', w.lower())), '')
    head = ' '.join(words[:2])
    return (head + (' ' + size if size else '')).upper()[:26]


def absolute(checked, found_sast):
    found = dt.datetime.fromisoformat(found_sast)
    for word, back in (('today', 0), ('yesterday', 1)):
        if checked.lower().startswith(word):
            day = found.date() - dt.timedelta(days=back)
            return f"{day.day} {day.strftime('%b')}" + checked[len(word):]
    return checked


def deal_story(deal):
    cheap, dear, gap = deal['cheap'], deal['dear'], deal['gap']
    name = cheap['name'] if len(cheap['name']) <= len(dear['name']) else dear['name']
    if len(name) > 60:
        return None
    gap_s = money(gap)
    hook = (f'{gap_s} APART', f'Same {name}. Two shops. {gap_s} apart.')
    setup = (short_name(name), f"{dear['shop']}: {money(dear['price'])}. {cheap['shop']}: {money(cheap['price'])}.")
    reveal = (f"{gap_s} LESS", f"Same product, {gap_s} less at {cheap['shop']} when we checked.")
    return {
        'title': f'Same {name}, {gap_s} apart',
        'hook': hook, 'setup': setup, 'reveal': reveal,
        'tags': ((dear['shop'][:18].upper(), money(dear['price'])), (cheap['shop'][:18].upper(), money(cheap['price']))),
        'compare': (((dear['shop'][:18].upper(), money(dear['price'])), (cheap['shop'][:18].upper(), money(cheap['price']))), 1),
        'caption': (f"{name}: {money(cheap['price'])} at {cheap['shop']} vs {money(dear['price'])} at {dear['shop']} "
                    f"on CWhereUCheaper (checked {absolute(cheap['checked'], deal['found_sast'])} and "
                    f"{absolute(dear['checked'], deal['found_sast'])}). Prices and stock change, "
                    "so confirm at the shop. Search anything free, link in bio."),
    }
