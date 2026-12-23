"""Every finished story has words that fit its length and a tune that plays."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent / 'cinematic'
sys.path.insert(0, str(HERE))
import story_film  # noqa: E402
from tunes import Band  # noqa: E402


class Stories(unittest.TestCase):
    def test_each_story(self):
        for path in sorted((HERE / 'plans').glob('*.json')):
            plan = json.loads(path.read_text())
            if not plan.get('story') or not (HERE / 'stories' / (plan['story'] + '.py')).exists():
                continue
            with self.subTest(plan['story']):
                s = story_film.script(plan['story'])
                for a, b, _, _, rows in s['WORDS']:
                    self.assertTrue(0 <= a < b <= s['SECONDS'] and b - a >= 1.2 and rows)
                times = [t for t, _ in s['SAY']]
                self.assertEqual(times, sorted(times))
                band = Band(s['SECONDS'] + 2.4)
                s['music'](band)
                self.assertTrue(np.isfinite(band.L).all() and np.abs(band.L).max() > .05)
                seconds = band.L[:int(s['SECONDS']) * 48000].reshape(-1, 48000, 2)
                self.assertGreater(np.abs(seconds).max((1, 2)).min(), .002, 'a silent second')


if __name__ == '__main__':
    unittest.main()
