"""One data deal a week in the 08:00 film (owner's yes, 25 Dec 2026).

Every Saturday one of the three deals is prepaid data. It is the first box on our own data deals page: the cheapest
we found for that amount and time. The page is read again every Thursday, so on Saturday the price is two days old at most.
A price that is older, missing or changed is left out, and the film shows three shop deals as on other days.
"""
import datetime as dt
import html
import re
import urllib.request

import kinds

PAGE = 'https://www.cwhereucheaper.co.za/data-deals'
SHOWN = 'cwhereucheaper.co.za/data-deals'
FIRST, WEEKDAY = dt.date(2026, 12, 26), 5                     # Saturdays
OLDEST = 2                                                     # days between the price check and the post
NOT_READ_AGAIN = ('telkom', 'cell c', 'melon mobile')          # their prices are not checked every week, so they can't be filmed
NEEDS = [(5, 'week'), (20, 'month'), (50, 'month'), (1, 'day'), (5, 'month'), (1, 'week'), (1, 'month'), (100, 'month'), (20, 'week'), (2, 'month'), (10, 'month')]
SAST = dt.timezone(dt.timedelta(hours=2))


def fetch(gb, span):
    req = urllib.request.Request(f'{PAGE}?gb={gb}&for={span}', headers={'User-Agent': 'CWhereUCheaper-social/1.0 cwuc-check'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment)).replace('\u00a0', ' ')).strip()


def parse(page, gb, span):
    """The deal in the first box, or None when anything the film needs is missing."""
    box = re.search(r'<h2>([^<]*)</h2>\s*<section class="win">(.*?)</section>', page, re.S)
    if not box or text(box.group(1)).lower() != f'cheapest {gb}gb for a {span}':
        return None
    name, price = (text((re.search(rf'<p class="{c}">(.*?)</p>', box.group(2), re.S) or [0, ''])[1]) for c in ('name', 'cost'))
    facts = {text(a).lower(): text(b) for a, b in re.findall(r'<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', box.group(2), re.S)}
    named = re.fullmatch(r'(.+?) (\d+(?:\.\d+)?(?:GB|MB))', name)          # "6GB, bought twice" is not one deal
    try:
        checked = dt.datetime.strptime(facts.get('price checked', ''), '%d %B %Y').date()
    except ValueError:
        return None
    each, lasts, needs = (facts.get(k, '') for k in ('price for each gb', 'how long it lasts', 'what you need'))
    if not named or not re.fullmatch(r'R\d[\d ]*(?:\.\d\d)?', price) or not each.startswith('R') or not lasts or not needs:
        return None
    more = [x for x in map(text, re.findall(r'</dl>\s*<p>(.*?)</p>', box.group(2), re.S)) if x]
    return {'data': True, 'name': name, 'shop': named.group(1), 'amount': named.group(2), 'price_label': price, 'each': each, 'lasts': lasts,
            'needs': needs, 'more': more[0] if more else '', 'need': [gb, span],
            'checked': dt.datetime.combine(checked, dt.time(12), SAST).isoformat(),
            'dry': True, 'plinth': 1.2, 'kind': 'data_phone', 'options': {'amount': named.group(2), 'lasts': lasts if re.fullmatch(r'\d+ days?', lasts) else ''}}


def usable(deal, day):
    age = (day - dt.datetime.fromisoformat(deal['checked']).date()).days
    return 0 <= age <= OLDEST and deal['shop'].lower() not in NOT_READ_AGAIN and not kinds.never_posted(deal['shop'], deal['name'])


def on(day):
    return day >= FIRST and day.weekday() == WEEKDAY


def choose(day, before, read=fetch):
    """before: the networks of the last Saturdays, newest first. Never last week's network; the longest rested one is best."""
    if not on(day):
        return None
    best = None
    for gb, span in NEEDS:
        try:
            deal = parse(read(gb, span), gb, span)
        except OSError as e:
            print('data deals page not read:', type(e).__name__)
            return None
        if not deal or not usable(deal, day) or deal['shop'] in before[:1]:
            continue
        rest = before.index(deal['shop']) if deal['shop'] in before else 99
        if rest == 99:
            return deal
        if best is None or rest > best[0]:
            best = (rest, deal)
    return best[1] if best else None


def still_true(deal, day, read=fetch):
    try:
        now = parse(read(*deal['need']), *deal['need'])
    except OSError:
        return False
    return bool(now) and usable(now, day) and all(now[k] == deal[k] for k in ('name', 'price_label', 'lasts', 'needs'))


# ------------------------------------------------------------------ words
def amount_said(amount):
    n, unit = re.fullmatch(r'([\d.]+)(GB|MB)', amount).groups()
    return f"{n} {'gig' if unit == 'GB' else 'meg'}{'' if n == '1' else 's'}"


def wanted(deal):
    return f"{deal['need'][0]}GB for a {deal['need'][1]}"


def sim(deal):
    """'A Capitec Connect SIM' -> 'Capitec Connect SIM needed'."""
    needs = re.sub(r'\b(an?|and an?) (?=[A-Z])', lambda m: 'and ' if m.group(1).lower().startswith('and') else '', deal['needs'], flags=re.I)
    return needs[0].upper() + needs[1:] + ' needed'


def extra(deal):
    """'Also gives 50 minutes to any network.' -> 'Plus 50 minutes to any network'. Other notes stay as the page says them."""
    return re.sub(r'^Also gives ', 'Plus ', deal['more']).rstrip('.')


def lasting(deal):
    return ('Lasts ' + deal['lasts'][0].lower() + deal['lasts'][1:]) if not re.match(r'never', deal['lasts'], re.I) else 'Never expires'


def caption_line(deal):
    more = f' {extra(deal)}.' if deal['more'] else ''
    return (f"Data: {deal['name']}, {deal['price_label']}. {lasting(deal)}.{more} The cheapest {wanted(deal)} we found. {sim(deal)}.\n"
            f"More data deals: {SHOWN}. SIM cost not included.")


def say(deal, money):
    """The voice for the data deal. money: turns 45.0 into '45 rand'."""
    plus = re.fullmatch(r'Also gives (\d+ minutes) to any network\.', deal['more'])
    want = f"{amount_said(str(deal['need'][0]) + 'GB')} for a {deal['need'][1]}"
    has = '' if deal['amount'] == f"{deal['need'][0]}GB" else f" You get {amount_said(deal['amount'])}."
    also = ('an account and ' if ' account' in deal['needs'] else 'their app or website, and ' if 'app or website' in deal['needs']
            else 'their prepaid LTE plan and ' if 'LTE plan' in deal['needs'] else '')
    return (f"And data. The cheapest {want} we found is {money(float(re.sub('[R ]', '', deal['price_label'])))}, at {deal['shop']}."
            f"{has}{f' Plus {plus.group(1)} of calls.' if plus else ''} You need {also}their SIM.")


def reply(deal, price):
    """The same facts as say(), as the answer to 'what would you pay?'. price: in words."""
    said = say(deal, lambda _: '#')
    front = f"And data. The cheapest {amount_said(str(deal['need'][0]) + 'GB')} for a {deal['need'][1]} we found is #, at {deal['shop']}."
    assert said.startswith(front), said
    return f"{price.capitalize()}! The cheapest {amount_said(str(deal['need'][0]) + 'GB')} for a {deal['need'][1]} we found, at {deal['shop']}." + said[len(front):]


def panel(deal, stamp):
    """Words under the price: the same facts as on the page, nothing added."""
    rows = [f"Cheapest {wanted(deal)} we found", f"{lasting(deal)} · {deal['each']} for each GB"]
    if deal['more']:                 # one line of room: what keeps costing money comes before what is given away
        notes = [x.rstrip('.') for x in re.split(r'(?<=\.) ', deal['more'])]
        rows.append(re.sub(r'^Also gives ', 'Plus ', next((x for x in notes if x.startswith('Renews')), notes[0])))
    return rows + [f'{sim(deal)}, SIM cost not included'], f'{stamp} · Illustration'


def day_stamp(deal):
    t = dt.datetime.fromisoformat(deal['checked'])
    return f'checked {t.day} {t:%b}'
