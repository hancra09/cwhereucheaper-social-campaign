"""What the voice says about each real deal: the product, its shop, its price and the saving.

Nothing here is a stock line: every sentence is built from that deal's own checked facts."""
import datetime as dt
import re

import data_deal

UNITS = {'l': 'litre', 'lt': 'litre', 'ml': 'millilitre', 'kg': 'kilo', 'g': 'gram', 'gm': 'gram', 'm': 'metre', 'mm': 'millimetre', 'mah': 'milliamp hour'}
FILLER = re.compile(r'\b(stain removal|detergent|accessories|high potency|premium|value pack)\b', re.I)


def rand(label):
    return float(re.sub(r'[R ,\u00a0]', '', label))


def money(value):
    whole, cents = divmod(round(value * 100), 100)
    return f'{whole} rand' + (f' {cents:02d}'.replace(' 0', ' oh ') if cents else '')


def saving(deal):
    """'14 rand' or 'almost 23 rand': never more than the real saving."""
    s = round(rand(deal['usual']) - rand(deal['price_label']), 2)
    whole = int(s)
    if s - whole >= .9:
        return f'almost {whole + 1} rand'
    return f'{whole} rand' if s == whole else f'over {whole} rand'


def dear_delivery(deal):
    """What delivery costs when it eats up the whole saving (R20 off, R75 delivery), else 0. The film then shows and says it clearly."""
    m = re.search(r'\+ (R[\d ,]+(?:\.\d\d)?) delivery', deal.get('total') or '')
    cost = rand(m.group(1)) if m else 0
    return cost if cost > rand(deal['usual']) - rand(deal['price_label']) else 0


# Words a buyer must not miss: a name never loses one of these.
MATTERS = re.compile(r'\b(only|refurb\w*|renewed|used|pre-?owned|open box|without|exclud\w*|excl|not|no|replacement|spares?|parts?|refills?|accessor\w+|attachment|'
                     r'adapter|adaptor|compatible|fits|suitable|made for|(?:with|and|includ\w+|incl|\d) (?:a )?batter\w+|charger|pack of|set of|box of|value pack|bundle|\d+ ?(?:pack|count|pcs|pieces?|reams?|box(?:es)?|x)|x ?\d+)\b', re.I)
SIZE = re.compile(r'\b\d+(?:[.,]\d+)? ?(?:ml|lt|l|litres?|kg|g|gm)\b', re.I)
READABLE, CUT_TO = 80, 72       # letters that can still be read on a phone in two lines


def screen_name(name):
    """The shop's title without article numbers and double spaces, and short enough to be read on a phone (29 Dec 2026: a
    power bank's title of 162 letters came out too small). A long one stops at a natural break and keeps its size and colour."""
    name = re.sub(r'\s+-\s+(?=[A-Z\d-]*\d{3})[A-Z\d-]{5,}$', '', name)
    name = re.sub(r'(\d ?(?:mm|cm|m|ml|l|kg|g)) size$', r'\1', name, flags=re.I)
    name = re.sub(r'\s+', ' ', name).strip()
    if len(name) <= READABLE:
        return name
    colour = re.search(r'\s[-–—|]\s([A-Za-z]+(?: [A-Za-z]+){0,2})$', name)
    colour = f' – {colour.group(1)}' if colour and len(colour.group(1)) <= 16 else ''
    for m in reversed(list(re.finditer(r',\s|\s\(|\s[-–—|]\s|\swith\s|\sincludes\s|;\s', name, flags=re.I))):
        head, rest = name[:m.start()], name[m.start():]
        size = '' if SIZE.search(head) or not SIZE.search(rest) else ', ' + SIZE.search(rest).group(0)
        if not 24 <= len(head) <= CUT_TO - len(size + colour):
            continue
        if {w.group(0).lower() for w in MATTERS.finditer(rest)} - {w.group(0).lower() for w in MATTERS.finditer(head)}:
            break
        return head + size + colour
    return name


def spoken_name(name):
    """The product as a person would say it, sizes read out in full."""
    name = re.sub(r"^([\w&'.]+)\s+[-–]\s+(?=\S)", r'\1 ', screen_name(name))         # 'Ryobi - Glue Gun' is one name
    head, _, more = name.partition(', ')
    if len(name) > 50 and ',' in more + (',' if len(head.split()) >= 4 and re.search(r'\w \w', more) else '') and not SIZE.fullmatch(more) \
            and not re.search(r'\b(only|without|exclud\w*|excl|not|replacement|compatible|refurb\w*|renewed)\b', more, re.I):
        pack = re.search(r'\bpack of (\d+)|\b(\d{1,2}) ?x ?\d+ ?(?:ml|l|g|kg)\b', more, re.I)
        name = head + (f', pack of {pack.group(1) or pack.group(2)}' if pack else '')         # four words or more say what it is; the screen shows the rest
    name = re.sub(r'\b(?=[A-Z0-9./]*\d\d)(?=[A-Z0-9./]*[A-Z][A-Z])[A-Z0-9./]{6,}\s+', '', name)         # nobody says an article number
    size = r'\d+(?:\.\d+)? ?(?:ml|lt|l|kg|g)'
    name = re.sub(rf'(?:\s+-)?\s+{size} x (\d+)s?\b', r', pack of \1', name, flags=re.I)         # '- 100ml x 12s'
    name = re.sub(rf'\s+(\d+) x (?={size}\b)', r', pack of \1, ', name, flags=re.I)          # '6 x 1L'
    name = re.sub(r'\s*\((\d+) ?pack\)', r', pack of \1', name, flags=re.I)
    name = re.sub(r'(\d ?kg)/\d+(?:\.\d+)? ?kg\b', r'\1', name, flags=re.I)                 # a washer dryer's second load
    name = re.sub(r'\((\d+) ?x ?[^)]*\)', lambda m: f', pack of {m.group(1)}', name)
    name = re.sub(r'\([^)]*\)', ' ', name)
    name = re.split(r'\s+compatible with\s+|, includes|\s+[-–]\s+', name, flags=re.I)[0]
    name = re.sub(r'\bsize\b(?! \d)', ' ', name, flags=re.I)
    name = FILLER.sub(' ', name)
    name = re.sub(r'\s+with\s+.*?(?=\s\d+(?:\.\d+)? ?(?:ml|lt|l|kg|g|mm|m)\b|$)', '', name, flags=re.I)      # the screen shows the full name
    name = re.sub(r'\bPlayStation 5\b', 'PS5', name)

    def unit(m):
        n, u = m.group(1), UNITS[m.group(2).lower()]
        if m.end() < len(m.string.rstrip()):         # '20 metre washer hose', but 'washing liquid, 3 litres'
            return f'{n} {u} '
        return f', {n} {u}' + ('' if n == '1' else 's')
    name = re.sub(r'\b(\d+(?:\.\d+)?) ?(ml|lt|l|kg|gm|g|mm|m|mah)\b', unit, name, count=1, flags=re.I)
    # shouting brand names are read as words, short ones like OMO and PS5 too
    name = ' '.join(w.capitalize() if w.isupper() and len(w) > 4 else w for w in name.split())
    name = re.sub(r'\s*,[\s,]*', ', ', name).strip(' ,')
    return name


def count_words(deals):
    """'3 real price drops', or '2 real price drops + 1 data deal' on a Saturday."""
    data = sum(bool(d.get('data')) for d in deals)
    n = len(deals) - data
    return ('1 real price drop' if n == 1 else f'{n} real price drops') + (f' + {data} data deal' if data else '')


def checked_on(deals):
    """'27 Dec' or '26 Dec and 27 Dec': the days the prices were really read."""
    return ' and '.join(f'{x.day} {x:%b}' for x in sorted({dt.datetime.fromisoformat(d['checked']).date() for d in deals}))


def lines_for(deals):
    """Three deals, three different sentences, each with name, shop, price and saving."""
    out = []
    for i, d in enumerate(deals):
        if d.get('say'):
            out.append(d['say'])
            continue
        if d.get('data'):
            out.append(data_deal.say(d, money))
            continue
        n, shop, now, usual, less = spoken_name(d['name']), d['shop'], money(rand(d['price_label'])), money(rand(d['usual'])), saving(d)
        box = ' Tool only: the battery is sold separately.' if 'tool only' in d.get('total', '').lower() else ''
        box += f' Delivery is {money(dear_delivery(d))} extra.' if dear_delivery(d) else ''
        out.append((
            f"{n}. Usually {usual}. Now it's {now} at {shop}. You save {less}.",
            f"{n}. {shop} has it for {now}, down from its usual {usual}. That's {less} less.",
            f"And {n}, {now} at {shop}. It usually costs {usual}, so you keep {less}.")[i % 3] + box)
    return out
