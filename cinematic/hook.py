"""The hook and the rehooks of the 08:00 deals film (owner, 29 Dec 2026: "Should be done on all the videos").

The first picture asks a price question. After that every 5 to 8 seconds brings a new reason to stay: the answer, the
promise that the biggest saving comes last, a price to guess, a 3-2-1. Every question gets its answer, and every number is
one of the deal's own checked prices. This file decides the order, the words and how long a product waits for its price;
film.py renders those pictures and hook_film.py puts the film together.
"""
import datetime as dt
import math
import re

import data_deal
import lines

FROM = dt.date(2026, 12, 30)          # "Remake all the videos from today" (owner, 29 Dec 2026)
FPS, SHOT, PRICE_HIT = 24, 108, 46
REST = {'till': 29, 'market': 36, 'window': 36, 'studio': 28}      # the product has landed and no price can be seen yet
REDO = {'till': range(29, 44), 'studio': range(28, 57)}            # after a wait these pictures differ from the usual ones
LAST = SHOT - 1


def on(day, setting):
    return day >= FROM and setting in REST


# ------------------------------------------------------------------ the camera while a product waits
def camera(j, n, first):
    """(drift, (angle, closeness)) for waiting picture j of n. At both ends the speed is that of the pictures next to it."""
    u = (j + .5) / n
    if first:           # the film opens close to the product and swings round it
        s = (1 - min(1, (j + .5) / min(n, 44))) ** 2.6
        return -14 * (1 - math.exp(-(n - j) / 14)), (-.20 * s, .24 * s)
    s = math.sin(math.pi * u) ** 2
    return n * (u - 3 * u * u + 2 * u ** 3), (.05 * s, .13 * s)


def pictures(plan):
    """The pictures this film needs besides the usual ones: ('h0', j) waiting and ('r0', i) after the wait."""
    if not plan.get('hook'):
        return {}
    again = REDO.get(plan.get('setting'), ())
    return {d: [(f'h{d}', j) for j in range(n)] + [(f'r{d}', i) for i in again] for d, n in enumerate(plan['hook']['waits'])}


# ------------------------------------------------------------------ which deal comes when
def off(deal):
    return lines.rand(deal['usual']) - lines.rand(deal['price_label'])


def order(deals):
    """The biggest saving comes last. The film opens on the clearest price question: the biggest drop in per cent of the rest."""
    shops = sorted((d for d in deals if not d.get('data')), key=off)
    data = [d for d in deals if d.get('data')]
    if not shops:
        return deals
    last, rest = shops[-1], shops[:-1]
    rest.sort(key=lambda d: -off(d) / lines.rand(d['usual']))
    return rest[:1] + data + rest[1:] + [last]


# ------------------------------------------------------------------ numbers as people say them
ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = '- - twenty thirty forty fifty sixty seventy eighty ninety'.split()


def small(n):
    return ONES[n] if n < 20 else TENS[n // 10] + ('-' + ONES[n % 10] if n % 10 else '')


def number(n):
    """265 'two sixty-five', 1299 'twelve ninety-nine', 1200 'twelve hundred', 2300 'two thousand three hundred'."""
    if n < 100:
        return small(n)
    if n >= 100000:
        return str(n)
    if n >= 10000 or n % 1000 == 0:
        return small(n // 1000) + ' thousand' + (' ' + (('and ' if n % 1000 < 100 else '') + number(n % 1000)) if n % 1000 else '')
    head, rest = small(n // 100), n % 100
    if rest >= 10:
        return f'{head} {small(rest)}'
    if n > 2000:
        head = f'{small(n // 1000)} thousand' + (f' {ONES[n // 100 % 10]}' if n // 100 % 10 else '')
    return head + (' hundred' if n < 2000 or n // 100 % 10 else '') + (f' and {ONES[rest]}' if rest else '')


def near(value):
    """The nearest rand, for the question only: the exact price stands on the screen."""
    return number(round(value))


def exact(value):
    """'two sixty-five rand', 'four hundred and three rand ninety-three', 'twelve thousand rand' for R11 999.99."""
    whole, cents = divmod(round(value * 100), 100)
    if cents == 99:           # R11 999.99 is said as people say it; the screen shows the cent
        return f'{number(whole + 1)} rand'
    return f'{number(whole)} rand' + (f' {small(cents)}' if cents else '')


def saved(deal):
    """'forty rand', 'over eighty-four rand', 'almost thirty rand': never more than it is."""
    s = round(off(deal), 2)
    whole = int(s)
    if s - whole >= .9 and s != whole:
        return f'almost {number(whole + 1)} rand'
    return ('' if s == whole else 'over ') + f'{number(whole)} rand'


def rands(value):
    """R2 300 or R29.85 for the screen."""
    whole, cents = divmod(round(value * 100), 100)
    return 'R' + f'{whole:,}'.replace(',', ' ') + (f'.{cents:02d}' if cents else '')


ROUND = (20, 30, 50, 75, 100, 150, 200, 250, 300, 400, 500, 600, 750, 1000, 1250, 1500, 2000, 2500, 3000, 4000, 5000, 7500, 10000, 12500, 15000, 20000, 25000, 30000)


def border(price):
    """A round number not far from the price, for 'more or less than R200?'. None when there is no fair one."""
    fair = [r for r in ROUND if .72 <= r / price <= .94 or 1.06 <= r / price <= 1.35]
    return min(fair, key=lambda r: abs(math.log(r / price))) if fair else None


# ------------------------------------------------------------------ the words
def script(plan):
    """What is asked, shown and said for every deal, in the plan's order."""
    deals, day = plan['deals'], dt.date.fromisoformat(plan['day']).toordinal()
    n, out = len(deals), []
    for i, d in enumerate(deals):
        last = i == n - 1 and not d.get('data')
        name = d['amount'] + ' of data' if d.get('data') else lines.spoken_name(d['name'])
        if i == 0 and not d.get('data'):
            low, high = lines.rand(d['price_label']), lines.rand(d['usual'])
            pair = [(low, d['price_label']), (high, d['usual'])][::1 if day % 2 else -1]       # the answer isn't always on the same side
            s = {'kind': 'two', 'tags': [p[1] for p in pair], 'ask': f'{near(pair[0][0]).capitalize()}, or {near(pair[1][0])} today?',
                 'line': 'What does it cost today?'}
            if n == 1:
                s['count'] = True
        elif last:
            open_ = ('Last one.', 'And here it is.', 'Now the big one.')[day % 3 if n > 2 else 0]
            s = {'kind': 'count', 'count': True, 'line': 'And today’s price is…', 'usual': d['usual'],
                 'ask': f'{open_} Usually {exact(lines.rand(d["usual"]))}. Today?'}
        else:
            price = lines.rand(d['price_label'])
            b = None if d.get('data') or day % 2 else border(price)
            if b:
                s = {'kind': 'border', 'border': rands(b), 'line': f'More or less than {rands(b)}?', 'verdict': 'More!' if price > b else 'Less!',
                     'ask': f'Next one. More, or less than {"one hundred and fifty" if b == 150 else number(b)} rand?'}
            else:
                s = {'kind': 'guess', 'line': 'What would you pay?', 'ask': 'Next one. What would you pay for this?' if not d.get('data') else f'Next one. {name}. What would you pay?'}
                if i == 0:
                    s['ask'] = f'What would you pay for {name}?'
        s['answer'] = answer(d, name, i, last, s)
        out.append(s)
    return out


def answer(d, name, i, last, s):
    if d.get('data'):
        return data_deal.reply(d, exact(lines.rand(d['price_label'])))
    price, shop = exact(lines.rand(d['price_label'])), d['shop']
    box = ' Tool only: the battery is sold separately.' if 'tool only' in d.get('total', '').lower() else ''
    box += f' Plus {number(int(lines.dear_delivery(d)))} rand delivery.' if lines.dear_delivery(d) else ''
    said = f"{(s.get('verdict') or '') + ' ' if s.get('verdict') else ''}{price.capitalize()}! {name}, at {shop}."
    more = f' You save {saved(d)}.' if last else f' {saved(d).capitalize()} less than usual.' if i == 0 else f' It usually costs {exact(lines.rand(d["usual"]))}.'
    # the saving also stands on the screen, so a long name goes without it here
    return said + (more if seconds(said + more + box) <= LONGEST + 1.6 * last else '') + box


def tease(plan):
    """The promise after the first deal, or None. Only when it is true."""
    deals = plan['deals']
    if len(deals) < 2 or deals[-1].get('data'):
        return None
    last, day = deals[-1], dt.date.fromisoformat(plan['day']).toordinal()
    shops = [d for d in deals if not d.get('data')]
    if len(shops) > 1:
        if any(off(d) >= off(last) for d in shops[:-1]):
            return None
        said = (f'The biggest saving comes last: {saved(last)}.', f'Wait for the last one. It saves you {saved(last)}.')[day % 2]
        return {'say': said, 'top': 'The biggest saving comes last', 'big': rands(off(last)) + ' off'}
    return {'say': f'The last one saves you {saved(last)}.', 'top': 'Still to come', 'big': rands(off(last)) + ' off'}


def end(plan):
    n = len(plan['deals'])
    return 'Which one would you buy? Check before you buy.' if n > 1 else 'Would you buy it? Check before you buy.'


# ------------------------------------------------------------------ how long a product waits for its price
SPEED = 18.5            # letters a second of this voice at the speed we use, measured on 29 Dec 2026
LONGEST = 5.4           # seconds an answer may take before it drops the part that also stands on the screen
BEAT, COUNT = 15, 3     # 3-2-1: one every 15 pictures


def seconds(said):
    """About how long the voice needs. hook_film.py measures the real voice and fits the picture to it."""
    stops = len(re.findall(r'[.?!:](?:\s|$)', said))
    return len(said) / SPEED + .22 * max(0, stops - 1)


def waits(plan):
    """How many waiting pictures to render for each deal."""
    out = []
    for i, s in enumerate(script(plan)):
        lead = 0 if i == 0 else REST[plan['setting']] - 6            # a later product rides in while the voice already asks
        need = .1 + seconds(s['ask']) + .15 + (BEAT * COUNT / FPS if s.get('count') else 0) - (PRICE_HIT - REST[plan['setting']]) / FPS
        out.append(max(50 if i == 0 else 20, min(120, math.ceil(need * FPS) - lead)))
    return out


def add(plan):
    """Turn a chosen plan into one with a hook, in place."""
    plan['deals'] = order(plan['deals'])
    plan['hook'] = {'version': 1, 'waits': []}
    plan['hook']['waits'] = waits(plan)
    return plan
