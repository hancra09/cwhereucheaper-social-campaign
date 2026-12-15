import json
import unittest

import creative_3d as c3
import deals
import stories

DEAL = {'query': 'jacobs kronung', 'gap': 59.42, 'found_sast': '2026-12-14T15:00+02:00',
        'cheap': {'shop': 'Amazon', 'price': 150.57, 'total': 150.57, 'name': 'Jacobs Kronung Instant Coffee 200g', 'checked': '14 Dec, 01:44'},
        'dear': {'shop': 'Pick n Pay', 'price': 134.99, 'total': 209.99, 'name': 'Jacobs Kronung Instant Coffee 200g', 'checked': '12 Dec, 05:23'}}
NARRATION = {'cuts': [0, 3.4, 8.0, 11.6, 14.8, 16.8]}


def cfg():
    story = deals.deal_story(DEAL)
    return {'title': story['title'], 'deal': DEAL, 'site_query': 'jacobs kronung',
            'beats': (story['hook'], story['setup'], story['reveal'], stories.BRIDGE, stories.CTA)}


class Spec(unittest.TestCase):
    def test_deal_spec_uses_real_prices_and_credits_the_photo(self):
        photo = {'file': 'product.png', 'ratio': .58, 'credit': 'Open Food Facts',
                 'page': 'https://world.openfoodfacts.org/product/7622300001568'}
        spec = c3.build_spec(cfg(), NARRATION, photo)
        self.assertEqual(spec['kind'], 'deal')
        self.assertEqual((spec['dear']['price'], spec['cheap']['price']), ('R209.99', 'R150.57'))
        self.assertEqual(spec['reveal'][0][0], 'R59 CHEAPER')
        self.assertEqual(spec['beats'][1], [3.4, 8.0])
        self.assertIn('12 Dec, 05:23 and 14 Dec, 01:44', spec['legal'][0])
        self.assertTrue(any('Open Food Facts contributors, CC BY-SA' in line for line in spec['legal']))
        self.assertEqual(spec['product']['photo'], 'product.png')

    def test_no_photo_means_no_pack_and_no_credit(self):
        spec = c3.build_spec(cfg(), NARRATION, None)
        self.assertIsNone(spec['product']['photo'])
        self.assertFalse(any('CC BY-SA' in line for line in spec['legal']))

    def test_story_posts_get_headline_spec_and_example_note(self):
        item = {'title': 'T', 'is_example': True, 'tags': (('SHOP A', 'R45'), ('SHOP B', 'R38')),
                'beats': (('ONE', 'a'), ('TWO', 'b'), ('THREE', 'c'), stories.BRIDGE, stories.CTA)}
        spec = c3.build_spec(item, NARRATION, None)
        self.assertEqual(spec['kind'], 'promo')
        self.assertEqual(spec['titles'], ['ONE', 'TWO', 'THREE'])
        self.assertIn('Illustrative example prices', spec['legal'][0])

    def test_five_beats_are_required(self):
        with self.assertRaises(ValueError):
            c3.build_spec(cfg(), {'cuts': [0, 1, 2]}, None)


class Photo(unittest.TestCase):
    def fetch(self, products):
        return lambda url: json.dumps({'products': products}).encode()

    def test_brand_and_size_must_match(self):
        good = {'code': '7622300001568', 'product_name': 'Café krönung gold', 'brands': 'Jacobs', 'quantity': '200g',
                'image_front_url': 'https://images.openfoodfacts.org/images/products/762/230/000/1568/front_fr.3.400.jpg'}
        wrong_size = dict(good, quantity='100g', code='1')
        other_brand = dict(good, brands='Nescafe', code='2')
        found = c3.find_photo('Jacobs Kronung Instant Coffee 200g', fetch=self.fetch([wrong_size, other_brand, good]))
        self.assertEqual(found['code'], '7622300001568')
        self.assertTrue(found['image'].endswith('front_fr.3.full.jpg'))
        self.assertIsNone(c3.find_photo('Jacobs Kronung Instant Coffee 200g', fetch=self.fetch([wrong_size, other_brand])))

    def test_deal_script_is_short_and_says_the_saving(self):
        story = deals.deal_story(DEAL)
        self.assertEqual(story['hook'][0], 'SAME ITEM. DIFFERENT PRICE.')
        self.assertIn('R59 cheaper at Amazon, with delivery', story['reveal'][1])


if __name__ == '__main__':
    unittest.main()


class KnownPhoto(unittest.TestCase):
    def test_known_barcode_is_used_first(self):
        calls = []
        def fetch(url):
            calls.append(url)
            return json.dumps({'product': {'product_name': 'Café krönung gold',
                'image_front_url': 'https://images.openfoodfacts.org/images/products/762/230/000/1568/front_fr.3.400.jpg'}}).encode()
        found = c3.find_photo('Jacobs Kronung Instant Coffee 200g', fetch=fetch)
        self.assertEqual(found['code'], '7622300001568')
        self.assertIn('/api/v2/product/7622300001568', calls[0])
        self.assertTrue(found['image'].endswith('.full.jpg'))
