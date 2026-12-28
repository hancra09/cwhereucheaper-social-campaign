"""Owner request 6 Dec 2026: fewer Buffer calls, one safe render retry, retired slots."""
import datetime as dt
import json
import os
import unittest
from unittest.mock import patch

import campaign as c

V = c.ENTERTAINMENT_VERSION
NOW = dt.datetime(2026, 12, 6, 9, 0, tzinfo=c.SAST)


def release(ledger, video=True):
    return {'id': 1, 'body': json.dumps(ledger), 'assets': [{'name': 'video.mp4'}] if video else []}


def scheduled(tag):
    return release({'content': {'creative_version': V}, 'render_attempted': True,
                    'posts': {s: {'status': 'scheduled'} for s in c.slot_channels(tag)}})


class RenderRetry(unittest.TestCase):
    def cut_off(self, **extra):
        return {'render_attempted': True, 'creative_attempted': True, 'creative_attempt_version': V,
                'creative_attempt_run': '111', **extra}

    def test_cut_off_local_render_gets_exactly_one_retry_from_a_later_run(self):
        with patch.dict(os.environ, {'GITHUB_RUN_ID': '222'}):
            self.assertTrue(c.render_retry_allowed(self.cut_off(), False, False))
            self.assertFalse(c.render_retry_allowed(self.cut_off(render_retry_used=True), False, False))
        with patch.dict(os.environ, {'GITHUB_RUN_ID': '111'}):
            self.assertFalse(c.render_retry_allowed(self.cut_off(), False, False))

    def test_no_retry_when_anything_was_sent_or_an_external_job_exists(self):
        with patch.dict(os.environ, {'GITHUB_RUN_ID': '222'}):
            for extra in ({'posts': {'tiktok': {}}}, {'pending_service': 'tiktok'}, {'render_job': 'j1'},
                          {'creative_attempt_version': 'creative-v1'}):
                self.assertFalse(c.render_retry_allowed(self.cut_off(**extra), False, False), extra)
            self.assertFalse(c.render_retry_allowed(self.cut_off(), True, False))
            self.assertFalse(c.render_retry_allowed(self.cut_off(), False, True))

    def test_render_attempt_records_its_run(self):
        self.assertIn("ledger['creative_attempt_run'] = os.environ.get('GITHUB_RUN_ID')",
                      __import__('pathlib').Path(c.__file__).read_text())


class IdleRuns(unittest.TestCase):
    def releases(self, mapping):
        return patch.object(c, 'read_release', side_effect=lambda tag: mapping.get(tag))

    def window_tags(self):
        tags, day = [], NOW.date()
        while day <= (NOW + dt.timedelta(hours=c.PREPARE_HOURS)).date():
            for slot, when in c.SLOTS.items():
                due = dt.datetime.combine(day, when, c.SAST)
                if NOW + dt.timedelta(minutes=20) <= due <= NOW + dt.timedelta(hours=c.PREPARE_HOURS):
                    tags.append(day.strftime('%Y%m%d') + '-' + slot)
            day += dt.timedelta(days=1)
        return tags

    def test_fully_scheduled_window_needs_no_buffer_call(self):
        mapping = {t: scheduled(t) for t in self.window_tags()}
        with self.releases(mapping), patch.object(c, 'buffer') as api, patch.object(c, 'render_budget', return_value=[]):
            self.assertFalse(c.ahead_work_pending(NOW))
            api.assert_not_called()

    def test_empty_slot_with_render_budget_left_is_work(self):
        tags = self.window_tags()
        mapping = {t: scheduled(t) for t in tags[:-1]}
        with self.releases(mapping), patch.object(c, 'render_budget', return_value=[]):
            self.assertTrue(c.ahead_work_pending(NOW))

    def test_empty_slot_waits_when_todays_renders_are_used(self):
        tags = self.window_tags()
        mapping = {t: scheduled(t) for t in tags[:-1]}
        with self.releases(mapping), patch.object(c, 'render_budget', return_value=['a', 'b', 'c']):
            self.assertFalse(c.ahead_work_pending(NOW))

    def test_uncertain_send_or_legacy_card_is_work(self):
        tags = self.window_tags()
        for change in ({'pending_service': 'tiktok'}, {'content': {'creative_version': 'creative-v2'}}):
            mapping = {t: scheduled(t) for t in tags}
            ledger = json.loads(mapping[tags[0]]['body']); ledger.update(change)
            mapping[tags[0]] = release(ledger)
            with self.releases(mapping), patch.object(c, 'render_budget', return_value=[]):
                self.assertTrue(c.ahead_work_pending(NOW), change)


class BufferCache(unittest.TestCase):
    def tearDown(self):
        c._BUFFER_CACHE.clear()
        c._BUFFER_CACHE_ON = False

    def test_repeat_reads_reuse_answer_until_a_change(self):
        c._BUFFER_CACHE_ON = True
        with patch.object(c, '_buffer_call', return_value={'channels': []}) as call:
            c.buffer('query{channels}'); c.buffer('query{channels}')
            self.assertEqual(call.call_count, 1)
            c.buffer('mutation{editPost}')
            c.buffer('query{channels}')
            self.assertEqual(call.call_count, 3)

    def test_cache_is_off_outside_live_runs(self):
        with patch.object(c, '_buffer_call', return_value={}) as call:
            c.buffer('query{x}'); c.buffer('query{x}')
            self.assertEqual(call.call_count, 2)


class RetiredSlot(unittest.TestCase):
    def test_audit_skips_owner_retired_slot_only(self):
        real = dt.datetime
        now = real(2026, 12, 6, 8, 20, tzinfo=c.SAST)

        class Frozen(real):
            @classmethod
            def now(cls, tz=None):
                return now
        posts = []
        day = now.date() - dt.timedelta(days=c.AUDIT_DAYS - 1)
        while day <= now.date():
            for slot, when in c.SLOTS.items():
                tag = day.strftime('%Y%m%d') + '-' + slot
                if tag == '20261203-am' or dt.datetime.combine(day, when, c.SAST) > now - dt.timedelta(minutes=15):
                    continue
                for service, channel in c.slot_channels(tag).items():
                    posts.append({'channelId': channel, 'status': 'sent',
                                  'text': 'utm_campaign=retention_first_story\nutm_content=' + tag + '\n'})
            day += dt.timedelta(days=1)
        retired = {'20261203-am': release({'retired': 'owner approved'}, video=False)}
        with patch.object(c.dt, 'datetime', Frozen), patch.object(c, 'existing_posts', return_value=posts), \
                patch.object(c, 'publish_response_evidence'), patch.object(c, 'Path'):
            with patch.object(c, 'read_release', side_effect=lambda t: retired.get(t)):
                c.audit()
            with patch.object(c, 'read_release', return_value=None):
                c.audit()  # listed in RETIRED_SLOTS by the owner
                drafts = [{'channelId': ch, 'status': 'draft', 'text': words} for ch, words in
                          zip(c.slot_channels('20261203-am').values(), ('x\nutm_content=20261203-am\n', 'x #fyp (ref 20261203-am)'))]
                with patch.object(c, 'existing_posts', return_value=posts + drafts):
                    c.audit()  # its posts kept as drafts, on TikTok too, are not a failure
                with patch.dict(c.RETIRED_SLOTS, clear=True):
                    with self.assertRaisesRegex(RuntimeError, '20261203-am'):
                        c.audit()


if __name__ == '__main__':
    unittest.main()
