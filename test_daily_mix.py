import datetime as dt
import io
import re
import subprocess
import tempfile
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import daily_mix as D
import campaign as C
from cinematic import kinds as K

# A made-up shop stands in for the names that are never posted about.
K.NEVER_POSTED.add((10, K.fingerprint('hiddenshop')))

SAMPLE = ('<div class="h3-deals tdl"><article class="h3-deal"><span class="ph"><img src="x"></span>'
          '<span class="save">R100.00 cheaper than usual</span><h3><a href="/o/a">Humble &amp; Mash Basket, Small</a></h3>'
          '<span class="pr"><strong>R149.00</strong><span>at Yuppiechef</span><span>usually R249.00</span></span>'
          '<small>Checked today, 13:42</small></article>'
          '<article class="h3-deal"><span class="save">R5.00 cheaper than usual</span><h3><a href="/o/b">Hiddenshop thing</a></h3>'
          '<span class="pr"><strong>R10.00</strong><span>at Hiddenshop</span><span>usually R15.00</span></span></article></div>')


class DailyMix(unittest.TestCase):
    def test_a_pre_order_gives_the_date_the_shop_gives(self):
        said = {}
        for n in range(1, 60):
            day = dt.date(2026, 12, 29) + dt.timedelta(days=n)
            if D.kind_for(day, 'pm') == 'dropclub':
                words = D.caption(D.mix_item(day, 'pm', 'v'), 'instagram', f'{day:%Y%m%d}-pm')
                self.assertNotIn('{', words)
                self.assertNotIn('delivery from January', words)
                said[day.isoformat()] = words.split('expected to ship about ')[1].split('.')[0]
        self.assertEqual(said['2027-01-01'], '31 January 2027')
        self.assertEqual(said['2027-01-17'], '31 January 2027')
        self.assertEqual(said['2027-01-19'], '2 February 2027')

    def test_the_school_line_is_the_shops_and_ends_when_schools_open(self):
        line = 'to arrive before schools open on 13 January.'
        for day, there in (('2027-01-09', True), ('2027-01-11', True), ('2027-01-23', False), ('2027-01-25', False)):
            words = D.mix_item(dt.date.fromisoformat(day), 'pm', 'v')['caption']
            self.assertEqual(line in words, there, day)
            self.assertNotIn('still confirming', words)

    def test_slot_kinds(self):
        d = D.MIX_FROM
        self.assertEqual(D.kind_for(d, 'early'), 'deals')
        self.assertEqual(D.kind_for(d, 'am'), 'susie')
        self.assertEqual(D.kind_for(d, 'pm'), 'paperlane')
        self.assertEqual(D.kind_for(d + dt.timedelta(days=1), 'pm'), 'dropclub')

    def test_scheduled_item_switches_on_19_dec(self):
        item = C.scheduled_item(dt.date(2026, 12, 19), 'am')
        self.assertEqual(item['mix_kind'], 'susie')
        self.assertEqual(item['asset'], 'susie-ep01.mp4')
        self.assertEqual(C.scheduled_item(dt.date(2026, 12, 20), 'am')['asset'], 'susie-ep02.mp4')

    def test_missing_episode_holds_slot(self):
        item = D.mix_item(D.MIX_FROM + dt.timedelta(days=400), 'am', 'creative-v8')
        self.assertIn('mix_hold', item)
        self.assertTrue(C.mix_wait(item, D.MIX_FROM, 'am', dt.datetime.now(C.SAST), {}))

    def test_one_day_films_only_change_their_own_date(self):
        lib = D.library()
        for when, film in lib['one_day_films'].items():
            day, slot = when.split()
            day = dt.date.fromisoformat(day)
            self.assertEqual(D.mix_item(day, slot, 'v')['asset'], film['asset'])
            self.assertTrue(D.in_library(film['instead_of']))
            if D.kind_for(day, slot) != 'susie':
                later = day + dt.timedelta(days=2 * len(lib[D.kind_for(day, slot)]))
                self.assertEqual(D.mix_item(later, slot, 'v')['asset'], film['instead_of'])

    def test_library_assets_unique(self):
        lib = D.library()
        assets = [e['asset'] for k in D.LIBRARY_KINDS for e in lib[k]]
        self.assertEqual(len(assets), len(set(assets)))
        self.assertEqual([e['ep'] for e in lib['susie']], list(range(1, len(lib['susie']) + 1)))
        for name in assets:
            self.assertTrue(D.in_library(name), name)
            if (D.LIBRARY_DIR / name).is_file():      # a run on GitHub has not downloaded them all
                self.assertEqual((D.LIBRARY_DIR / name).read_bytes()[4:8], b'ftyp', name)

    def test_a_video_that_was_not_downloaded_is_fetched(self):
        with tempfile.TemporaryDirectory() as folder:
            root, films = Path(folder), Path(folder) / 'mix-library'
            films.mkdir()
            (films / 'a.mp4').write_bytes(b'\0\0\0\x18ftypmp42')
            git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-C', folder]
            for step in (['init', '-q'], ['add', '-f', '.'], ['commit', '-qm', 'x']):
                subprocess.run(git + step, check=True)
            (films / 'a.mp4').unlink()
            D._names_in_repository.cache_clear()
            try:
                with patch.object(D, 'ROOT', root), patch.object(D, 'LIBRARY_DIR', films):
                    self.assertTrue(D.in_library('a.mp4'))
                    self.assertFalse(D.in_library('b.mp4'))
                    self.assertEqual(D.library_file('a.mp4').read_bytes()[4:8], b'ftyp')
                    self.assertFalse(D.library_file('b.mp4', tries=1).is_file())
            finally:
                D._names_in_repository.cache_clear()

    def test_captions_carry_slot_tag(self):
        for slot in ('early', 'am', 'pm'):
            for offset in (0, 1):
                day = D.MIX_FROM + dt.timedelta(days=offset)
                item = D.mix_item(day, slot, 'creative-v8')
                tag = day.strftime('%Y%m%d') + '-' + slot
                for service in ('tiktok', 'facebook', 'instagram'):
                    text = C.caption(item, service, tag)
                    self.assertTrue(C.has_tag(text, tag), (service, text))
                    self.assertTrue(C.campaign_posts([{'text': text}]), text)
                    self.assertFalse(K.never_posted(text))

    def test_tags_are_per_channel_and_within_the_limits(self):
        lib = D.library()
        for e in [x for x in lib['susie'] if x['ep'] >= 7] + lib['dropclub'] + lib['paperlane']:
            item = {'mix_kind': 'susie', **e}
            for service in ('instagram', 'facebook', 'tiktok'):
                text = C.caption(item, service, '20270104-am')
                tags = re.findall(r'#\w+', text)
                own = e['tags'][service].split()
                self.assertEqual((tags[:len(own)], len(tags)), (own, 5), e['title'])
                self.assertEqual(text.startswith(e['search'] + '\n'), service != 'facebook')
                self.assertTrue(C.has_tag(text, '20270104-am'))
                at = text.splitlines().index(e['question'])
                self.assertRegex(text.splitlines()[at + 1], r'^(Link in bio\.|https://www\.cwhereucheaper\.co\.za/)')

    def test_research_test_has_popular_tags_for_three_days_only_and_the_label_stays(self):
        import post_tags as T
        for day in ('20261226', '20261227', '20261228', '20261229', '20270103'):
            date = dt.datetime.strptime(day, '%Y%m%d').date()
            for slot in ('early', 'am', 'pm'):
                tag, item = f'{day}-{slot}', D.mix_item(date, slot, 'creative-v8')
                if slot == 'early':
                    item = {**item, **T.for_deals([{'name': 'OMO Auto Washing Liquid 3L', 'shop': 'Takealot'}])}
                for service in ('instagram', 'facebook', 'tiktok'):
                    text = C.caption(item, service, tag)
                    test = '20261227' <= day <= '20261229'
                    tags = re.findall(r'#\w+', text)
                    want = (T.TEST_TAGS if test else item['tags'])[service].split()
                    self.assertEqual(tags[:len(want)], want, (tag, service))
                    self.assertEqual(len(tags), 5 if test or day >= T.FIVE_FROM else len(want))
                    self.assertTrue(C.has_tag(text, tag))
                    with patch.object(T, 'TEST_DAYS', ('0', '0')):       # only the hashtags differ
                        usual = C.caption(item, service, tag)
                    self.assertEqual(re.sub(r'#\w+', '', text).split(), re.sub(r'#\w+', '', usual).split())
                    self.assertEqual('isBrandOrganic' in str(C.native_metadata(service, item, tag)), service == 'tiktok')

    def test_round_two_has_trending_tags_that_fit_the_video(self):
        import post_tags as T
        def tags(day, slot, service):
            tag = f'{day:%Y%m%d}-{slot}'
            item = D.mix_item(day, slot, 'creative-v8')
            if slot == 'early':
                item = {**item, **T.for_deals([{'name': 'OMO Auto Washing Liquid 3L', 'shop': 'Takealot'}])}
            text = C.caption(item, service, tag)
            self.assertTrue(C.has_tag(text, tag))
            self.assertEqual('isBrandOrganic' in str(C.native_metadata(service, item, tag)), service == 'tiktok')
            return re.findall(r'#\w+', text)
        days = [dt.date(2026, 12, 30) + dt.timedelta(days=n) for n in range(4)]
        for day in days:
            for slot in ('early', 'am', 'pm'):
                for service in ('tiktok', 'instagram', 'facebook'):
                    self.assertEqual(len(set(tags(day, slot, service))), 5, (day, slot, service))
        self.assertEqual(tags(days[0], 'am', 'tiktok'), '#newyear #funny #animation #relatable #tiktoksouthafrica'.split())
        self.assertEqual([('#newyear' in tags(d, 'am', 'instagram'), '#storytime' in tags(d, 'am', 'instagram')) for d in days],
                         [(True, False), (True, False), (False, True), (False, True)])
        self.assertIn('#lunchbox', tags(days[0], 'pm', 'facebook'))
        self.assertNotIn('#lunchbox', tags(days[2], 'pm', 'facebook'))          # a flask has nothing to do with school
        self.assertIn('#roadtrip', tags(days[2], 'pm', 'facebook'))
        self.assertIn('#2027planner', tags(days[1], 'pm', 'tiktok'))
        self.assertIn('#savingmoney', tags(days[3], 'early', 'tiktok'))

    def test_every_post_has_five_tags_from_3_january(self):
        import post_tags as T
        for n in range(40):
            day = dt.date(2027, 1, 3) + dt.timedelta(days=n)
            for slot in ('early', 'am', 'pm'):
                item = D.mix_item(day, slot, 'creative-v8')
                if item.get('mix_hold'):            # no episode in the library yet
                    continue
                if slot == 'early':
                    item = {**item, **T.for_deals([{'name': 'Something Without A Type', 'shop': 'Takealot'}])}
                for service in ('tiktok', 'instagram', 'facebook'):
                    tags = re.findall(r'#\w+', C.caption(item, service, f'{day:%Y%m%d}-{slot}'))
                    self.assertEqual((len(tags), len({t.lower() for t in tags})), (5, 5), (day, slot, service, tags))
                    if service != 'tiktok':
                        self.assertNotIn('tok', ' '.join(tags).lower())

    def test_facebook_and_tiktok_ask_once_to_follow(self):
        for day in range(27, 32):
            for slot in ('early', 'am', 'pm'):
                tag, item = f'202612{day}-{slot}', D.mix_item(dt.date(2026, 12, day), slot, 'creative-v8')
                item = {'question': 'Which one would you buy?', **item, 'tags': item.get('tags') or {'facebook': '#A', 'tiktok': '#A', 'instagram': '#A'}}
                for service in ('instagram', 'facebook', 'tiktok'):
                    lines = C.caption(item, service, tag).splitlines()
                    ours = service != 'instagram' and slot != 'am' and tag != '20261227-early'
                    self.assertEqual(lines.count(D.FOLLOW), int(ours), (tag, service))
                    if ours:
                        at = lines.index(D.FOLLOW)
                        self.assertEqual(lines[at - 1], item['question'])
                        self.assertRegex(lines[at + 1], r'^(Link in bio\.|https://www\.cwhereucheaper\.co\.za/)')
        for e in D.library()['susie']:
            self.assertIn("Follow so you don't miss the next one", e['caption'])

    def test_paper_lane_is_for_buyers_everywhere(self):
        for e in D.library()['paperlane']:
            self.assertNotIn('africa', (e['search'] + ' ' + ' '.join(e['tags'].values())).lower())

    def test_deal_tags_follow_the_film(self):
        import post_tags as T
        omo, dryer = {'name': 'OMO Auto Washing Liquid 3L', 'shop': 'Amazon'}, {'name': 'Wahl 2000 Watt Hair Dryer', 'shop': "Hirsch's"}
        got = T.for_deals([omo, dryer])
        self.assertEqual(got['search'], 'Washing liquid and hair dryer specials South Africa')
        self.assertEqual(got['tags']['instagram'], '#Specials #SaveMoney #WashingLiquid #AmazonSouthAfrica #SouthAfrica')
        self.assertEqual(T.for_deals([dryer, omo])['tags']['instagram'].split()[3], '#Hirschs')
        unsure = T.for_deals([{'name': 'Washer Hose Accessories compatible with Karcher', 'shop': 'Takealot'}, omo])
        self.assertEqual(unsure['search'], 'Best specials in South Africa')
        self.assertEqual(unsure['tags']['facebook'], '#Specials #SouthAfrica')
        self.assertEqual(got['tags']['tiktok'], '#Specials #SaveMoney #WashingLiquid #SouthAfrica #CWhereUCheaper')
        self.assertNotIn('iddenshop', T.for_deals([{'name': 'Rice', 'shop': 'Hiddenshop'}])['tags']['instagram'])

    def test_retag_changes_only_search_words_and_tags(self):
        import retag_posts as R
        day = dt.date(2026, 12, 26)
        item = D.mix_item(day, 'pm', 'creative-v8')
        old = {**item, 'search': 'Old words', 'tags': {}}
        for service in ('instagram', 'facebook', 'tiktok'):
            before, after = (C.caption(x, service, '20261226-pm') for x in (old, item))
            self.assertNotEqual(before, after)
            self.assertTrue(R.words_kept(before, after, item['title'], item['question']), service)
            self.assertFalse(R.words_kept(before, after.replace('R175', 'R17'), item['title'], item['question']))

    def test_paper_lane_link_keeps_fragment_last(self):
        item = D.mix_item(D.MIX_FROM, 'pm', 'creative-v8')
        text = C.caption(item, 'facebook', '20261219-pm')
        self.assertRegex(text, r'/paper-lane/study\?utm_source=facebook\S*utm_content=20261219-pm\n')

    def test_dropclub_caption_is_honest_preorder(self):
        item = D.mix_item(D.MIX_FROM + dt.timedelta(days=1), 'pm', 'creative-v8')
        text = C.caption(item, 'instagram', '20261220-pm')
        self.assertIn('Pre-order', text)
        self.assertIn('/the-drop-club-sa/product/', text)

    def test_names_never_posted_are_found_anywhere(self):
        self.assertIn((10, 'e26419b5a92f37c7bdc7332b'), K.NEVER_POSTED)      # the real one must stay in the list
        for words in ('Hiddenshop', "Hidden'shop Food", 'www.hiddenshop.co.za', 'MyHiddenshopDeal'):
            self.assertTrue(K.never_posted('Rice 2kg', words), words)
        self.assertFalse(K.never_posted('Hidden shop', 'Takealot', ''))

    def test_parse_deals_skips_a_shop_never_posted(self):
        deals = D.parse_deals(SAMPLE)
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0]['shop'], 'Yuppiechef')
        self.assertEqual(deals[0]['price'], 'R149.00')
        self.assertEqual(deals[0]['usual'], 'R249.00')

    def test_an_empty_deals_page_is_read_again(self):
        pages = [b'<div class="h3-deals tdl"></div>', SAMPLE.encode()]
        with patch.object(D.urllib.request, 'urlopen', side_effect=lambda *a, **k: io.BytesIO(pages.pop(0))), patch.object(D.time, 'sleep') as slept:
            self.assertEqual([d['name'] for d in D.fetch_deals()], ['Humble & Mash Basket, Small'])
        slept.assert_called_once_with(45)

    def test_tiktok_gets_its_own_card_when_a_deal_is_on_its_list(self):
        import sys
        from types import SimpleNamespace
        deal = lambda n: {'name': n, 'price': 'R10', 'shop': 'Takealot', 'usual': 'R20', 'save': 'R10 cheaper than usual', 'checked': ''}
        found = [deal(n) for n in ('Creatine 500g', 'Kettle', 'Toaster', 'Iron', 'Fan', 'Rice')]
        item, made = D.mix_item(dt.date(2026, 12, 31), 'early', 'creative-v8'), []

        def render(deals, script, day, work, destination):
            made.append([d['name'] for d in deals]); Path(destination).write_bytes(b'x'); return {}
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {'mix_deals': SimpleNamespace(render=render)}), patch.object(D, '_probe', return_value=(1080, 1920, 20.0)), \
             patch.object(D, '_sheet'), patch.object(D.subprocess, 'run'):
            meta = D.render_mix(item, '20261231-early', Path(folder, 'a.mp4'), folder, fetch=lambda: found)
            self.assertTrue(Path(folder, meta['tiktok_video']).exists())
            self.assertNotIn('tiktok_video', D.render_mix(item, '20261231-early', Path(folder, 'a.mp4'), folder, fetch=lambda: found[1:]))
        self.assertEqual(made[:2], [['Creatine 500g', 'Kettle', 'Toaster', 'Iron', 'Fan'], ['Kettle', 'Toaster', 'Iron', 'Fan', 'Rice']])

    def test_the_spare_card_follows_the_films_rules(self):
        deal = lambda n: {'name': n}
        names = lambda *n: [d['name'] for d in D.for_the_card([deal(x) for x in n])]
        self.assertEqual(names('Colgate Total Toothpaste 75ml', 'Colgate Charcoal Toothpaste, 75ml', 'RYOBI 18V Li-Ion Multi Purpose Tool', 'K\u00c4RCHER Pressure Washers Trigger',
                               'LG Washer Dryer', 'Excella Sunflower Oil - 4 x 5L', 'Philips Kettle'),
                         ['Colgate Total Toothpaste 75ml', 'LG Washer Dryer', 'Excella Sunflower Oil - 4 x 5L', 'Philips Kettle'])
        self.assertEqual(len(names('Colgate Total Toothpaste 75ml', 'Colgate Charcoal Toothpaste, 75ml', 'Philips Kettle')), 3)

    def test_deals_wait_until_evening_before(self):
        item = D.mix_item(dt.date(2026, 12, 21), 'early', 'creative-v8')
        early = dt.datetime(2026, 12, 20, 12, 0, tzinfo=C.SAST)
        late = dt.datetime(2026, 12, 20, 19, 0, tzinfo=C.SAST)
        self.assertTrue(C.mix_wait(item, dt.date(2026, 12, 21), 'early', early, {}))
        self.assertFalse(C.mix_wait(item, dt.date(2026, 12, 21), 'early', late, {}))

    def test_library_slot_pending_even_when_render_budget_is_used(self):
        from unittest.mock import patch
        now = dt.datetime(2026, 12, 17, 23, 50, tzinfo=C.SAST)
        with patch.object(C, 'read_release', return_value=None), \
             patch.object(C, 'render_budget', return_value={'a': 1, 'b': 1, 'c': 1}):
            self.assertTrue(C.ahead_work_pending(now))

    def test_fifteen_hundred_dropclub_posts_stop(self):
        import dropclub
        self.assertTrue(all(p['due'].date() < D.MIX_FROM for p in dropclub.plan()))


if __name__ == '__main__':
    unittest.main()
