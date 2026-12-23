import datetime as dt
import json
import unittest
from pathlib import Path

import daily_mix as D
import campaign as C

SAMPLE = ('<div class="h3-deals tdl"><article class="h3-deal"><span class="ph"><img src="x"></span>'
          '<span class="save">R100.00 cheaper than usual</span><h3><a href="/o/a">Humble &amp; Mash Basket, Small</a></h3>'
          '<span class="pr"><strong>R149.00</strong><span>at Yuppiechef</span><span>usually R249.00</span></span>'
          '<small>Checked today, 13:42</small></article>'
          '<article class="h3-deal"><span class="save">R5.00 cheaper than usual</span><h3><a href="/o/b">Woolworths thing</a></h3>'
          '<span class="pr"><strong>R10.00</strong><span>at Woolworths</span><span>usually R15.00</span></span></article></div>')


class DailyMix(unittest.TestCase):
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
            self.assertTrue((D.LIBRARY_DIR / film['instead_of']).is_file())
            if D.kind_for(day, slot) != 'susie':
                later = day + dt.timedelta(days=2 * len(lib[D.kind_for(day, slot)]))
                self.assertEqual(D.mix_item(later, slot, 'v')['asset'], film['instead_of'])

    def test_library_assets_unique(self):
        lib = D.library()
        assets = [e['asset'] for k in D.LIBRARY_KINDS for e in lib[k]]
        self.assertEqual(len(assets), len(set(assets)))
        self.assertEqual([e['ep'] for e in lib['susie']], list(range(1, len(lib['susie']) + 1)))
        for name in assets:
            self.assertEqual((D.LIBRARY_DIR / name).read_bytes()[4:8], b'ftyp', name)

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
                    self.assertNotIn('woolworths', text.lower())

    def test_paper_lane_link_keeps_fragment_last(self):
        item = D.mix_item(D.MIX_FROM, 'pm', 'creative-v8')
        text = C.caption(item, 'facebook', '20261219-pm')
        self.assertRegex(text, r'/paper-lane/study\?utm_source=facebook\S*utm_content=20261219-pm\n')

    def test_dropclub_caption_is_honest_preorder(self):
        item = D.mix_item(D.MIX_FROM + dt.timedelta(days=1), 'pm', 'creative-v8')
        text = C.caption(item, 'instagram', '20261220-pm')
        self.assertIn('Pre-order', text)
        self.assertIn('/the-drop-club-sa/product/', text)

    def test_parse_deals_skips_woolworths(self):
        deals = D.parse_deals(SAMPLE)
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0]['shop'], 'Yuppiechef')
        self.assertEqual(deals[0]['price'], 'R149.00')
        self.assertEqual(deals[0]['usual'], 'R249.00')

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
