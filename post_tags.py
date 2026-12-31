"""Search words and hashtags for the 08:00 deals post (owner, 24 Dec 2026: reach more of the shoppers the site is for).

They follow the deals in the film: the product type and the shop of the first one. A type is only named when
the deal's own name says it clearly. Limits: Instagram and TikTok allow five hashtags on a post. Every post carries five (see five()).
"""
import re

from cinematic.kinds import NOT_THE_ITEM, never_posted

# Name of the deal -> the plain words shoppers use. The first match counts. Anything else has no type: never guess.
TYPES = [
    (r'\bdish ?washing liquid', 'dishwashing liquid'),
    (r'\bwashing liquid|\blaundry (liquid|detergent)|\bauto(matic)? (washing )?liquid', 'washing liquid'),
    (r'\bwashing powder', 'washing powder'),
    (r'\bfabric (softener|conditioner)', 'fabric softener'),
    (r'\btoothpaste', 'toothpaste'),
    (r'\bvitamin', 'vitamins'),
    (r'\bhair ?dryer', 'hair dryer'),
    (r'\bhair ?straightener', 'hair straightener'),
    (r'\bhair ?clippers?', 'hair clipper'),
    (r'\bair ?fryer', 'air fryer'),
    (r'\bkettle', 'kettle'),
    (r'\btoaster', 'toaster'),
    (r'\bmicrowave', 'microwave'),
    (r'\bwashing machine|\bfront loader|\btop loader', 'washing machine'),
    (r'\btumble dryer', 'tumble dryer'),
    (r'\bdishwasher\b(?! (tablets|salt|powder|rinse))', 'dishwasher'),
    (r'\bfridge', 'fridge'),
    (r'\bchest freezer|\bupright freezer', 'freezer'),
    (r'\bvacuum cleaner', 'vacuum cleaner'),
    (r'\bpressure washer', 'pressure washer'),
    (r'\bblender', 'blender'),
    (r'\b(smart|led|qled|oled|uhd)\b.*\btv\b|\btelevision', 'TV'),
    (r'\bdualsense\b.*\bcontroller', 'PS5 controller'),
    (r'\bheadphones', 'headphones'),
    (r'\bear ?buds', 'earbuds'),
    (r'\bpower ?bank', 'power bank'),
    (r'\blaptop\b(?! (bag|sleeve|backpack))', 'laptop'),
    (r'\bnappies|\bnappy\b', 'nappies'),
    (r'\bbaby wipes', 'baby wipes'),
    (r'\binstant coffee|\bcoffee beans|\bground coffee', 'coffee'),
    (r'\b(white|brown) sugar', 'sugar'),
    (r'\b(basmati|parboiled|long grain|jasmine) rice', 'rice'),
    (r'\b(cooking|sunflower|canola) oil', 'cooking oil'),
    (r'\bmaize meal', 'maize meal'),
    (r'\bdog food', 'dog food'),
    (r'\bcat food', 'cat food'),
    (r'\benergy drink', 'energy drink'),
    (r'\bsun ?screen', 'sunscreen'),
    (r'\bshampoo', 'shampoo'),
    (r'\bbody lotion', 'body lotion'),
    (r'\bschool shoes', 'school shoes'),
    (r'\bschool bag', 'school bag'),
    (r'\blunch ?box', 'lunch box'),
    (r'\bcooler box', 'cooler box'),
    (r'\bgazebo', 'gazebo'),
    (r'\blopper', 'garden tools'),
]


# Owner's research test, 26 Dec 2026: from 27 to 29 December every post carries its app's five most used hashtags instead of
# its own, and TikTok posts also the "Promotional content" label. Round 2, 30 December to 2 January: five trending hashtags that
# fit the kind of video (post-tags/round2-trending-30-dec-to-2-jan.md in the project files). From 3 January the hashtags are as before;
# the label stays on every TikTok post (campaign.native_metadata), because TikTok requires it for one's own business.
TEST_DAYS = ('20261227', '20261229')
TEST_TAGS = {'tiktok': '#fyp #foryou #foryoupage #viral #fyp\u30b7',
             'instagram': '#love #instagood #instagram #photooftheday #beautiful',
             'facebook': '#fyp #viral #reels #trending #love'}


ROUND2_DAYS = ('20261230', '20270102')
_DEALS = '#southafrica #shopping #deals #savingmoney #moneytips'
_SCHOOL = '#backtoschool #southafrica #lunchbox #schoollunch #momlife'
_ROAD = '#roadtrip #travel #summer #southafrica #newyear'
_PLANNER = '#newyear #newyear2027 #planner #2027planner #budgeting'
ROUND2_TAGS = {
    'susie': {'tiktok': '#newyear #funny #animation #relatable #tiktoksouthafrica', 'instagram': '#newyear #relatable #funny #animation #comedy',
              'facebook': '#newyear #funny #animation #relatable #comedy'},
    'deals': {'tiktok': '#tiktoksouthafrica #southafricatiktok #satiktok #savingmoney #moneytips', 'instagram': _DEALS, 'facebook': _DEALS},
    'dropclub': {'tiktok': '#backtoschool #tiktoksouthafrica #southafricatiktok #satiktok #lunchbox', 'instagram': _SCHOOL, 'facebook': _SCHOOL},
    'flask': {'tiktok': '#roadtrip #travel #tiktoksouthafrica #southafricatiktok #satiktok', 'instagram': _ROAD, 'facebook': _ROAD},
    'paperlane': {'tiktok': '#newyear #newyear2027 #planner #2027planner #tiktoksouthafrica', 'instagram': _PLANNER, 'facebook': _PLANNER},
}


def in_round2(tag):
    return ROUND2_DAYS[0] <= tag[:8] <= ROUND2_DAYS[1]


def in_test(tag):
    return TEST_DAYS[0] <= tag[:8] <= TEST_DAYS[1] or in_round2(tag)


def test_tags(service, tag, item=None):
    if not in_round2(tag):
        return TEST_TAGS.get(service, '') if in_test(tag) else ''
    item = item or {}
    kind, about = item.get('mix_kind'), f"{item.get('title')} {item.get('caption')}"
    if kind == 'dropclub' and re.search(r'\bflask\b', about, re.I):
        kind = 'flask'           # the school tags don't fit it
    tags = ROUND2_TAGS.get(kind, {}).get(service, '')
    if kind == 'susie' and not re.search(r'\bnew year', about, re.I):
        tags = tags.replace('#newyear', '#storytime')
    return tags


# Owner, 26 Dec 2026: "all videos need tags going forward", and "all videos need 5 tags". Where a post has fewer of its own, the
# tags of the same video on Instagram fill it up, then these.
FIVE_FROM = '20270103'
FILL = ('#Shopping', '#SaveMoney', '#Budgeting', '#SouthAfrica')


def five(own, item, tag):
    if tag[:8] < FIVE_FROM:
        return own
    out = own.split()
    for extra in (item.get('tags') or {}).get('instagram', '').split() + list(FILL):
        if len(out) < 5 and extra.lower() not in {x.lower() for x in out}:
            out.append(extra)
    return ' '.join(out)


def type_of(name):
    if NOT_THE_ITEM.search(name):
        return None
    return next((words for pattern, words in TYPES if re.search(pattern, name, re.I)), None)


def hashtag(words):
    parts = re.findall(r'\w+', re.sub(r"['\u2019]", '', words))
    tag = ''.join(p[0].upper() + p[1:] for p in parts)
    return '#' + tag if re.search(r'[A-Za-z]', tag) else ''


def shop_tag(shop):
    if never_posted(shop):
        return ''
    if shop.lower().startswith('amazon'):
        return '#AmazonSouthAfrica'
    return hashtag(re.sub(r'\([^)]*\)|\.co\.za\b|\.com\b', ' ', shop))


def for_deals(deals):
    """deals: name and shop of each deal, in the order the film shows them. Returns the search line and the tags."""
    types = [type_of(d['name']) for d in deals[:2]]
    if len(types) == 2 and all(types):
        line = types[0] if types[0] == types[1] else ' and '.join(types)
        search = f'{line[0].upper()}{line[1:]} specials South Africa'
    else:
        search = 'Best specials in South Africa'
    kind = hashtag(types[0]) if types and types[0] else ''
    data = '#DataDeals' if any(d.get('data') for d in deals) else ''        # Saturdays: people who search for data must find it
    shop = data or (shop_tag(deals[0]['shop']) if deals else '')
    rows = {'instagram': ['#Specials', '#SaveMoney', kind, shop, '#SouthAfrica'],
            'facebook': ['#Specials', data or kind, '#SouthAfrica'],
            'tiktok': ['#Specials', data or '#SaveMoney', kind, '#SouthAfrica', '#CWhereUCheaper']}
    return {'search': search, 'question': 'Would you buy it?' if len(deals) == 1 else 'Which one would you buy?', 'tags': {k: ' '.join(dict.fromkeys(x for x in v if x)) for k, v in rows.items()}}
