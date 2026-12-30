"""Products TikTok doesn't let anybody market, so they stay out of our TikTok films only.

30 Dec 2026: TikTok took down the 08:00 film that opened with creatine powder. The owner, the same day: "Yes, both" to keeping
products TikTok bans out of our TikTok films. Facebook, Instagram and the website don't change.

The list is TikTok's own, read on 30 Dec 2026 (its version of 25 Sep 2026):
https://www.tiktok.com/creator-academy/en/article/regulated-goods-on-tiktok
Every line below names the part of that list it stands for. TikTok doesn't name vitamins and other supplements; they are here
because they are sold beside the banned ones and nobody can see where TikTok draws the line.
"""
import re

LIST = [
    ('weight loss or muscle gain', r'creatine|whey|casein|protein (powder|shakes?|isolate|blend)|mass gainer|weight gainer|bcaas?|amino acids?|pre-?workout|'
                                   r'fat[- ]?burn\w*|slimming|weight[- ]?(loss|management)|diet (pills?|shakes?|tea|drops)|detox (tea|pills?)|appetite|garcinia|'
                                   r'keto (pills?|gummies|capsules)|meal replacement|testosterone|steroids?|ashwagandha'),
    ('vitamins and supplements', r'vitamins?|multi-?vitamins?|supplements?|capsules?|caplets|gummies|probiotics?|omega[- ]?3|fish oil|magnesium|zinc|iron tablets|collagen (powder|peptides?)|'
                                 r'effervescent|berocca|centrum|turbovite|bioplus|immune (booster|support)'),
    ('medicines', r'medicines?|medication|medicated|tablets for|pain ?(killers?|relief|reliever)|paracetamol|panado|ibuprofen|nurofen|aspirin|disprin|grand-?pa|compral|myprodol|'
                  r'syndol|codeine|antibiotics?|anti-?histamines?|allergex|allergy|cough|cold (and|&) flu|flu remedy|corenza|med-?lemon|vicks|strepsils|throat lozenges?|'
                  r'antacids?|gaviscon|rennie|eno\b|laxatives?|imodium|rehydrat|worm(ing| treatment)|de-?worm\w*|antifungal|ointment|eye drops|nasal spray|'
                  r'homeopath\w*|herbal remedy|sleeping (pills?|tablets)|melatonin'),
    ('alcohol', r'alcoholic|beers?|lager|\bales?\b|stout|ciders?|wines?|champagne|prosecco|\bmcc\b|merlot|shiraz|pinotage|chardonnay|sauvignon|cabernet|chenin|'
                r'whisk(e)?ys?|bourbon|vodka|\bgins?\b|brandy|cognac|\brums?\b|tequila|liqueurs?|\bspirits\b|absinthe|amarula|jagermeister|hunters dry|savanna dry|castle lite|heineken'),
    ('tobacco, vapes and gas canisters', r'tobacco|cigarettes?|cigars?|cigarillos?|vapes?|vaping|vaporizers?|e-?cig\w*|e-?liquids?|nicotine|iqos|snus|\bsnuff\b|hookahs?|hubbly|shisha|'
                                         r'rolling papers?|nitrous|cream chargers?|whippets?|compressed air (can|canister|duster)s?|air dusters?|poppers'),
    ('drugs', r'cannabis|cbd\b|thc\b|marijuana|dagga|hemp|bongs?\b|weed pipe|kratom|magic mushrooms?'),
    ('guns and other weapons', r'guns?|rifles?|pistols?|revolvers?|firearms?|ammo|ammunition|bullets?|airsoft|pellets? (?=.*(gun|rifle))|holsters?|silencers?|crossbows?|slingshots?|'
                               r'catapults?|daggers?|swords?|katanas?|machetes?|batons?|tasers?|pepper ?spray|knuckle ?dusters?|nunchucks?|throwing stars?|'
                               r'(hunting|tactical|combat|flick|butterfly|throwing|pocket|folding|survival) (knife|knives)'),
    ('fireworks and explosives', r'fireworks?|fire ?crackers?|sparklers?|flares?|gunpowder|explosives?|smoke bombs?'),
    ('gambling and mystery boxes', r'lotto|lottery|powerball|scratch ?cards?|casino|roulette|poker|betting|slot machine|mystery (box|bag|pack|gift|prize)(es|s)?|blind (box|bag)(es|s)?|'
                                   r'surprise (box|bag|egg)(es|s)?|lucky (dip|packet|draw)s?|loot ?box(es)?|v-?bucks|robux|fifa points|fc points'),
    ('fake goods and documents', r'replicas?|counterfeit|knock-?offs?|first copy|fake (money|notes|currency|id)|prop money'),
    ('followers and likes', r'(buy|extra|real|\d+k?) (followers|likes)'),
    ('live or endangered animals', r'live (fish|animals?|birds?|chicks|chickens?|bait|worms?|insects?|crickets|reptiles?|snakes?)|rhino horn|elephant ivory|pangolin|shark fin|'
                                   r'(crocodile|python|snake|zebra|leopard) (skin|leather|hide)'),
    ('hazardous materials', r'poisons?|pesticides?|insecticides?|herbicides?|weed ?killers?|rodenticides?|rat (kill\w*|bait|pellets)|insect killers?|doom\b|hydrochloric|sulphuric|'
                            r'muriatic|pool acid|battery acid|caustic soda|methylated|paraffin|'
                            r'(lp )?gas (cylinders?|refills?|cartridges?|canisters?)|butane|asbestos|mercury'),
    ('high-risk money offers', r'forex|crypto\w*|bitcoin|binary options|payday loans?|loans?\b|investment scheme'),
    ('needles and treatments', r'botox|(lip|dermal) fillers?|hyaluron pens?|micro-?needl\w*|derma ?-?(rollers?|pens?)|syringes?|injections?|injectables?|tattoo (gun|machine|kit)s?'),
    ('sex toys', r'sex toys?|adult toys?|vibrators?(?! plate)|dildos?'),
    ('hate symbols', r'swastika|nazi|confederate'),
]
# Harmless things whose names hold one of those words. They are taken out of the name before it is read.
HARMLESS = re.compile(
    r'\b((hot |cordless |mini )*(glue|massage|muscle|heat|spray|water|nerf|toy|bubble|nail|staple|caulking|grease|foam|paint|temperature|infrared|thermometer|silicone|washer|trigger|'
    r'pressure washer|blow|air blow|tyre inflator|solder(ing)?|price|label|tagging|gel) guns?|gun safes?|guns? n\W* roses|'
    r'(ginger|root) beer|(wine|beer|gin|whisk(e)?y|champagne|brandy) (glass(es)?|mugs?|racks?|coolers?|fridges?|openers?|stoppers?|goblets?|flutes?|tumblers?|bucket|bottle openers?|decanters?|cellar)|'
    r'(red|white|rice|apple cider|cider|wine|spirit|malt) (wine )?vinegar|(beer|wine|rum|brandy|whisky)[- ](batter|gums?|and raisin|sauce|cake)|rum (&|and) raisin|'
    r'cream crackers?|christmas crackers?|cotton gin|spirit levels?|'
    r'(magnesium|zinc) (alloy|wheels?|frame|roof\w*|plated|coated|bucket)|zinc[- ](plated|alloy|coated)|'
    r'(laundry|washing|detergent|dishwasher|dishwashing|coffee|nespresso|dolce gusto|bleach|cleaning) (\w+ )?capsules?|capsules? (for|compatible)|(\w+ )?coffee capsules?|capsule (coffee )?machines?|'
    r'(charcoal|activated carbon|wood|pine|heating|braai|dog|cat|chicken) pellets?|cold (press|brew)\w*|sword ?fish|bullet blenders?|nutri ?bullets?|nutribullet|'
    r'air compressors?|foam rollers?|hemp seeds?|protein (bars?|balls?|bread|snack)|poker table lamp|flared|bell bottom flares?|'
    r'allergy[- ](free|tested)|anti-?allergy (pillows?|duvets?|covers?)|(hypo-?)?allergenic|medicine (balls?|cabinets?)|'
    r'freddie mercury|mercury (planet|marine)|doom (eternal|slayer|patrol|64)|champagne[- ](gold|colou?red|colou?r|pink|beige|tones?)|'
    r'(ariel|omo|skip|surf|sunlight|maq|persil|tide|finish)\b.*?capsules?|(washers?|cleaning|hose|spray|car wash)\b.*?\bguns?)\b', re.I)
_LIST = [(why, re.compile(r'\b(?:' + words + r')(?!\w)', re.I)) for why, words in LIST]


def banned(*words):
    """The part of TikTok's list this product or text falls under, or None."""
    text = HARMLESS.sub(' ', ' '.join(str(w or '') for w in words))
    return next((why for why, pattern in _LIST if pattern.search(text)), None)


def banned_in(plan):
    """{name: reason} for the deals of a film that TikTok doesn't allow."""
    return {d['name']: banned(d['name']) for d in plan.get('deals', []) if not d.get('data') and banned(d['name'])}
