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
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from cinematic.kinds import never_posted, wrong_reading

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
        if never_posted(item['name'], shop.group(1)):
            continue
        value = float(price.group(1).replace(',', ''))
        fee = re.search(r'\+ R\s?(\d[\d ,]*(?:\.\d{2})?) delivery', rest)
        total = (value + float(fee.group(1).replace(',', '').replace(' ', '')) if fee
                 else value if re.search(r'\bfree delivery\b', rest) else None)
        out.append({'name': item['name'], 'shop': shop.group(1).strip(), 'checked': shop.group(2).strip(),
                    'price': value, 'total': None if total is None else round(total, 2),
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


def read_at(checked, now):
    """'today, 06:49' / '26 Dec, 14:53' -> when the price was read; None when unclear."""
    m = re.match(r'(today|yesterday|\d{1,2} [a-z]{3}),? (\d{1,2}):(\d{2})', checked.lower())
    if not m:
        return None
    if m.group(1) in ('today', 'yesterday'):
        day = now.date() - dt.timedelta(days=m.group(1) == 'yesterday')
    else:
        day = dt.datetime.strptime(f'{m.group(1)} {now.year}', '%d %b %Y').date()
        if day > now.date():
            day = day.replace(year=now.year - 1)
    return dt.datetime.combine(day, dt.time(int(m.group(2)), int(m.group(3))), SAST)


def best_pair(listings, now, exclude=()):
    groups = {}
    for x in listings:
        k = key(x['name'])
        if (k and k not in exclude and not x['regional'] and recent(x['checked'], now)
                and x.get('total') is not None and not wrong_reading(x['shop'], read_at(x['checked'], now))):
            groups.setdefault(k, []).append(x)
    best = None
    for items in groups.values():
        by_shop = {}
        for x in items:
            if x['shop'] not in by_shop or x['total'] < by_shop[x['shop']]['total']:
                by_shop[x['shop']] = x
        if len(by_shop) < 2:
            continue
        cheap = min(by_shop.values(), key=lambda x: x['total'])
        dear = max(by_shop.values(), key=lambda x: x['total'])
        gap = round(dear['total'] - cheap['total'], 2)
        if max(dear['price'], cheap['price']) > 2 * min(dear['price'], cheap['price']):
            continue  # over 2x apart is almost always a different size or pack, not a real gap
        if gap >= MIN_GAP and gap >= MIN_GAP_SHARE * dear['total'] and (not best or gap > best[2]):
            best = (cheap, dear, gap)
    return best


@functools.lru_cache(maxsize=64)
def fetch(query):
    url = SITE + 'search?q=' + urllib.parse.quote_plus(query)
    req = urllib.request.Request(url, headers={'User-Agent': 'CWUC-Campaign/1.0 deal-alert'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'replace')


_LAST_QUICK = [0.0]


@functools.lru_cache(maxsize=128)
def fetch_quick(query):
    """Matched products with every shop's latest price (owner's site, /api/quick-prices).

    Since 13 Dec 2026 the search page asks every shop live and no longer prints the
    "N of M matching prices" list, so the old page reader found nothing and every video
    fell back to the story bank. The site allows 30 of these a minute; we stay under it."""
    wait = 2.1 - (time.monotonic() - _LAST_QUICK[0])
    if wait > 0:
        time.sleep(wait)
    _LAST_QUICK[0] = time.monotonic()
    url = SITE + 'api/quick-prices?q=' + urllib.parse.quote_plus(query)
    req = urllib.request.Request(url, headers={'User-Agent': 'CWUC-Campaign/1.0 deal-alert'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def parse_quick(data):
    """Listings from quick prices: one product group, each shop's latest price and when."""
    out = []
    for group in (data or {}).get('groups') or []:
        name = str(group.get('full') or group.get('name') or '').strip()
        for offer in group.get('offers') or []:
            try:
                seen = dt.datetime.strptime(str(offer['seen'])[:16], '%Y-%m-%d %H:%M')
                price = float(offer['price'])
            except (KeyError, TypeError, ValueError):
                continue
            total = offer.get('total')
            out.append({'name': name, 'shop': str(offer.get('shop') or '').strip(), 'price': price,
                        # Owner 15 Dec 2026: compare price + delivery; None = fee not confirmed (never used).
                        'total': float(total) if isinstance(total, (int, float)) else None,
                        'delivery': offer.get('delivery'),
                        'checked': f"{seen.day} {seen.strftime('%b')}, {seen.strftime('%H:%M')}",
                        'regional': False})
    return [x for x in out if x['name'] and x['shop'] and not never_posted(x['name'], x['shop'])]


def live_enabled():
    return os.environ.get('GITHUB_ACTIONS') == 'true' and 'unittest' not in sys.modules \
        and os.environ.get('CWUC_DEALS', '1') != '0'


def money(v):
    return f'R{v:.2f}'.replace('.00', '') if v == int(v) else f'R{v:.2f}'


def fee_of(x):
    """Delivery fee in rand (0 = free), from the listing's price and delivered total."""
    if x.get('total') is None:
        return None
    return round(float(x['total']) - float(x['price']), 2)


def parts(x, spoken=False):
    """Owner 15 Dec 2026 (evening): show both prices. 'R440 + R80 delivery' / 'R383 + free delivery'."""
    fee = fee_of(x)
    if fee is None:
        return money(x['price'])
    if spoken:  # whole rands when spoken: cents pushed the voice-over past 28 s (screen keeps cents)
        say = lambda v: f"R{round(v)}"
        return f"{say(x['price'])}, free delivery" if fee < 0.005 else f"{say(x['price'])} plus {say(fee)} delivery"
    return f"{money(x['price'])} + free delivery" if fee < 0.005 else f"{money(x['price'])} + {money(fee)} delivery"


def find_deal(day, slot, *, fetcher=None, now=None):
    if fetcher is None:
        if not live_enabled():
            return None
        fetcher = lambda query: parse_quick(fetch_quick(query))  # noqa: E731
    now = now or dt.datetime.now(SAST)
    start = (day.toordinal() * 3 + ('early', 'am', 'pm').index(slot)) * 5 % len(QUERIES)
    tried = []
    for i in range(MAX_QUERIES):
        query, asset = QUERIES[(start + i) % len(QUERIES)]
        try:
            got = fetcher(query)
            listings = got if isinstance(got, list) else parse(got)
            pair = best_pair(listings, now, USED)
            tried.append(f'{query}={len(listings)}')
        except Exception as error:
            tried.append(f'{query}!{type(error).__name__}')
            continue
        if pair:
            cheap, dear, gap = pair
            USED.add(key(cheap['name']))
            print(f'DEAL ALERT {day}-{slot}: {query}: {cheap["name"]} {cheap["shop"]} R{cheap["total"]} vs '
                  f'{dear["shop"]} R{dear["total"]} (with delivery)', flush=True)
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
    # Owner 14 Dec 2026 (3D video ads): short, punchy, the saving said in rand.
    spoken = ' '.join(re.split(r'[,|(]', name)[0].split()[:5])  # long names pushed narration past 28 s
    hook = ('SAME ITEM. DIFFERENT PRICE.', f'Same {spoken}. Two shops. Very different prices.')
    # Owner 15 Dec 2026: both figures include delivery; kept short so the narration stays under 28 s.
    # Owner 15 Dec 2026 (evening): item price and delivery fee both said, then the saving on the totals.
    setup = (short_name(name), f"{dear['shop']}: {parts(dear, True)}. {cheap['shop']}: {parts(cheap, True)}.")
    reveal = (f"{gap_s} CHEAPER", f"R{round(gap)} cheaper at {cheap['shop']}, with delivery.")
    return {
        'title': f'Same {name}, {gap_s} apart',
        'hook': hook, 'setup': setup, 'reveal': reveal,
        'tags': ((dear['shop'][:18].upper(), money(dear['total'])), (cheap['shop'][:18].upper(), money(cheap['total']))),
        'compare': (((dear['shop'][:18].upper(), money(dear['total'])), (cheap['shop'][:18].upper(), money(cheap['total']))), 1),
        'caption': (f"{name}: {money(cheap['total'])} at {cheap['shop']} ({parts(cheap)}) vs "
                    f"{money(dear['total'])} at {dear['shop']} ({parts(dear)}), "
                    f"with each shop's standard delivery fee, "
                    f"on CWhereUCheaper (checked {absolute(cheap['checked'], deal['found_sast'])} and "
                    f"{absolute(dear['checked'], deal['found_sast'])}). Prices and stock change, "
                    "so confirm at the shop. Search anything free, link in bio."),
    }


# --- Real specials (5 December 2026) -----------------------------------------------
# Cross-shop pairs are rare, so before falling back to the story bank a slot can use a
# "real special" from https://www.cwhereucheaper.co.za/real-deals: a current price that
# CWUC checked is genuinely below what the same item usually sold for (median over the
# 30 days before the drop, steady price before, at least 5% and R10 lower). The page,
# not this job, applies that rule; this job only reads the published table.

REAL_DEALS_URL = SITE + 'real-deals'
MAX_DROP_NAME = 60


class _Rows(HTMLParser):
    """Collect the cell texts of each table body row."""
    def __init__(self):
        super().__init__()
        self.rows, self._row, self._cell, self._in_body = [], None, None, False

    def handle_starttag(self, tag, attrs):
        if tag == 'tbody':
            self._in_body = True
        elif tag == 'tr' and self._in_body:
            self._row = []
        elif tag == 'td' and self._row is not None:
            self._cell = []
        elif tag == 'br' and self._cell is not None:
            self._cell.append('\n')

    def handle_endtag(self, tag):
        if tag == 'td' and self._row is not None and self._cell is not None:
            self._row.append(''.join(self._cell).strip())
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag == 'tbody':
            self._in_body = False

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _rand(text):
    m = re.search(r'R\s?(\d[\d,]*(?:\.\d{2})?)', text or '')
    return float(m.group(1).replace(',', '')) if m else None


def parse_real_deals(html):
    """Rows of the /real-deals table: shop, name, usual, now, cut_on."""
    if 'Real specials this week' not in html:
        return []
    p = _Rows()
    p.feed(html)
    out = []
    for row in p.rows:
        if len(row) < 6:
            continue
        shop, product, usual, now, _saving, cut_on = row[:6]
        name = ' '.join(product.split('\n')[0].split())
        usual_v, now_v = _rand(usual), _rand(now)
        if not (shop and name and usual_v and now_v) or now_v >= usual_v or never_posted(shop, name):
            continue
        gap = round(usual_v - now_v, 2)
        if gap < 10 or gap < usual_v * 0.05:
            continue
        out.append({'shop': ' '.join(shop.split()), 'name': name, 'usual': usual_v, 'now': now_v,
                    'gap': gap, 'cut_on': ' '.join(cut_on.split())})
    return out


def fetch_real_deals():
    req = urllib.request.Request(REAL_DEALS_URL, headers={'User-Agent': 'CWUC-Campaign/1.0 real-specials'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'replace')


def find_price_drop(day, slot, *, fetcher=None, now=None):
    """A real special not yet used in this run; None when unavailable."""
    if fetcher is None:
        if not live_enabled():
            return None
        fetcher = fetch_real_deals
    now = now or dt.datetime.now(SAST)
    try:
        # This table has no read time, so for a shop with known wrong readings the day after the repair has to be over.
        rows = [r for r in parse_real_deals(fetcher()) if len(r['name']) <= MAX_DROP_NAME
                and not wrong_reading(r['shop'], now - dt.timedelta(hours=26))]
    except Exception as error:
        print(f'REAL SPECIAL {day}-{slot}: unavailable ({type(error).__name__}); story bank used', flush=True)
        return None
    fresh = [r for r in rows if ('drop',) + (key(r['name']) or (r['name'],)) not in USED]
    if not fresh:
        print(f'REAL SPECIAL {day}-{slot}: none unused ({len(rows)} listed); story bank used', flush=True)
        return None
    start = (day.toordinal() * 3 + ('early', 'am', 'pm').index(slot)) % len(fresh)
    pick = fresh[start]
    USED.add(('drop',) + (key(pick['name']) or (pick['name'],)))
    print(f'REAL SPECIAL {day}-{slot}: {pick["name"]} {pick["shop"]} R{pick["now"]} usually R{pick["usual"]}', flush=True)
    return {**pick, 'found_sast': now.isoformat(timespec='minutes')}


def spoken_name(name):
    """Name for narration and labels: drop trailing model codes and bracketed detail."""
    text = re.sub(r'\([^)]*\)', '', name.split(' - ')[0])
    return ' '.join(text.split()) or name


SHOP_TAGS = {'pick n pay': '#PicknPay', 'checkers': '#Checkers', 'shoprite': '#Shoprite',
             'takealot': '#Takealot', 'makro': '#Makro', 'game': '#Game',
             'clicks': '#Clicks', 'dis-chem': '#DisChem', 'amazon.co.za': '#AmazonSA', 'spar': '#Spar',
             "hirsch's": '#Hirschs', 'computer mania': '#ComputerMania', 'incredible': '#Incredible',
             'loot': '#Loot'}


def search_terms(name, shops):
    """TikTok search phrase and 3-4 specific hashtags for a real product (owner, 7 Dec 2026)."""
    said = spoken_name(name)
    words = said.split()
    brand = re.sub(r'[^A-Za-z0-9]', '', words[0]) if words else ''
    tags = []
    if brand and not brand.isdigit():
        short_code = brand.isupper() and len(brand) <= 4 and any(c.isdigit() for c in brand)
        tags.append('#' + (brand if short_code or not (brand.islower() or brand.isupper()) else brand.capitalize()))
    for shop in shops:
        tag = SHOP_TAGS.get(shop.strip().lower())
        if tag and tag not in tags and len(tags) < 2:
            tags.append(tag)
    tags += ['#SouthAfrica', '#Specials']
    return f'Cheapest {said} in South Africa', ' '.join(tags[:4])


def drop_label(name):
    words = spoken_name(name).split()
    label = ''
    for word in words:
        if len(label) + len(word) + 1 > 26:
            break
        label = f'{label} {word}'.strip()
    return (label or words[0][:26]).upper()


def drop_story(drop):
    name, shop = drop['name'], drop['shop']
    said = spoken_name(name)
    gap_s, now_s, usual_s = money(drop['gap']), money(drop['now']), money(drop['usual'])
    share = round(drop['gap'] / drop['usual'] * 100)
    found = dt.datetime.fromisoformat(drop['found_sast'])
    checked = f"{found.day} {found.strftime('%b')}"
    return {
        'title': f'A real special: {gap_s} off at {shop}'.replace(':', ' -'),
        'hook': (f'{gap_s} OFF. REALLY.', f'{said}: a real special, {gap_s} off.'),
        # The hook already says the full name; saying a long name twice pushed 11 Dec's video
        # past the 28-second narration limit, so the setup line refers back to it.
        'setup': (drop_label(name), f'It usually sells for {usual_s} at {shop}.'),
        'reveal': (f'NOW {now_s}', f'Now {now_s}. That is {share} percent below its usual price, when we checked.'),
        'tags': (('USUALLY', usual_s), (shop[:18].upper(), now_s)),
        'compare': ((('USUALLY', usual_s), (f'NOW AT {shop[:11].upper()}', now_s)), 1),
        'caption': (f"{name}: {now_s} at {shop}, usually {usual_s} (its typical price over the 30 days "
                    f"before the drop, from CWhereUCheaper's own price checks). Price dropped {drop['cut_on']}; "
                    f"checked {checked}. Prices and stock change, so confirm at the shop. "
                    "More real specials: link in bio."),
    }
