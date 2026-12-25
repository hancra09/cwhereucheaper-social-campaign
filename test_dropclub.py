import datetime as dt
import json
import re
import unittest

import dropclub
from cinematic import kinds

SAST = dropclub.SAST
CH = {'tiktok': 't', 'facebook': 'f', 'instagram': 'i'}


class DropClubTest(unittest.TestCase):
    def setUp(self):
        self.releases = {}
        self.calls = []

    def gh(self, path, body=None, method=None):
        if path == 'releases/tags/' + dropclub.LEDGER_TAG:
            if 'r' not in self.releases:
                raise RuntimeError('404')
            return self.releases['r']
        if path == 'releases' and method == 'POST':
            self.releases['r'] = {'id': 1, 'body': body['body']}
            return self.releases['r']
        if method == 'PATCH':
            self.releases['r']['body'] = body['body']
            return self.releases['r']
        raise AssertionError(path)

    def buffer(self, query, variables=None):
        self.calls.append(variables['input'])
        return {'createPost': {'post': {'id': 'p%d' % len(self.calls), 'status': 'scheduled'}}}

    def run_at(self, when, live=()):
        return dropclub.schedule(when, gh=self.gh, buffer=self.buffer, channels=CH, post_fields='id status',
                                 existing_posts=lambda now: list(live))

    def test_plan_is_valid(self):
        posts = dropclub.plan()
        # From 19 Dec 2026 Drop Club videos go out in the 18:30 daily mix, so the 15:00 list ends on 18 Dec.
        self.assertGreaterEqual(len(posts), 2)
        for p in posts:
            self.assertEqual(p['due'].hour, 15)
            self.assertFalse(kinds.never_posted(json.dumps(p, default=str)))

    def test_captions_never_look_like_campaign_slots(self):
        for p in dropclub.plan():
            for service in CH:
                text = dropclub.caption(p, service)
                self.assertIsNone(re.search(r'\bref \d{8}-(?:early|am|pm)', text))
                for name in ('30_day_shopping_tips', 'evergreen_shopping_tips', 'entertainment_trial', 'retention_first_story'):
                    self.assertNotIn('utm_campaign=' + name, text)
                self.assertIn('AI narration', text)

    def test_tiktok_caption_starts_with_search_phrase(self):
        for p in dropclub.plan():
            if p.get('search'):
                self.assertTrue(dropclub.caption(p, 'tiktok').startswith(p['search'] + '\n'))
                self.assertTrue(dropclub.caption(p, 'facebook').startswith(p['title']))

    def test_schedules_once_per_channel_and_never_twice(self):
        now = dt.datetime(2026, 12, 16, 16, 0, tzinfo=SAST)
        self.assertEqual(self.run_at(now), 6)  # 17 and 18 Dec are inside 48 hours
        first = len(self.calls)
        self.run_at(now)
        self.assertEqual(len(self.calls), first)
        ledger = json.loads(self.releases['r']['body'])
        self.assertTrue(ledger['dc-20261217-kit']['done'])

    def test_nothing_due_means_no_buffer_call(self):
        now = dt.datetime(2026, 12, 1, 9, 0, tzinfo=SAST)
        self.assertEqual(self.run_at(now), 0)
        self.assertEqual(self.calls, [])

    def test_existing_buffer_post_is_not_duplicated(self):
        now = dt.datetime(2026, 12, 16, 9, 0, tzinfo=SAST)
        p = dropclub.plan()[0]
        live = [{'channelId': c, 'text': dropclub.caption(p, s)} for s, c in CH.items()]
        self.assertEqual(self.run_at(now, live), 0)


if __name__ == '__main__':
    unittest.main()
