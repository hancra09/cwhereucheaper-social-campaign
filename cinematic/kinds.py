"""Which model fits a deal name. Anything unclear gets a plain parcel, never a wrong product."""
import datetime as dt
import hashlib
import re

NOT_THE_ITEM = re.compile(r'\b(compatible|accessor|spare|replacement|attachment|nozzle|lance|hose|liners?|cover|case|stand|bracket|cable|holder|for iphone|kit)\b', re.I)
# Sold on their own, although their names hold a word from the list above.
CLEAR = [
    (r'\b\d+ ?m\b.*\b(pressure )?washer hose', 'hose', {}),
]
KINDS = [
    (r'\bpressure (washer|cleaner)', 'pressure_washer', {}),
    (r'\bwasher dryer|washing machine|front loader', 'washer', {}),
    (r'\blopper\b', 'lopper', {}),
    (r'\bair ?fryer', 'air_fryer', {}),
    (r'\bkettle\b', 'kettle', {}),
    (r'\bpower ?bank|portable charger', 'power_bank', {}),
    (r'\b(dualsense|xbox|gamepad|wireless) .*controller', 'controller', {}),
    (r'\btoothpaste|colgate (triple|total|optic white|max)(?!.*brush)', 'tube', {}),
    (r'\bwashing liquid|laundry (liquid|detergent)|auto liquid|fabric softener', 'jug', {}),
    (r'\bdishwashing liquid', 'jug', {'words_': ('DISH', 'LIQUID'), 'color': (.02, .36, .06)}),
    (r'\bbrown sugar', 'bag', {'words_': ('BROWN', 'SUGAR'), 'color': (214, 160, 92), 'ink': (74, 36, 10), 'band': (120, 62, 22)}),
    (r'\bsugar\b', 'bag', {'words_': ('WHITE', 'SUGAR')}),
    (r'\brice\b', 'bag', {'words_': ('RICE',)}),
    (r'\bwashing powder', 'bag', {'words_': ('WASHING', 'POWDER'), 'color': (20, 70, 170), 'ink': (255, 255, 255), 'band': (232, 23, 93)}),
    (r'\bdog food', 'bag', {'words_': ('DOG', 'FOOD'), 'color': (120, 32, 30), 'ink': (255, 240, 214), 'band': (240, 180, 60), 'h': 2.6}),
    (r'\bcat food|whiskas', 'bag', {'words_': ('CAT', 'FOOD'), 'color': (88, 46, 140), 'ink': (255, 255, 255), 'band': (255, 200, 40)}),
    (r'\b(vitamin|ashwagandha|tablets|capsules|supplement)', 'pill_bottle', {}),
    (r'\b(instant )?coffee\b', 'jar', {}),
    (r'\bnappies|nappy', 'nappies', {}),
    (r'\benergy drink|cool ?drink|\bcans?\b', 'can', {}),
]


# Models that can take the colour named in the deal, so a black item is never shown orange.
COLOURS = {'black': (.014, .015, .018), 'red': (.36, .008, .020), 'blue': (.010, .055, .36), 'white': (.80, .81, .84), 'green': (.012, .20, .05),
           'pink': (.70, .10, .30), 'purple': (.12, .03, .34), 'yellow': (.80, .42, .010), 'grey': (.16, .17, .19), 'silver': (.42, .43, .46)}


# 27 Dec 2026: "KÄRCHER Pressure Washers Trigger", R431 for the trigger handle, was shown as a whole pressure washer.
# So a drawn model needs a name that is only the product itself. One word for a part, an extra or another thing that
# shares the word (coffee machine, dishwasher tablets, watering can) and nothing is drawn.
ITSELF = re.compile(r'\bpressure (?:washer|cleaner)\b|\bportable charger\b|\bwashing machine\b|\bdishwashing liquid\b', re.I)
SOMETHING_ELSE = re.compile(
    r'\b(triggers?|guns?|handles?|grips?|brush(es)?|filters?|adapt[eo]rs?|connectors?|couplings?|valves?|seals?|o-?rings?|pumps?|belts?|motors?|elements?|'
    r'switch(es)?|knobs?|doors?|drums?|trays?|baskets?|racks?|lids?|jugs?|bases?|remotes?|charg(ers?|ing)|docks?|batter(y|ies)|skins?|stickers?|decals?|straps?|'
    r'sleeves?|pouch(es)?|parts?|trolleys?|paper|parchment|wands?|extensions?|pipes?|foam|detergents?|shampoo|cleaners?|descal\w*|mats?|pads?|wheels?|thumb\w*|'
    r'machines?|makers?|cookers?|grinders?|plungers?|frothers?|mugs?|cups?|bowls?|tables?|openers?|dispensers?|squeezers?|bins?|pods?|watering|trash|garbage|'
    r'rubbish|jerry|dishwashers?|toilets?|pools?|dentures?|scoops?|containers?|canisters?|toys?|costumes?|books?|cakes?|vinegar|noodles?|for (your|the|all)|fits?)\b', re.I)
# Soaps are named after their job, so these words belong to them.
SOAPS = re.compile(r'\b(detergents?|dishwashing|machines?)\b', re.I)


# Since 30 Dec 2026 a price on our pages is two pieces: one for screen readers ("R45") and one drawn with small cents.
SPLIT_PRICE = re.compile(r'<span class="p">\s*<span class="sr">\s*(R[^<]*?)\s*</span>\s*<span aria-hidden="true">(?:(?!</?span).)*</span>\s*</span>', re.S)


def whole_prices(page):
    """The same page with every price in one piece, <strong>R45</strong>, as it was before."""
    return SPLIT_PRICE.sub(r'<strong>\1</strong>', page.replace('&nbsp;', ' ').replace('\u00a0', ' '))


# Easy to take for more than it is: a part or extra, or a battery tool whose name doesn't say if the battery is in the box.
PART = re.compile(r'\b(triggers?|spares?|replacements?|accessor\w*|attachments?|nozzles?|lances?|compatible|liners?|covers?|cables?|adapt[eo]rs?|chargers?|'
                  r'filters?|belts?|seals?|valves?|blades?|brackets?|for iphone)\b', re.I)


# What a viewer would call it, whatever the brand or size: two of the same within a week feel like the same film.
THINGS = [
    # First, because their names also say milk, rice or cream (31 Dec 2026: two flavours of one chocolate were planned for two mornings in a row)
    ('sweets', r'chocolates?\b|\bsweets\b|biscuits?|\bcookies\b|\bcrisps\b|\bchips\b'), ('gym food', r'creatine|\bwhey\b|protein (powder|shake|bar)'),
    ('pressure washer', r'pressure (washer|cleaner)|k[aä]rcher|washer hose'), ('garden cutter', r'lopper|pruner|pruning|secateur|shears|hedge trimmer'),
    ('hair dryer', r'hair ?dryer'), ('hair styler', r'straightener|curling|hair ?styler'), ('shaver', r'clippers?|shavers?|razors?|trimmer'),
    ('laundry', r'washing (liquid|powder)|laundry|fabric (softener|conditioner)|auto(matic)? (washing )?(liquid|powder)|stain remov'),
    ('dishwashing', r'dish ?wash(ing|er) (liquid|tablets|powder)'), ('dishwasher', r'dishwasher'), ('toothpaste', r'toothpaste|colgate'),
    ('vitamins', r'vitamins?|supplement|ashwagandha|capsules'), ('fridge', r'fridge|refrigerator|freezer'),
    ('washing machine', r'washing machine|front loader|top loader|washer dryer|tumble dryer'), ('air fryer', r'air ?fryer'), ('kettle', r'kettle'),
    ('toaster', r'toaster'), ('microwave', r'microwave'), ('grinder', r'grinder|\bmill\b'), ('blender', r'blender|mixer|food processor'), ('coffee', r'coffee'),
    ('vacuum', r'vacuum'), ('iron', r'steam iron|\biron\b'), ('cooling', r'\bfans?\b|air ?con'), ('heater', r'heater'), ('tv', r'\btv\b|television'),
    ('gaming', r'dualsense|xbox|playstation|nintendo|gamepad|controller'), ('earphones', r'headphones?|ear ?buds?|earphones?|headset'), ('speaker', r'speaker|soundbar'),
    ('power bank', r'power ?bank|portable charger'), ('laptop', r'laptop|notebook|chromebook'), ('phone', r'smart ?phone|galaxy [asz]\d|iphone'), ('watch', r'watch'),
    ('nappies', r'nappies|nappy|diapers?'), ('wipes', r'wipes'), ('sugar', r'sugar'), ('rice', r'\brice\b'), ('cooking oil', r'(cooking|sunflower|canola|olive) oil'),
    ('maize meal', r'maize|mealie'), ('tea', r'\btea\b|rooibos'), ('milk', r'\bmilk\b'), ('pet food', r'(dog|cat|pet) food'), ('drinks', r'energy drink|cool ?drink|\bjuice\b|\bcola\b'),
    ('sunscreen', r'sun ?screen'), ('hair wash', r'shampoo'), ('skin care', r'lotion|\bcream\b|serum'), ('fragrance', r'perfume|deodorant|parfum|cologne'),
    ('shoes', r'shoes?|sneakers?|sandals?'), ('bag', r'backpack|school bag|handbag'), ('lunch box', r'lunch ?box'), ('cooler', r'cooler box'), ('gazebo', r'gazebo|\btents?\b'),
    ('screen', r'\bmonitor\b'), ('toilet paper', r'toilet (paper|rolls?)'), ('pillow', r'pillow'),
    ('glue gun', r'glue gun'), ('multi tool', r'multi[ -]?(purpose |function )?tool'), ('drill', r'\bdrill'), ('braai', r'braai'), ('hose', r'\bhose\b'),
]


def thing(name):
    return next((what for what, words in THINGS if re.search(words, name, re.I)), re.sub(r'[^a-z0-9]+', ' ', name.lower()).strip())


def alike(a, b):
    """The same product in another flavour, size or colour: at least three words, and half of the shorter name, are the same."""
    a, b = (set(re.findall(r'[a-z0-9]{3,}', n.lower())) for n in (a, b))
    return len(a & b) >= max(3, min(len(a), len(b)) / 2)


def easily_misread(name):
    return bool(battery_unsaid(name) or PART.search(ITSELF.sub(' ', name)))


# What a cordless tool comes with, read by hand on that shop's own page: (shop, name as on our page) -> words for the film.
IN_THE_BOX = {
    # Bosch's own South African page (28 Dec 2026): one battery pack, charged in 5 hours; the box list names the charger.
    ("Hirsch's", 'Bosch Cordless Handheld Vacuum Cleaner (Move Lithium 20Vmax Blue) - BHN20L'): 'battery and charger included',
}


def battery_unsaid(name):
    """A cordless tool whose name doesn't say if the battery is in the box. It is only filmed once somebody has read that (IN_THE_BOX)."""
    return bool(re.search(r'\b\d\dV\b|\bcordless\b', name, re.I) and not re.search(r'batter|tool only|bare|\bkit\b', name, re.I))


def only_the_product(name, kind):
    rest = ITSELF.sub(' ', name)
    if kind in ('jug', 'bag') and re.search(r'\bwash|\blaundry|\bauto\b|softener', name, re.I):
        rest = SOAPS.sub(' ', rest)
    return not SOMETHING_ELSE.search(rest)


def kind_for(name):
    for pattern, kind, options in CLEAR:
        if re.search(pattern, name, re.I):
            return kind, options
    if not NOT_THE_ITEM.search(name):
        for pattern, kind, options in KINDS:
            if re.search(pattern, name, re.I):
                if not only_the_product(name, kind):
                    return 'parcel', {}
                if kind in ('pressure_washer', 'controller'):
                    named = [c for c in COLOURS if re.search(r'\b' + c + r'\b', name, re.I)]
                    if len(named) == 1:
                        options = {**options, 'color': COLOURS[named[0]]}
                return kind, options
    return 'parcel', {}


# Shops and brands that are never posted about, kept as (length, fingerprint) of the name.
NEVER_POSTED = {(10, 'e26419b5a92f37c7bdc7332b')}


# Prices read before the time given here are never shown. Splush: our readings were about 13% too low (VAT left out),
# and on 28 Dec 2026 the owner took the shop off the website, so it stays out for good.
SAST = dt.timezone(dt.timedelta(hours=2))
WRONG_BEFORE = {'splush': dt.datetime(2099, 1, 1, tzinfo=SAST)}


def wrong_reading(shop, read_at):
    """True when we know this shop's price was read wrongly at that time."""
    repaired = WRONG_BEFORE.get(re.sub(r'\.co\.za$', '', shop.strip().lower()))
    return bool(repaired and (read_at is None or read_at < repaired))


def fingerprint(name):
    return hashlib.sha256(name.lower().encode()).hexdigest()[:24]


def never_posted(*words):
    """True when one of those names stands anywhere in the words, also inside a longer word or a web address."""
    for token in set(re.findall(r'[a-z]+', re.sub(r"['\u2019]", '', ' '.join(str(w) for w in words).lower()))):
        for size, mark in NEVER_POSTED:
            if any(fingerprint(token[i:i + size]) == mark for i in range(len(token) - size + 1)):
                return True
    return False
