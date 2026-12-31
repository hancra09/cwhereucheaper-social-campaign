import contextlib
import datetime as dt
import re
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import campaign as C
import daily_mix as D
import film_swap as F
import tiktok

sys.path.insert(0, str(Path(__file__).parent / 'cinematic'))
import data_deal  # noqa: E402
import hook  # noqa: E402
import kinds  # noqa: E402
import lines  # noqa: E402
import pick  # noqa: E402

NOW = dt.datetime(2026, 12, 23, 15, 40, tzinfo=C.SAST)
# A made-up shop stands in for the names that are never posted about.
kinds.NEVER_POSTED.add((10, kinds.fingerprint('hiddenshop')))


def card(name, price, shop, usual, below=10, when='checked today, 13:17', extra=''):
    return (f'<article class="h3-deal"><span class="cd-label cd-real">Real deal</span><h3>{name}</h3><span class="pr"><strong>{price}</strong>'
            f'<span>at {shop}</span><span class="cd-was">Shop says it was R999</span></span><p>{below}% below its usual price of {usual} in our checks '
            f'since 2 Nov. We first saw {price} on 10 Dec.</p>{extra}<small>{price} + R75 delivery = R999 · {when}</small></article>')


def smaller(name, price, shop, usual, below, when='checked today, 13:17'):
    return (f'<article class="h3-deal"><span class="cd-label cd-smaller">Real, but smaller than advertised</span><h3>{name}</h3><span class="pr"><strong>{price}</strong>'
            f'<span>at {shop}</span><span class="cd-was">Shop says it was R499</span></span><p>The shop says 47% off. We found {below}%: it was usually {usual} '
            f'in our checks since 2 Nov. We first saw {price} on 18 Dec.</p><small>{price} + R75 delivery = R340 · {when}</small></article>')


PAGE = ''.join([
    card('Karcher K 2 Pressure Washer', 'R1 899', 'Makro', 'R2 199', 14, 'checked 21 Dec, 17:39'),
    card('Vitamin C Tablets', 'R42', 'Takealot', 'R69', 39),
    card('Colgate Triple Action Toothpaste', 'R33.25', 'Amazon.co.za', 'R55', 39),
    card('Selati White Sugar', 'R26.06', 'Amazon.co.za', 'R48.95', 46),
    card('Dualsense Red controller', 'R1 499.99', 'Hirsch&#x27;s', 'R1 699.99', 12),
    card('Thing', 'R10', 'Hiddenshop', 'R20', 50),
    card('Colgate Total', 'R134', 'Takealot', 'R175', 23, extra='<b>R89.01 cheaper at Amazon.co.za, delivery included</b>'),
])


class Film(unittest.TestCase):
    def deals(self):
        return pick.parse(PAGE, NOW)

    def test_only_proven_best_prices(self):
        names = [d['name'] for d in self.deals()]
        self.assertEqual(len(names), 5)
        self.assertNotIn('Thing', names)
        self.assertNotIn('Colgate Total', names)

    @patch.dict(kinds.WRONG_BEFORE, {'splush': dt.datetime(2026, 12, 26, 22, 0, tzinfo=kinds.SAST)})
    def test_prices_we_know_we_read_wrongly_are_skipped_until_read_again(self):
        now = dt.datetime(2026, 12, 27, 4, 36, tzinfo=C.SAST)
        for shop, when, kept in (('Splush', 'checked 26 Dec, 14:53', 0), ('Splush.co.za', 'checked yesterday, 21:59', 0),
                                 ('Splush', 'checked yesterday, 22:00', 1), ('Splush', 'checked today, 01:10', 1),
                                 ('Takealot', 'checked 26 Dec, 14:53', 1)):
            self.assertEqual(len(pick.parse(card('Gel Wax 125ml', 'R235', shop, 'R270', 13, when), now)), kept, (shop, when))

    def test_a_drop_smaller_than_the_shop_says_counts_with_our_own_numbers(self):
        now = dt.datetime(2026, 12, 28, 16, 45, tzinfo=C.SAST)
        page = smaller('Colgate Triple Action - 100ml x 12s', 'R265', 'Takealot', 'R349', 24)
        deal, = pick.parse(page, now)
        self.assertEqual((deal['price_label'], deal['usual'], deal['below'], deal['since']), ('R265', 'R349', 24, '2 Nov'))
        self.assertNotIn('499', str(deal))
        self.assertEqual([(d['usual'], d['save']) for d in D.parse_deals(page)], [('R349', 'R84 cheaper than usual')])

    def test_a_price_in_two_pieces_reads_the_same(self):
        # 30 Dec 2026: the website now writes a price once for screen readers and once drawn with small cents.
        def split(page):
            return re.sub(r'<span class="pr"><strong>(R[^<]*)</strong>', lambda m: '<span class="pr"><span class="p"><span class="sr">' + m.group(1).replace(' ', '\u00a0')
                          + '</span><span aria-hidden="true"><i>R</i>1<sup>00</sup></span></span>', page)
        self.assertIn('class="sr">R1\u00a0899<', split(PAGE))
        self.assertEqual(pick.parse(split(PAGE), NOW), self.deals())
        self.assertEqual(D.parse_deals(split(PAGE)), D.parse_deals(PAGE))
        self.assertGreater(len(D.parse_deals(PAGE)), 3)

    def test_a_page_whose_prices_cannot_be_read_says_so(self):
        with self.assertRaisesRegex(SystemExit, 'layout has changed'):
            pick.parse(PAGE.replace('<span class="pr">', '<span class="cost">'), NOW)

    def test_the_same_item_for_less_under_another_name_beats_the_deal(self):
        now = dt.datetime(2026, 12, 28, 19, 45, tzinfo=C.SAST)
        milk = smaller('Clover Ultra long life full cream milk 6 x 1L', 'R197', 'Takealot', 'R235', 16)
        for price, kept in (('R188', 0), ('R199', 1)):
            other = f'<article class="h3-deal"><h3>Clover Full Cream UHT Long Life Milk 1L x 6</h3><span class="pr"><strong>{price}</strong><span>at Takealot</span></span></article>'
            self.assertEqual(len(pick.parse(milk + other, now)), kept, price)

    def test_the_voice_says_how_many_are_in_the_pack(self):
        for name, said in (('Colgate Triple Action - 100ml x 12s', 'Colgate Triple Action, pack of 12'),
                           ('LG 10.5kg/7kg Washer Dryer Silver - F4V5RGP2T', 'LG 10.5 kilo Washer Dryer Silver'),
                           ('Clover Ultra long life full cream milk 6 x 1L', 'Clover Ultra long life full cream milk, pack of 6, 1 litre'),
                           ('Pritt Glue Stick 43g (3 Pack) - Non-Toxic Adhesive for School & Office Use', 'Pritt Glue Stick 43 gram, pack of 3')):
            self.assertEqual(lines.spoken_name(name), said)

    def test_splush_stays_out(self):
        now = dt.datetime(2026, 12, 28, 4, 36, tzinfo=C.SAST)
        self.assertEqual(pick.parse(card('Gel Wax 125ml', 'R235', 'Splush', 'R270', 13, 'checked today, 01:10'), now), [])

    def test_a_film_with_a_wrong_reading_is_not_true_any_more(self):
        now = dt.datetime(2026, 12, 27, 4, 36, tzinfo=C.SAST)
        plan = {'deals': [{'name': 'Gel Wax 125ml', 'price_label': 'R235', 'shop': 'Splush'}]}
        self.assertFalse(pick.still_true(plan, pick.parse(card('Gel Wax 125ml', 'R235', 'Splush', 'R270', 13, 'checked 26 Dec, 14:53'), now)))

    def test_promotional_label_survives_a_new_film_and_never_blocks_one(self):
        item, sent = {'title': 'T'}, []

        def buffer(_, v, refuse=()):
            meta = v['input']['metadata']
            sent.append(meta)
            if 'raise' in refuse and 'isBrandOrganic' in str(meta):
                raise RuntimeError('unknown field')
            return {'editPost': {'message': 'no'} if 'message' in refuse and 'isBrandOrganic' in str(meta) else {'post': {'id': 'x'}}}

        ai = {'isAiGenerated': True}
        for tag, service, refuse, want in (('20261227-early', 'tiktok', (), [{'tiktok': {**ai, 'isBrandOrganic': True}}]),
                                           ('20270103-am', 'tiktok', (), [{'tiktok': {**ai, 'isBrandOrganic': True}}]),
                                           ('20261227-early', 'facebook', (), [{'facebook': {'type': 'reel'}}]),
                                           ('20261227-early', 'tiktok', ('raise',), [{'tiktok': {**ai, 'isBrandOrganic': True}}, {'tiktok': ai}]),
                                           ('20261227-early', 'tiktok', ('message',), [{'tiktok': {**ai, 'isBrandOrganic': True}}, {'tiktok': ai}])):
            sent.clear()
            with patch.object(C, 'caption', return_value='c'), patch.object(C, 'buffer', side_effect=lambda q, v: buffer(q, v, refuse)):
                self.assertEqual(F.edit_post({'id': 'x'}, item, service, tag, 'u'), {'post': {'id': 'x'}})
            self.assertEqual(sent, want, (tag, service, refuse))

    def test_ask_the_shop_about_delivery_is_said(self):
        plain, ask = pick.parse(card('Kettle', 'R199', 'Takealot', 'R249') + card('Iron', 'R149', 'A Shop', 'R199', extra='<p>Ask this shop if it delivers to you</p>'), NOW)
        self.assertNotIn('ask the shop', plain['total'])
        self.assertTrue(ask['total'].endswith('ask the shop if it delivers to you'))
        self.assertNotIn('checked', ask['total'])

    def test_every_deal_gets_its_own_true_words(self):
        said = lines.lines_for(self.deals()[:3])
        self.assertEqual(len({x.split(' Delivery is')[0][-20:] for x in said}), 3)
        for d, line in zip(self.deals(), said):
            for part in (d['shop'], lines.money(lines.rand(d['price_label'])), lines.money(lines.rand(d['usual']))):
                self.assertIn(part, line)

    def test_saving_is_never_overstated(self):
        for now, usual, words in (('R147', 'R169.99', 'almost 23 rand'), ('R33.25', 'R45', 'over 11 rand'), ('R1 499.99', 'R1 699.99', '200 rand')):
            self.assertEqual(lines.saving({'price_label': now, 'usual': usual}), words)

    def test_a_long_name_is_cut_where_nothing_is_lost(self):
        belkin = ('Belkin USB-C Portable Charger 20000 mAh, 20K Power Bank with Type-C Input/Output and 2 Type-A Connections, '
                  'Includes Cable for iPhone, Galaxy, and More – Rose Gold')
        self.assertEqual(lines.screen_name(belkin), 'Belkin USB-C Portable Charger 20000 mAh, 20K Power Bank – Rose Gold')
        self.assertEqual(lines.spoken_name(belkin), 'Belkin Usb-c Portable Charger, 20000 milliamp hours')
        for name, shown in (('OMO Stain Removal Auto Washing Powder Detergent with Comfort Freshness and Long Lasting Scent 2kg', 'OMO Stain Removal Auto Washing Powder Detergent, 2kg'),
                            ("Nescafe Ricoffy Refill Instant Coffee Value Pack 800g | Nescafe Ricoffy's unique fresh taste | Enjoy this refill pack for great value",
                             'Nescafe Ricoffy Refill Instant Coffee Value Pack 800g')):
            self.assertEqual(lines.screen_name(name), shown)
        self.assertEqual(lines.spoken_name('Colgate Optic White Sparkling White Toothpaste, Value Pack - 2 X 75ml'), 'Colgate Optic White Sparkling White Toothpaste, pack of 2')
        self.assertNotIn('pack of', lines.spoken_name('Dell 24 SE2426H 24 Inch FHD IPS Monitor, 1920x1080, 144Hz Refresh Rate, HDMI, Panel Mount, Black'))
        for whole in ('Bosch Professional Cordless Combi Drill GSB 18V-55 with Two Speed Gearbox, Tool Only, Battery Not Included',
                      'Bosch Cordless Handheld Vacuum Cleaner (Move Lithium 20Vmax Blue) - BHN20L',
                      'High Pressure Washer Trigger Handle, Long Model for Home and Garden Use, replacement for Karcher K2 to K7'):
            self.assertIn(lines.screen_name(whole), (whole, whole.replace(' - BHN20L', '')))

    def test_names_sound_like_a_person(self):
        self.assertEqual(lines.spoken_name('PlayStation 5 Dualsense Cosmic Red controller - 10234798'), 'PS5 Dualsense Cosmic Red controller')
        self.assertEqual(lines.spoken_name('20M Washer Hose Accessories compatible with Karcher K2 K3'), '20 metre Washer Hose')
        self.assertEqual(lines.spoken_name('Selati White Sugar 1Kg'), 'Selati White Sugar, 1 kilo')
        self.assertEqual(lines.spoken_name('Moulinex 50gm Coffee Grinder - AR110830'), 'Moulinex 50 gram Coffee Grinder')

    def test_check_times_are_real_dates(self):
        by = {d['name']: d for d in self.deals()}
        self.assertTrue(by['Karcher K 2 Pressure Washer']['checked'].startswith('2026-12-21T17:39'))
        self.assertTrue(by['Vitamin C Tablets']['checked'].startswith('2026-12-23T13:17'))
        self.assertEqual(by['Vitamin C Tablets']['total'], 'R42 + R75 delivery = R999')

    def test_mix_of_shops_and_nothing_from_yesterday(self):
        used = {pick.key({'name': 'Colgate Triple Action Toothpaste'})}
        chosen = pick.choose(self.deals(), used, NOW)
        self.assertEqual(len({d['shop'] for d in chosen}), 3)
        self.assertNotIn('Colgate Triple Action Toothpaste', [d['name'] for d in chosen])
        # its price was checked more than 36 hours ago
        self.assertNotIn('Karcher K 2 Pressure Washer', [d['name'] for d in chosen])

    def test_most_rand_saved_opens_the_film(self):
        chosen = pick.choose(self.deals(), set(), NOW)
        savings = [pick.saved(d) for d in chosen]
        self.assertEqual(savings, sorted(savings, reverse=True))

    def test_the_voice_says_what_it_is_not_only_the_brand(self):
        import lines
        self.assertEqual(lines.spoken_name('Ryobi - Glue Gun In Carry Case - 80W'), 'Ryobi Glue Gun In Carry Case')
        self.assertEqual(lines.spoken_name('Kenwood HMP40.000GY The Go Collection Hand Mixer, Grey'), 'Kenwood The Go Collection Hand Mixer, Grey')
        self.assertEqual(lines.spoken_name('Samsung 470Lt French Door Refrigerator - RF49A5202B1/FA'), 'Samsung 470 litre French Door Refrigerator')

    def test_the_last_card_shows_the_days_the_prices_were_read(self):
        import lines
        self.assertEqual(lines.checked_on([{'checked': '2026-12-27T07:18:00+02:00'}, {'checked': '2026-12-27T01:38:00+02:00'}]), '27 Dec')
        self.assertEqual(lines.checked_on([{'checked': '2026-12-27T07:18:00+02:00'}, {'checked': '2026-12-26T17:45:00+02:00'}]), '26 Dec and 27 Dec')

    def test_white_print_on_a_pack_is_not_a_hole_but_a_handle_is(self):
        try:
            import numpy as np
            import photos
        except ImportError:
            self.skipTest('only where the pictures are made')
        rgb = np.full((200, 200, 3), 255, np.uint8)
        pack = np.zeros((200, 200), bool)
        pack[20:180, 20:180] = True
        pack[60:180, 40:90] = False         # a white console that reaches the bottom of the box
        pack[30:60, 120:170] = False        # an opening with the shop's own white behind it
        rgb[pack] = 20
        rgb[60:180, 40:90] = 243
        found = photos.white_print(pack, rgb)
        self.assertTrue(found[70:170, 45:85].all())
        self.assertFalse(found[30:60, 120:170].any())

    def test_a_film_with_a_repeat_or_room_for_a_strong_deal_is_made_again(self):
        def deal(name, shop, price, usual):
            return {'name': name, 'shop': shop, 'kind': 'parcel', 'options': {}, 'price_label': price, 'usual': usual, 'checked': NOW.isoformat()}
        dryer, paste, kettle, sugar = (deal('Wahl Hair Dryer', 'H', 'R399', 'R449'), deal('Colgate Toothpaste', 'T', 'R45', 'R65'),
                                       deal('Russell Hobbs Kettle', 'A', 'R299', 'R399'), deal('Brown Sugar', 'A', 'R44', 'R49'))
        better = lambda film, page: F.better_now({'deals': film}, page, set(), NOW, {'hair dryer': 4})
        self.assertTrue(better([dryer, paste], [dryer, paste]))
        self.assertTrue(better([paste], [paste, kettle, dryer]))
        self.assertFalse(better([paste], [paste, sugar, dryer]))                # nothing new and strong: the film stays
        self.assertFalse(better([paste, kettle], [paste, kettle, sugar]))

    def test_delivery_that_eats_up_the_saving_is_said_and_shown(self):
        paste = {'name': 'Colgate Total 12 Toothpaste - 75ml', 'shop': 'Takealot', 'price_label': 'R45', 'usual': 'R65', 'total': 'R45 + R75 delivery = R120'}
        self.assertEqual(lines.dear_delivery(paste), 75)
        self.assertTrue(lines.lines_for([paste])[0].endswith('You save 20 rand. Delivery is 75 rand extra.'))
        for total, usual in (('R45 + free delivery', 'R65'), ('R45 + R75 delivery = R120', 'R165'), ('R45 + delivery not confirmed (free if you collect in store)', 'R65')):
            self.assertEqual(lines.dear_delivery({**paste, 'total': total, 'usual': usual}), 0)

    def test_no_deal_holds_the_film(self):
        with self.assertRaises(SystemExit):
            pick.choose([], set(), NOW)

    def test_unclear_products_get_a_parcel(self):
        for name in ('Hose nozzle for pressure washer', 'Lopper replacement blade', 'Air fryer liners 100 pack', 'Garden chair'):
            self.assertEqual(kinds.kind_for(name)[0], 'parcel', name)
        self.assertEqual(kinds.kind_for('20M Washer Hose Accessories compatible with Karcher K2')[0], 'hose')
        self.assertEqual(kinds.kind_for('Ingco Long Pruning Lopper, 725 mm Size')[0], 'lopper')
        self.assertEqual(kinds.kind_for('PlayStation 5 Dualsense Cosmic Red controller')[0], 'controller')

    def test_a_part_or_another_thing_is_never_drawn_as_the_product(self):
        """27 Dec 2026: R431 for a trigger handle was shown as a whole pressure washer."""
        for name in ('KÄRCHER Pressure Washers Trigger', 'Karcher Pressure Washer Trigger Gun', 'Karcher Pressure Washer Detergent 1L', 'Air Fryer Paper 50 Pack',
                     'Philips Air Fryer Basket', 'Moulinex 50gm Black Coffee & Spice Grinder - AR110830', 'Nespresso Coffee Machine', 'Coffee Table Oak',
                     'Finish Dishwasher Tablets 30s', 'Rice Cooker 1.8L', 'Watering Can 10L', 'Washing Machine Cleaner', 'DualSense Charging Dock for Controller',
                     'Kettlebell 8kg', 'Coffee Capsules 10 Pack Pods', 'Toothpaste Dispenser', 'Sugar Bowl', 'Washing Machine Drum Belt'):
            self.assertEqual(kinds.kind_for(name)[0], 'parcel', name)
        for name, kind in (('Karcher K 2 Premium Pressure Washer Black', 'pressure_washer'), ('Karcher K2 Pressure Cleaner', 'pressure_washer'), ('Samsung 8kg Front Loader Washing Machine', 'washer'),
                           ('Philips 6.2L Air Fryer', 'air_fryer'), ('Russell Hobbs 1.7L Kettle', 'kettle'), ('10000mAh Portable Charger', 'power_bank'),
                           ('OMO Stain Removal Auto Washing Powder Detergent with Comfort Freshness 3kg', 'bag'), ('Huletts Sunsweet Brown Sugar 2 Kg', 'bag'),
                           ('OMO Stain Removal Auto Washing Liquid Detergent with Comfort Freshness 3L', 'jug'), ('Sunlight Dishwashing Liquid 750ml', 'jug'),
                           ('Jacobs Kronung Instant Coffee 200g', 'jar'), ('VITATECH Vitamin C Tablets', 'pill_bottle'), ('Himalaya Mint Fresh Herbal Gel Toothpaste 75 ml', 'tube')):
            self.assertEqual(kinds.kind_for(name)[0], kind, name)

    def test_easily_misread_names_come_last(self):
        for name in ('KÄRCHER Pressure Washers Trigger', 'RYOBI 18V Li-Ion Multi Purpose Tool', 'Bosch Cordless Drill', 'Air Fryer Liners'):
            self.assertTrue(kinds.easily_misread(name), name)
        for name in ('Samsung 470Lt French Door Refrigerator - RF49A5202B1/FA', 'Ryobi - Glue Gun In Carry Case - 80W', '10000mAh Portable Charger', 'Bosch 18V Drill Kit with 2 Batteries'):
            self.assertFalse(kinds.easily_misread(name), name)
        def deal(name, shop, price, usual):
            return {'name': name, 'shop': shop, 'kind': 'parcel', 'options': {}, 'price_label': price, 'usual': usual, 'checked': NOW.isoformat()}
        deals = [deal('RYOBI 18V Li-Ion Multi Purpose Tool', 'Amazon', 'R655', 'R899'), deal('Fridge', 'H', 'R900', 'R1900'), deal('Dryer', 'H', 'R399', 'R449'),
                 deal('Powder', 'T', 'R119', 'R149'), deal('Sugar', 'Amazon', 'R44', 'R49')]
        self.assertEqual([d['name'] for d in pick.choose(deals, set(), NOW)], ['Fridge', 'Dryer', 'Powder'])
        self.assertEqual([d['name'] for d in pick.choose(deals, {'fridge', 'dryer'}, NOW)], ['RYOBI 18V Li-Ion Multi Purpose Tool', 'Powder'])        # not filled up with R5 savings

    def test_no_kind_of_product_twice_in_a_week_while_others_are_there(self):
        self.assertEqual(kinds.thing('OMO Auto Washing Powder 3kg'), kinds.thing('OMO Stain Removal Auto Washing Liquid Detergent 3L'))
        self.assertEqual(kinds.thing('KÄRCHER Pressure Washers Trigger'), kinds.thing('Karcher K 2 Premium Pressure Washer Black'))
        self.assertEqual(kinds.thing('Wahl Cutek Hair Dryer'), kinds.thing('Remington Hairdryer 2200W'))
        def deal(name, shop, price, usual):
            return {'name': name, 'shop': shop, 'kind': 'parcel', 'options': {}, 'price_label': price, 'usual': usual, 'checked': NOW.isoformat()}
        deals = [deal('Wahl Hair Dryer', 'H', 'R399', 'R449'), deal('Fridge', 'H', 'R900', 'R1900'), deal('OMO washing powder', 'T', 'R119', 'R149'),
                 deal('Glue Gun', 'T', 'R169', 'R195'), deal('Brown Sugar', 'A', 'R44', 'R49')]
        names = lambda ago, some=deals: [d['name'] for d in pick.choose(some, set(), NOW, ago=ago)]
        self.assertEqual(names({'hair dryer': 5, 'laundry': 7}), ['Fridge', 'Glue Gun'])        # one or two strong deals, never a kind of this week
        self.assertEqual(names({'hair dryer': 8, 'laundry': 7}), ['Fridge', 'Wahl Hair Dryer', 'Glue Gun'])
        self.assertEqual(names({'hair dryer': 3, 'laundry': 2}, deals[:1] + deals[2:4]), ['Glue Gun'])             # one strong deal is a film too
        for ago, some in (({'glue gun': 1}, deals[3:]), ({'glue gun': 3}, deals[3:4]), ({}, deals[4:])):        # a repeat or a R5 saving never fills the slot
            with self.assertRaises(SystemExit):
                names(ago, some)
        one = {'day': '2026-12-28', 'deals': [{**deals[3], 'total': 'R169 + R75 delivery = R244', 'since': '10 Oct'}]}
        self.assertEqual(F.film_item(one, {})['title'], '1 real price drop in South Africa (28 Dec)')
        self.assertEqual(F.film_item(one, {})['question'], 'Would you buy it?')
        self.assertEqual(F.film_item({**one, 'deals': one['deals'] * 2}, {})['question'], 'Which one would you buy?')
        with patch.object(F, 'ledger_for', side_effect=lambda d: (None, {'film': {'plan': {'deals': [{'name': 'Samsung Fridge'}, {'name': 'Capitec', 'data': True}]}}} if d.day == 25 else {})):
            ago = F.shown_before(dt.date(2026, 12, 28))
            self.assertEqual({k: ago.get(k) for k in ('fridge', 'glue gun', 'sugar', 'pressure washer', 'capitec')}, {'fridge': 3, 'glue gun': 1, 'sugar': 1, 'pressure washer': 5, 'capitec': None})

    def test_another_flavour_of_yesterdays_product_is_a_repeat(self):
        nut, rice = ('7th Heaven Peanut Butter Oat Milk Chocolate Cups (105g pouch)', '7th Heaven Hazelnut Cream & Rice Crisps Oat Milk Chocolate Cups (105g pouch)')
        self.assertEqual([kinds.thing(n) for n in (nut, rice, 'Tastic Rice 2kg', 'Clover Full Cream Milk 1L')], ['sweets', 'sweets', 'rice', 'milk'])
        def deal(name, shop, price, usual):
            return {'name': name, 'shop': shop, 'kind': 'parcel', 'options': {}, 'price_label': price, 'usual': usual, 'checked': NOW.isoformat()}
        deals = [deal(rice, 'F', 'R169.15', 'R199'), deal('Zorba Garden Table Set Blue', 'T', 'R500', 'R600'), deal('Portable Monitor', 'C', 'R1399', 'R1699')]
        with patch.object(F, 'ledger_for', side_effect=lambda d: (None, {'film': {'plan': {'deals': [{'name': nut}, {'name': 'Zorba Garden Table Set Green Large'}]}}} if d.day == 31 else {})):
            ago = F.shown_before(dt.date(2027, 1, 1))
        self.assertEqual([d['name'] for d in pick.choose(deals, set(), NOW, ago=ago)], ['Portable Monitor'])      # also a kind that has no name in our list
        self.assertEqual(pick.spares(deals, set(), NOW, deals[2:], ago), [])
        self.assertTrue(F.better_now({'deals': deals[:1] + deals[2:]}, deals, set(), NOW, ago))
        self.assertFalse(F.better_now({'deals': deals[2:]}, deals, set(), NOW, ago))

    def test_a_cordless_tool_waits_until_somebody_has_read_what_is_in_the_box(self):
        name = 'RYOBI 18V Li-Ion Multi Purpose Tool'
        page = card(name, 'R655', 'Amazon', 'R899', 27, 'checked today, 07:16')
        with patch.dict(kinds.IN_THE_BOX, clear=True):
            self.assertEqual(pick.parse(page, NOW), [])
        with patch.dict(kinds.IN_THE_BOX, {('Amazon', name): 'tool only, battery sold separately'}):
            found = pick.parse(page, NOW)
        self.assertTrue(found[0]['total'].endswith('tool only, battery sold separately'), found)
        import lines
        self.assertTrue(lines.lines_for(found)[0].endswith('Tool only: the battery is sold separately.'))
        self.assertEqual(lines.count_words(found), '1 real price drop')

    def test_a_film_with_a_wrong_model_is_made_again(self):
        self.assertFalse(pick.drawn_right({'deals': [{'name': 'KÄRCHER Pressure Washers Trigger', 'kind': 'pressure_washer'}]}))
        self.assertTrue(pick.drawn_right({'deals': [{'name': 'KÄRCHER Pressure Washers Trigger', 'kind': 'photo'}, {'name': 'x', 'kind': 'data_phone', 'data': True},
                                                    {'name': 'Karcher K 2 Premium Pressure Washer Black', 'kind': 'pressure_washer'}]}))

    def test_named_colour_is_used(self):
        self.assertEqual(kinds.kind_for('Karcher K 2 Premium Pressure Washer Black')[1]['color'], kinds.COLOURS['black'])

    def test_price_change_is_noticed(self):
        plan = {'deals': self.deals()[:3]}
        self.assertTrue(pick.still_true(plan, self.deals()))
        self.assertFalse(pick.still_true(plan, pick.parse(PAGE.replace('R42', 'R46'), NOW)))

    def test_fallback_video_reads_the_new_page(self):
        deals = {d['name']: d for d in D.parse_deals(PAGE)}
        self.assertEqual(deals['Colgate Triple Action Toothpaste']['save'], 'R21.75 cheaper than usual')
        self.assertNotIn('Colgate Total', deals)

    def swap(self, page=PAGE, refuse=False, now=NOW, plan=None, extra=None):
        import json
        post = lambda i, s: {'id': i, 'channelId': s, 'status': 'scheduled', 'dueAt': '2026-12-24T06:00:00Z', 'text': 'old'}
        posts = [post('1', 'fb'), post('2', 'ig'), post('3', 'tt')]
        ledger = {'content': D.mix_item(dt.date(2026, 12, 24), 'early', 'creative-v8'), 'video': 'old.mp4',
                  'posts': dict(zip(('facebook', 'instagram', 'tiktok'), posts)), **(extra or {})}
        release = {'id': 9, 'assets': [], 'body': json.dumps(ledger), 'upload_url': 'x'}
        plan = plan or {'day': '2026-12-24', 'deals': pick.choose(self.deals(), set(), NOW)}
        edits, saved = [], []

        def buffer(_, v):
            edits.append(v['input'])
            if refuse:
                return {'editPost': {'message': 'no'}}
            before = next(p for p in posts if p['id'] == v['input']['id'])
            return {'editPost': {'post': {**before, 'text': v['input']['text']}}}
        with patch.object(C, 'read_release', return_value=release), patch.object(pick, 'fetch', return_value=page), \
             patch.object(C, 'upload_creative_file', return_value={'browser_download_url': 'https://x/v20.mp4'}), \
             patch.object(C, 'delivery_url', return_value='https://public/v20.mp4'), patch.object(C, 'existing_posts', return_value=posts), \
             patch.object(C, 'buffer', side_effect=buffer), patch.object(C, 'save', side_effect=lambda r, l: saved.append(l)), \
             patch.object(Path, 'read_bytes', return_value=b'x'):
            n = F.swap(plan, 'film.mp4', now)
        return n, edits, saved

    def test_swap_keeps_ids_and_tag_and_records_the_way_back(self):
        n, edits, saved = self.swap(plan=self.for_tiktok(only=''))
        self.assertEqual((n, [e['id'] for e in edits]), (3, ['1', '2', '3']))
        self.assertEqual({e['assets'][0]['video']['url'] for e in edits}, {'https://public/v20.mp4'})
        self.assertEqual({e['assets'][0]['video']['metadata']['title'] for e in edits}, {saved[-1]['content']['title']})
        for e in edits:
            self.assertIn('20261224-early', e['text'])
            self.assertIn('Pictures are illustrations', e['text'])
        self.assertEqual(saved[-1]['before_film']['video'], 'old.mp4')

    def for_tiktok(self, only='tiktok'):
        allowed = [d for d in self.deals() if not tiktok.banned(d['name'])]
        return {'day': '2026-12-24', 'deals': pick.choose(allowed, set(), NOW), **({'only': only} if only else {})}

    def test_what_tiktok_bans_is_known_by_name(self):
        for name in ('My Wellness Pure Creatine Monohydrate 500g Unflavoured', 'Vitatech Vitamin C Tablets', 'USN Whey Protein 1kg', 'Herbex Slimming Tea',
                     'Panado Tablets 24s', 'Castle Lite 24 x 330ml', 'Red Wine 750ml', 'Vape Pen', 'Cream Chargers 50s', 'CBD Oil 30ml', 'Tactical Folding Knife',
                     'Air Pellet Gun 4.5mm', 'Pepper Spray 50ml', 'New Year Fireworks Pack', 'Mystery Box', 'Lotto Ticket', 'Replica Watch', 'Live Fish Bait',
                     'Weed Killer 1L', 'Cadac Gas Cylinder 5kg', 'Derma Roller 0.5mm'):
            self.assertTrue(tiktok.banned(name), name)
        for name in ('Ryobi - Glue Gun In Carry Case - 80W', 'Cordless High-Pressure Power Washer, Cleaning Tool Gun-with Brushless Motor', 'Massage Gun Pro', 'Red Wine Vinegar 500ml',
                     'Wine Glasses Set of 6', 'Ginger Beer 2L', 'Spirit Level 60cm', 'Nespresso Coffee Capsules 10s', 'Ariel Auto Washing Capsules 30s', 'Nutribullet 600W',
                     'Finish Dishwasher Tablets 60s', 'Samsung Galaxy Tablet A9', 'Bakers Cream Crackers', 'Kitchen Knife Set', 'Petrol Lawn Mower 140cc', 'Mag Wheels Magnesium Alloy',
                     'Colgate Triple Action Toothpaste', 'Selati White Sugar', 'Dualsense Red controller', 'Karcher K 2 Pressure Washer', '7th Heaven Peanut Butter Oat Milk Chocolate Cups'):
            self.assertIsNone(tiktok.banned(name), name)

    def test_every_film_in_the_library_may_go_to_tiktok(self):
        for kind, rows in D.library().items():
            for e in rows if isinstance(rows, list) else ():
                words = [str(e.get(k, '')) for k in ('title', 'caption', 'search', 'question', 'hashtags')]
                self.assertIsNone(tiktok.banned(*words), (kind, e['title']))

    def test_a_banned_product_keeps_the_film_off_tiktok_only(self):
        n, edits, saved = self.swap()
        self.assertIn('Vitamin C Tablets', [d['name'] for d in saved[-1]['film']['plan']['deals']])
        self.assertEqual((n, [e['id'] for e in edits]), (2, ['1', '2']))
        self.assertEqual(saved[-1]['posts']['tiktok']['text'], 'old')
        n, edits, saved = self.swap(plan=self.for_tiktok(), extra={'film': {'plan': 'the usual one'}})
        self.assertEqual((n, [e['id'] for e in edits]), (1, ['3']))
        self.assertNotIn('Vitamin', edits[0]['text'])
        self.assertEqual((saved[-1]['video'], saved[-1]['film'], saved[-1]['film_tiktok']['asset']), ('old.mp4', {'plan': 'the usual one'}, 'video-tiktok-v20.mp4'))
        with self.assertRaisesRegex(SystemExit, "TikTok's list"):
            self.swap(plan={'day': '2026-12-24', 'only': 'tiktok', 'deals': pick.choose(self.deals(), set(), NOW)})

    def test_one_film_for_all_replaces_an_earlier_one_for_tiktok(self):
        n, _, saved = self.swap(plan=self.for_tiktok(only=''), extra={'film_tiktok': {'plan': {}}})
        self.assertEqual((n, 'film_tiktok' in saved[-1]), (3, False))

    def test_tiktoks_own_film_is_started_only_when_needed(self):
        import json
        day, started = dt.date(2026, 12, 31), []
        ledger = lambda name: {'id': 9, 'body': json.dumps({'film': {'plan': {'deals': [{'name': name}]}}})}
        with patch.object(F.film_clock, 'api', side_effect=lambda *a, **k: started.append(json.loads(k['input'])['inputs'])):
            for name, needed in (('Creatine 500g', True), ('Kettle 1.7L', False)):
                with patch.object(C, 'read_release', return_value=ledger(name)):
                    self.assertEqual(F.tiktok_film(day, 'no-new-plan.json'), needed)
        self.assertEqual(started, [{'swap': True, 'only': 'tiktok', 'day': '2026-12-31'}])

    def test_the_plan_for_tiktok_leaves_its_list_out(self):
        import json
        import tempfile
        day = dt.date(2026, 12, 24)
        with tempfile.TemporaryDirectory() as folder, patch.object(C, 'read_release', return_value=None), patch.object(pick, 'fetch', return_value=PAGE):
            names = {only: [d['name'] for d in F.make_plan(day, folder + '/p.json', NOW, only)['deals']] for only in ('', 'tiktok')}
            self.assertEqual(json.loads(Path(folder, 'p.json').read_text())['only'], 'tiktok')
        self.assertIn('Vitamin C Tablets', names[''])
        self.assertNotIn('Vitamin C Tablets', names['tiktok'])
        self.assertEqual(len(names['tiktok']), 3)

    def test_the_cache_keeps_tiktoks_own_film_when_the_usual_one_changes(self):
        import media_delivery as M
        files = [{'path': f'20261231-early-{v}.mp4', 'type': 'blob', 'mode': '100644', 'sha': v} for v in ('creative-v8', 'creative-v20', 'tiktok-v20')]
        trees = []

        def gh(path, body=None, method='GET'):
            if path.startswith('git/trees/'):
                return {'tree': files}
            if path == 'git/trees':
                trees.append([e['path'] for e in body['tree']])
            return {'object': {'sha': 's'}, 'tree': {'sha': 't'}, 'sha': 'n'}
        with patch.object(M.subprocess, 'check_output', return_value=b'0000ftyp'):
            url = M.publish('20261231-early', 'https://github.com/o/r/releases/download/20261231-early/video-creative-v21.mp4', gh=gh, request=lambda u: b'0000ftyp', repo='o/r', now=NOW)
        self.assertTrue(url.endswith('20261231-early-creative-v21.mp4'))
        self.assertEqual(trees, [['20261231-early-creative-v20.mp4', '20261231-early-tiktok-v20.mp4', '20261231-early-creative-v21.mp4']])

    def test_another_cut_changes_only_the_film(self):
        import json
        item = D.mix_item(dt.date(2026, 12, 25), 'am', 'creative-v8')
        posts = [{'id': s, 'channelId': s, 'status': 'scheduled', 'dueAt': '2026-12-25T10:30:00Z', 'text': C.caption(item, s, '20261225-am')}
                 for s in ('facebook', 'instagram', 'tiktok')]
        ledger = {'content': item, 'video': 'old.mp4', 'posts': {p['id']: p for p in posts}}
        saved = []
        with patch.object(C, 'read_release', return_value={'id': 9, 'assets': [], 'body': json.dumps(ledger), 'upload_url': 'x'}), \
             patch.object(C, 'upload_creative_file', return_value={'browser_download_url': 'https://x/v20.mp4'}), \
             patch.object(C, 'delivery_url', return_value='https://public/v20.mp4'), patch.object(C, 'existing_posts', return_value=posts), \
             patch.object(C, 'buffer', side_effect=lambda _, v: {'editPost': {'post': {**next(p for p in posts if p['id'] == v['input']['id']), 'text': v['input']['text']}}}), \
             patch.object(C, 'save', side_effect=lambda r, l: saved.append(l)), patch.object(Path, 'read_bytes', return_value=b'x'):
            self.assertEqual(F.swap_cut('20261225-am', 'ready-films/new.mp4', NOW), 3)
            with self.assertRaises(SystemExit):
                F.swap_cut('20261225-am', 'ready-films/new.mp4', dt.datetime(2026, 12, 25, 12, 20, tzinfo=C.SAST))
        self.assertEqual([p['text'] for p in saved[-1]['posts'].values()], [p['text'] for p in posts])
        self.assertEqual((saved[-1]['before_film']['video'], saved[-1]['content']['title'], saved[-1]['film']['cut']), ('old.mp4', item['title'], 'new.mp4'))

    def test_approved_film_of_23_december_is_never_replaced(self):
        with patch.object(C, 'read_release', side_effect=AssertionError('not needed')):
            self.assertIsNone(F.make_plan(dt.date(2026, 12, 23), '/dev/null', NOW))
            with self.assertRaises(SystemExit):
                F.swap({'day': '2026-12-23', 'deals': []}, 'film.mp4', dt.datetime(2026, 12, 23, 4, 30, tzinfo=C.SAST))

    def test_christmas_posts_are_made_on_the_23rd(self):
        day = dt.date(2026, 12, 25)
        item = D.mix_item(day, 'early', 'creative-v8')
        self.assertFalse(C.mix_wait(item, day, 'early', dt.datetime(2026, 12, 23, 14, 13, tzinfo=C.SAST), {}))
        self.assertTrue(C.mix_wait(item, day, 'early', dt.datetime(2026, 12, 23, 9, 0, tzinfo=C.SAST), {}))

    def test_changed_price_or_late_run_never_swaps(self):
        with self.assertRaises(SystemExit):
            self.swap(PAGE.replace('R42', 'R46'))
        with self.assertRaises(SystemExit):
            self.swap(now=dt.datetime(2026, 12, 24, 7, 50, tzinfo=C.SAST))


def box(name='Capitec Connect 5GB', price='R45', day='24 December 2026', title='Cheapest 5GB for a week', lasts='7 days', more='<p>Also gives 50 minutes to any network.</p>'):
    facts = [('Data you can use any time', '5GB'), ('Price for each GB', 'R9'), ('How long it lasts', lasts), ('What you need', 'A Capitec Connect SIM'), ('Price checked', day)]
    return (f'<h2>{title}</h2><section class="win"><div class="dd-head"><p class="name">{name}</p><p class="cost">{price}</p></div><dl>'
            + ''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in facts) + f'</dl>{more}<a class="go" href="#">See it</a></section>')


class DataDeal(unittest.TestCase):
    """One data deal a week, on Saturdays (owner's yes, 25 Dec 2026)."""
    DAY = dt.date(2026, 12, 26)

    def pages(self, **other):
        return lambda gb, span: other.get(f'{span}{gb}', '') if other else box(title=f'Cheapest {gb}GB for a {span}')

    def test_only_on_saturdays_from_the_first_date(self):
        self.assertEqual(data_deal.choose(self.DAY, [], self.pages())['shop'], 'Capitec Connect')
        for day in (dt.date(2026, 12, 19), dt.date(2026, 12, 27), dt.date(2027, 1, 1)):
            self.assertIsNone(data_deal.choose(day, [], self.pages()))

    def test_old_missing_or_unread_prices_are_left_out(self):
        good = data_deal.parse(box(), 5, 'week')
        self.assertTrue(data_deal.usable(good, self.DAY))
        self.assertFalse(data_deal.usable(data_deal.parse(box(day='23 December 2026'), 5, 'week'), self.DAY))
        self.assertFalse(data_deal.usable(data_deal.parse(box(name='Cell C 5GB'), 5, 'week'), self.DAY))
        for bad in ('', box(day='soon'), box(price='Ask'), box(name='AirMobile 6GB, bought twice'), box(title='Cheapest 10GB for a week')):
            self.assertIsNone(data_deal.parse(bad, 5, 'week'))

    def test_a_different_network_each_week(self):
        read = self.pages(week5=box(), month20=box('Pi by MTN 20GB', 'R199', title='Cheapest 20GB for a month'))
        self.assertEqual(data_deal.choose(self.DAY, ['Capitec Connect'], read)['shop'], 'Pi by MTN')
        self.assertEqual(data_deal.choose(self.DAY, ['Pi by MTN', 'Capitec Connect'], read)['shop'], 'Capitec Connect')
        self.assertIsNone(data_deal.choose(self.DAY, ['Capitec Connect'], self.pages(week5=box())))

    def test_a_changed_price_is_noticed(self):
        deal = data_deal.parse(box(), 5, 'week')
        self.assertTrue(data_deal.still_true(deal, self.DAY, self.pages(week5=box())))
        for now in (box(price='R49'), box(lasts='3 days'), ''):
            self.assertFalse(data_deal.still_true(deal, self.DAY, self.pages(week5=now)))

    def test_words_are_true_and_complete(self):
        deal = data_deal.parse(box(), 5, 'week')
        plan = {'day': '2026-12-26', 'deals': pick.parse(PAGE, NOW)[:2] + [deal]}
        item = F.film_item(plan, {})
        self.assertEqual(item['title'], '2 real price drops and 1 data deal in South Africa (26 Dec)')
        for part in ('Data: Capitec Connect 5GB, R45. Lasts 7 days.', '50 minutes to any network', 'Capitec Connect SIM needed', 'SIM cost not included', 'cwhereucheaper.co.za/data-deals'):
            self.assertIn(part, item['caption'])
        voice = lines.lines_for(plan['deals'])[2]
        for part in ('Capitec Connect', '45 rand', '5 gigs for a week', '50 minutes', 'need their SIM'):
            self.assertIn(part, voice)
        shown = ' '.join(data_deal.panel(deal, data_deal.day_stamp(deal))[0])
        for words in (item['caption'], voice, shown):          # some sellers are not in our comparison
            self.assertEqual(words.lower().count('cheapest'), words.lower().count('we found'))
            self.assertNotIn('usually R45', words)
        self.assertEqual(lines.count_words(plan['deals']), '2 real price drops + 1 data deal')
        for service, most in (('instagram', 5), ('facebook', 3), ('tiktok', 5)):
            self.assertIn('#DataDeals', item['tags'][service].split())
            self.assertLessEqual(len(item['tags'][service].split()), most)

    def test_the_film_has_two_shop_deals_and_the_data_deal_or_three_shop_deals(self):
        now = dt.datetime(2026, 12, 25, 15, 40, tzinfo=C.SAST)
        page = PAGE
        for read, kinds_ in ((box(), [False, False, True]), (box(day='20 December 2026'), [False] * 3)):
            with patch.object(F, 'ledger_for', return_value=(None, {})), patch.object(pick, 'fetch', return_value=page), \
                    patch.object(data_deal, 'NEEDS', [(5, 'week')]), patch.object(data_deal.urllib.request, 'urlopen') as web, patch.object(F.Path, 'write_text'):
                web.return_value.__enter__.return_value.read.return_value = read.encode()
                plan = F.make_plan(self.DAY, 'plan.json', now)
            self.assertEqual([bool(d.get('data')) for d in plan['deals']], kinds_)


def deal(name, shop, price, usual, total='', **more):
    return {'name': name, 'shop': shop, 'price_label': price, 'usual': usual, 'since': '2 Nov', 'total': total or f'{price} · delivery not confirmed',
            'checked': NOW.isoformat(), 'kind': 'photo', 'options': {}, **more}


COFFEE = deal('Siemens Auto Espresso Coffee Machine - TE655203RW', "Hirsch's", 'R11 999.99', 'R14 299.99')
PASTE = deal('Colgate Triple Action - 100ml x 12s', 'Takealot', 'R265', 'R349', 'R265 + R75 delivery = R340')
KETTLE = deal('Philips Kettle Daily Collection - 1.7L', 'Amazon', 'R403.93', 'R448.82')
DATA = data_deal.parse(box(), 5, 'week')


class Hook(unittest.TestCase):
    """Owner, 29 Dec 2026: every video gets a hook, and a new reason to stay every 5 to 8 seconds."""

    def plan(self, *deals, day='2026-12-30', setting='till'):
        return hook.add({'day': day, 'setting': setting, 'deals': list(deals)})

    def test_from_30_december_and_not_in_the_christmas_film(self):
        self.assertFalse(hook.on(dt.date(2026, 12, 29), 'window'))
        self.assertTrue(all(hook.on(dt.date(2026, 12, 30) + dt.timedelta(days=k), pick.setting_for(dt.date(2026, 12, 30) + dt.timedelta(days=k))) for k in range(300)))
        self.assertFalse(hook.on(dt.date(2027, 12, 25), 'gifts'))
        self.assertEqual(hook.pictures({'setting': 'till', 'deals': [PASTE]}), {})

    def test_the_biggest_saving_comes_last_and_the_promise_is_true(self):
        p = self.plan(COFFEE, PASTE, KETTLE)
        self.assertEqual([d['name'][:7] for d in p['deals']], ['Colgate', 'Philips', 'Siemens'])
        self.assertIn('R2 300 off', hook.tease(p)['big'])
        self.assertIn('two thousand three hundred rand', hook.tease(p)['say'])
        self.assertIsNone(hook.tease(self.plan(PASTE)))
        self.assertIsNone(hook.tease({**p, 'deals': [COFFEE, PASTE]}))         # not true, so not promised
        self.assertIsNone(hook.tease({**p, 'deals': [PASTE, {**PASTE, 'name': 'x'}]}))

    def test_a_data_deal_stands_in_the_middle(self):
        p = self.plan(PASTE, COFFEE, DATA)
        self.assertEqual([bool(d.get('data')) for d in p['deals']], [False, True, False])
        p = self.plan(COFFEE, DATA)
        self.assertEqual([bool(d.get('data')) for d in p['deals']], [True, False])
        self.assertNotIn('biggest', hook.tease(p)['say'] + hook.tease(p)['top'])
        first, last = hook.script(p)
        self.assertEqual((first['kind'], last['kind']), ('guess', 'count'))        # no usual price is known for a data deal, so none is claimed
        self.assertNotIn('Next', first['ask'])
        self.assertTrue(first['answer'].startswith('Forty-five rand'), first['answer'])
        self.assertIn('cheapest 5 gigs for a week we found', first['answer'])

    def test_every_question_gets_its_true_answer(self):
        for k in range(12):
            day = (dt.date(2026, 12, 30) + dt.timedelta(days=k)).isoformat()
            p = self.plan(COFFEE, PASTE, KETTLE, day=day)
            a, b, c = hook.script(p)
            self.assertEqual(sorted(a['tags']), ['R265', 'R349'])                 # both prices are real: today's and the usual one
            self.assertIn('two sixty-five', a['ask'].lower())
            self.assertIn('three forty-nine', a['ask'].lower())
            self.assertTrue(a['answer'].startswith('Two sixty-five rand!'))
            self.assertIn('Plus seventy-five rand delivery', hook.script(self.plan(deal('Tape', 'Takealot', 'R40', 'R65', 'R40 + R75 delivery = R115')))[0]['answer'])
            self.assertIn('four hundred and three rand ninety-three', b['answer'].lower())
            if b['kind'] == 'border':
                self.assertEqual(b['verdict'], 'More!' if 403.93 > lines.rand(b['border']) else 'Less!')
            self.assertNotIn('403', b['ask'] + b['line'])                          # the price isn't given away
            self.assertIn('fourteen thousand three hundred rand', c['ask'])
            self.assertTrue(c['count'] and c['answer'].startswith('Twelve thousand rand!'))
        self.assertEqual(len({hook.script(self.plan(COFFEE, PASTE, KETTLE, day=f'2027-01-0{k}'))[1]['kind'] for k in range(1, 7)}), 2)
        self.assertEqual(len({tuple(hook.script(self.plan(COFFEE, PASTE, KETTLE, day=f'2027-01-0{k}'))[0]['tags']) for k in range(1, 7)}), 2)

    def test_numbers_as_people_say_them(self):
        for n, said in ((45, 'forty-five'), (105, 'one hundred and five'), (265, 'two sixty-five'), (1000, 'one thousand'), (1200, 'twelve hundred'), (2005, 'two thousand and five'), (2300, 'two thousand three hundred'), (1299, 'twelve ninety-nine'),
                        (14300, 'fourteen thousand three hundred'), (18050, 'eighteen thousand and fifty')):
            self.assertEqual(hook.number(n), said)
        self.assertEqual(hook.saved(KETTLE), 'over forty-four rand')
        self.assertEqual(hook.saved(deal('x', 'y', 'R169.15', 'R199')), 'over twenty-nine rand')
        self.assertEqual(hook.saved(deal('x', 'y', 'R70.05', 'R100')), 'almost thirty rand')

    def test_more_or_less_is_never_a_close_call(self):
        for price in (21, 45, 99.99, 169, 189, 265, 403.93, 999, 1199.99, 11999.99, 18999.99):
            b = hook.border(price)
            self.assertTrue(b is None or abs(b / price - 1) > .05, (price, b))
            self.assertTrue(b or price < 30, price)               # no fair border: then it asks what you would pay

    def test_the_wait_joins_on_without_a_jump(self):
        for n in (20, 60, 120):
            for first in (False, True):
                (d0, s0), (d1, s1) = hook.camera(0, n, first), hook.camera(n - 1, n, first)
                self.assertLess(abs(d1), 1.1)
                self.assertLess(max(map(abs, s1)), .004)
                if not first:
                    self.assertLess(max(abs(d0) - 1, *s0), .004)

    def test_something_new_every_few_seconds_and_the_count_ends_on_the_price(self):
        if importlib.util.find_spec('scipy') is None or importlib.util.find_spec('soundfile') is None:
            self.skipTest('needs scipy and soundfile')
        import numpy as np
        import hook_film
        say = lambda line, most=99.0, speeds=(): np.zeros(int(min(most, hook.seconds(line)) * hook_film.SR))
        for setting in hook.REST:
            for deals in ((COFFEE, PASTE, KETTLE), (COFFEE, PASTE), (COFFEE,)):
                p = self.plan(*deals, setting=setting)
                scenes, spoken, total = hook_film.timeline(p, say)
                self.assertEqual([s['at'] for s in scenes[1:]], [s['at'] + s['length'] for s in scenes[:-1]])
                new = [0] + [x for s in scenes for x in ([s['at'] + s['hit'], *([s['at'] + s['count'][0]] if s['count'] else [])] if s['what'] == 'deal' else [s['at']])] + [s['at'] for s in scenes]
                new = sorted(new) + [total]
                self.assertLess(max(b - a for a, b in zip(new, new[1:])) / hook.FPS, 8.5, (setting, len(deals)))
                last = [s for s in scenes if s['what'] == 'deal'][-1]
                self.assertEqual(last['count'], [last['hit'] - 45, last['hit'] - 30, last['hit'] - 15])
                self.assertLess(total / hook.FPS, hook_film.LONGEST)
                for s in scenes:
                    if s['what'] == 'deal':
                        row = hook_film.pictures(p, Path('f'), s)
                        self.assertEqual(row[s['hit']][0].name[-7:], '046.png')          # the price appears where the voice expects it
                        self.assertTrue({a.name.rsplit('-', 1)[0] for a, *_ in row} <= {f"{k}{s['n']}" for k in 'dhr'})

    def test_a_tall_product_sinks_under_the_words_and_comes_back(self):
        if importlib.util.find_spec('scipy') is None or importlib.util.find_spec('soundfile') is None:
            self.skipTest('needs scipy and soundfile')
        import hook_film
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            low = {}
            for name, size in (('tube', (900, 280)), ('tub', (400, 560))):
                Image.new('RGBA', size).save(f'{folder}/{name}.png')
                for place in hook.REST:
                    look = hook_film.Look(self.plan({**PASTE, 'options': {'path': f'{folder}/{name}.png'}}, setting=place), Path('f'))
                    low[name, place] = look.lower(0)
        self.assertEqual([low['tube', p] for p in ('till', 'studio', 'market', 'window')], [0, 230, 0, 0])
        self.assertEqual([low['tub', p] for p in ('till', 'studio', 'market', 'window')], [200, 420, 110, 90])
        im = Image.new('RGB', (8, 8))
        im.putpixel((3, 2), (255, 0, 0))
        self.assertEqual(hook_film.down(im, 4).getpixel((3, 6)), (255, 0, 0))
        self.assertIs(hook_film.down(im, 0), im)

    def test_the_price_never_hides_a_product_in_the_studio(self):
        source = (Path(__file__).parent / 'cinematic' / 'studio.py').read_text()
        space = {}
        exec(source[source.index('def stand_height'):source.index('class Studio')], space)  # noqa: S102 - our own file; the rest needs Blender
        for wide, tall in ((3.4, .8), (2.4, 2.4), (1.0, 2.6), (.6, .5), (6, .4)):
            block = space['stand_height'](wide, tall)
            scale = min(1.25, 1 / max((wide + .24) / 3.0, (tall + block) / 3.05))
            self.assertGreaterEqual(block * scale, 1.31, (wide, tall))
            self.assertLessEqual((block + tall) * scale, 3.06)

    def test_exactly_one_tag_is_right_for_every_kind_of_question(self):
        if importlib.util.find_spec('scipy') is None or importlib.util.find_spec('soundfile') is None:
            self.skipTest('needs scipy and soundfile')
        import hook_film
        seen = set()
        for day in ('2026-12-30', '2026-12-31'):
            for deals in ((COFFEE, PASTE, KETTLE), (COFFEE, DATA)):
                look = hook_film.Look(self.plan(*deals, day=day), Path('f'))
                for n, s in enumerate(look.script):
                    seen.add(s['kind'])
                    self.assertEqual(sum(right for _, _, right in look.tags(n)), s['kind'] != 'count')
                    self.assertEqual(len(look.words(n)), 3)
        self.assertEqual(seen, {'two', 'border', 'guess', 'count'})

    def test_a_film_that_fails_goes_out_the_way_it_was_made_before(self):
        if importlib.util.find_spec('scipy') is None or importlib.util.find_spec('soundfile') is None:
            self.skipTest('needs scipy and soundfile')
        import assemble
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'plan.json').write_text(json.dumps(self.plan(COFFEE, PASTE, KETTLE)))
            with patch.object(sys, 'argv', ['assemble.py', folder + '/plan.json', folder, folder + '/film.mp4']), self.assertRaisesRegex(AssertionError, r'\d+ pictures missing: .*dc-000'):
                assemble.main()         # both need pictures; the second message comes from the film without a hook


class Clock(unittest.TestCase):
    def test_every_place_has_a_scene_and_a_sound(self):
        sounds = (Path(__file__).parent / 'cinematic' / 'place_sounds.py').read_text()
        scenes = (Path(__file__).parent / 'cinematic' / 'places.py').read_text()
        self.assertEqual(pick.setting_for(dt.date(2026, 12, 25)), 'gifts')
        week = [pick.setting_for(dt.date(2026, 12, 26) + dt.timedelta(days=k)) for k in range(8)]
        self.assertTrue(all(a != b for a, b in zip(week, week[1:])))
        for place in set(week) - {'studio'}:
            self.assertIn(f"'{place}':", scenes)
            self.assertIn(f"def {place}(b, marks, total)", sounds)
            self.assertIn(f"'{place}': {place}", sounds)

    @unittest.skipUnless(importlib.util.find_spec('scipy'), 'the planning step has no sound libraries')
    def test_every_place_makes_a_sound(self):
        import numpy as np
        import place_sounds
        for place in place_sounds.OPENING:
            out = place_sounds.tune(place)(3, 17.2, np.zeros(int(17.2 * 48000)))
            self.assertTrue(np.isfinite(out).all() and np.abs(out).max() > .5)

    def test_skipped_schedule_is_started_once(self):
        import film_clock as F
        at = lambda h, m: dt.datetime(2026, 12, 24, h, m, tzinfo=F.SAST)
        run = lambda t, status='completed', end='success': {'created_at': t, 'status': status, 'conclusion': end}
        self.assertTrue(F.due(at(16, 0), [run('2026-12-24T03:00:00Z')]))      # only the morning run happened
        self.assertFalse(F.due(at(16, 0), [run('2026-12-24T13:45:00Z')]))
        self.assertFalse(F.due(at(16, 0), [run('2026-12-24T13:45:00Z', 'in_progress', None)]))
        self.assertTrue(F.due(at(16, 0), [run('2026-12-24T13:45:00Z', end='failure')]))
        self.assertFalse(F.due(at(17, 0), [run('2026-12-24T13:45:00Z', end='failure')] * 3))
        self.assertTrue(F.due(at(5, 0), []))
        self.assertFalse(F.due(at(7, 30), []))                               # too close to 08:00
        self.assertFalse(F.due(at(12, 0), []))


@unittest.skipUnless(importlib.util.find_spec('scipy') and importlib.util.find_spec('PIL'), 'picture tools not installed')
class RealPhotos(unittest.TestCase):
    def test_a_shop_we_may_not_read_is_not_opened(self):
        import photos
        for deal in ({'name': 'Kettle', 'shop': 'Mopani', 'photo': 'https://x/y.jpg', 'link': 'https://x/'}, {'name': 'Kettle', 'shop': 'X', 'photo': None, 'link': 'https://www.mopani.co.za/kettle'}):
            self.assertEqual(list(photos.candidates(deal)), [])

    def test_the_large_picture_is_tried_first(self):
        import photos
        small = ['https://media.takealot.com/covers_tsins/1/1_2-xlpreview.jpg', 'https://m.media-amazon.com/images/I/51GCBDnbBtL._AC_UL320_.jpg', 'https://x.co.za/a.jpg']
        self.assertEqual([next(photos.candidates({'name': 'x', 'shop': 's', 'photo': u})) for u in small],
                         ['https://media.takealot.com/covers_tsins/1/1_2-zoom.jpg', 'https://m.media-amazon.com/images/I/51GCBDnbBtL._AC_SL1000_.jpg', 'https://x.co.za/a.jpg'])
        self.assertEqual(list(photos.candidates({'name': 'x', 'shop': 's', 'photo': small[0]}))[1], small[0])

    def test_a_deal_with_no_picture_that_fits_is_skipped(self):
        import photos
        from PIL import Image
        def deal(name, kind, price, usual, photo=True):
            return {'name': name, 'shop': 'S', 'kind': kind, 'options': {}, 'price_label': price, 'usual': usual, 'photo': 'https://x/' + ('ok' if photo else 'no')}
        plan = {'deals': [deal('Trigger', 'parcel', 'R431', 'R479', False), deal('Fridge', 'parcel', 'R900', 'R930'), deal('Vitamins', 'pill_bottle', 'R42', 'R49', False),
                          {'name': 'Data', 'shop': 'N', 'data': True, 'kind': 'data_phone', 'options': {}}],
                'spares': [deal('Case', 'parcel', 'R10', 'R20', False), deal('Lopper', 'lopper', 'R269', 'R280'), deal('Other', 'parcel', 'R1', 'R2')]}
        with tempfile.TemporaryDirectory() as folder:
            done = photos.dress(plan, folder, fetch=lambda u: u, cut=lambda raw: (Image.new('RGBA', (300, 300)), .9) if raw.endswith('ok') else None, uncut=lambda raw: None)
        self.assertEqual([(d['name'], d['kind']) for d in done['deals']], [('Fridge', 'photo'), ('Lopper', 'photo'), ('Vitamins', 'pill_bottle'), ('Data', 'data_phone')])
        self.assertNotIn('spares', done)

    def test_never_a_plain_box(self):
        import photos
        from PIL import Image
        ok = (Image.new('RGBA', (300, 300)), .9)
        def plan(*deals):
            return {'deals': [{'name': n, 'shop': 'S', 'kind': k, 'options': {}, 'price_label': 'R90', 'usual': 'R99', 'photo': 'https://x/' + p} for n, k, p in deals], 'spares': []}
        def dress(p):
            with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
                return [(d['name'], d['kind'], d['options'].get('board')) for d in photos.dress(p, folder, fetch=lambda u: u,
                        cut=lambda raw: ok if raw.endswith('cut') else None, uncut=lambda raw: board if raw.endswith('whole') else None)['deals']]
        board = (Image.new('RGBA', (300, 300)), 1.)
        board[0].info['board'] = True
        # a photo that can't be cut out is shown whole on a board; no photo and no model: left out
        self.assertEqual(dress(plan(('Coffee', 'parcel', 'whole'), ('Oil', 'parcel', 'cut'), ('Cups', 'parcel', 'none'))), [('Coffee', 'photo', True), ('Oil', 'photo', None)])
        self.assertEqual(dress(plan(('Coffee', 'parcel', 'placeholder-whole'), ('Kettle', 'kettle', 'none'))), [('Kettle', 'kettle', None)])
        with self.assertRaises(SystemExit):
            dress(plan(('Cups', 'parcel', 'none')))

    def test_the_whole_picture_loses_only_its_white_margin_and_a_clear_background_is_white(self):
        import photos
        from PIL import Image, ImageDraw
        def raw(im):
            f = io.BytesIO(); im.save(f, 'PNG'); return f.getvalue()
        im = Image.new('RGBA', (600, 600), (0, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((200, 100, 399, 499), fill=(200, 30, 40, 255))
        ImageDraw.Draw(im).rectangle((250, 200, 349, 299), fill=(20, 20, 20, 255))
        self.assertEqual(photos.opened(raw(im)).getpixel((5, 5)), (255, 255, 255))
        out, _ = photos.whole(raw(im))
        self.assertEqual((out.size, out.info['board']), ((700, 1400), True))
        self.assertIsNone(photos.whole(raw(Image.new('RGB', (600, 600), (225, 225, 225)))))
        self.assertIsNone(photos.whole(raw(Image.new('RGB', (150, 150), (25, 25, 225)))))

    def test_a_white_pack_on_white_stays_whole_and_a_handle_stays_open(self):
        import numpy as np
        import photos
        y, x = np.mgrid[:600, :600]
        low = np.full((600, 600), 255.)
        pack = (abs(x - 300) < 180) & (abs(y - 300) < 240)
        low[pack] = np.clip(225 + np.minimum(180 - abs(x - 300), 240 - abs(y - 300))[pack] * .8, 0, 255)     # grey sides, as white as the background in the middle
        low[(abs(x - 300) < 100) & (abs(y - 200) < 20)] = 20                                                # its name
        hole = (abs(x - 400) < 20) & (abs(y - 420) < 60)
        low[(abs(x - 400) < 30) & (abs(y - 420) < 70)] = 60
        low[hole] = 255
        rgb = np.repeat(low[..., None], 3, 2).astype(np.uint8)
        found = pack & (low < 250) & ~((x > 390) & (y > 180) & (y < 300))                                  # what a cut-out keeps of it, with a bite out of its side
        on_pack, outside = photos.highlights(rgb)
        self.assertGreater(on_pack[(low >= 253) & pack & ~hole].mean(), .95)
        self.assertGreater(outside[hole].mean(), .9)
        self.assertGreater(outside[~pack].mean(), .99)
        whole = found | photos.white_pack(found, rgb, outside)
        self.assertGreater(whole[pack & ~hole].mean(), .97)
        self.assertLess(whole[hole].mean(), .1)
        self.assertLess(whole[~pack].mean(), .01)
        grey = np.minimum(rgb, 252)                    # a background that isn't pure white: nothing is added
        self.assertFalse(photos.white_pack(found, grey, photos.highlights(grey)[1]).any())

    def test_a_box_the_cut_out_dropped_comes_back(self):
        """23 Dec 2026: the Colgate box behind the tube was cut away, only the tube was left."""
        import io
        import types

        from PIL import Image, ImageDraw
        import photos
        im = Image.new('RGB', (1400, 1400), 'white')
        d = ImageDraw.Draw(im)
        d.rectangle((0, 700, 1399, 1200), fill=(200, 0, 20))        # the box, touching both sides
        d.rectangle((100, 450, 1300, 690), fill=(20, 60, 160))      # the tube
        only_tube = Image.new('RGBA', im.size)
        only_tube.paste(im.crop((100, 450, 1300, 690)), (100, 450))
        f = io.BytesIO()
        im.crop((0, 440, 1400, 1200)).save(f, 'PNG')       # the shop crops tight: the box touches three sides
        only_tube = only_tube.crop((0, 440, 1400, 1200))
        fake = types.SimpleNamespace(new_session=lambda *_: None, remove=lambda *_, **__: only_tube)
        with patch.dict(sys.modules, {'rembg': fake}):
            out, fill = photos.cut_out(f.getvalue())
        self.assertGreater(out.height, 700)
        self.assertGreater(fill, .8)


if __name__ == '__main__':
    unittest.main()
