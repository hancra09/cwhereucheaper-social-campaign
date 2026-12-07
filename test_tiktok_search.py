"""TikTok search captions (owner approved 7 Dec 2026 22:51 SAST)."""
import unittest

import campaign
import deals


DEAL = {'title': 'Same Selati White Sugar 5kg, R111.01 apart', 'hook_style': 'deal',
        'caption': 'Selati White Sugar 5kg: R79.99 at Checkers vs R191 at Pick n Pay on CWhereUCheaper '
                   '(checked 8 Dec and 8 Dec). Prices and stock change, so confirm at the shop. '
                   'Search anything free, link in bio.',
        'search_phrase': 'Cheapest Selati White Sugar 5kg in South Africa',
        'search_hashtags': '#Selati #Checkers #SouthAfrica #Specials',
        'creative_version': campaign.ENTERTAINMENT_VERSION, 'is_example': False, 'format': 'pov'}


class TikTokSearchCaption(unittest.TestCase):
    def test_tiktok_caption_opens_with_the_search_phrase_and_has_no_link(self):
        text = campaign.caption(DEAL, 'tiktok', '20261209-am')
        self.assertTrue(text.startswith('Cheapest Selati White Sugar 5kg in South Africa\n\n'))
        self.assertNotIn('http', text)
        self.assertIn('AI narration and illustrative visuals.', text)
        self.assertTrue(text.endswith('#Selati #Checkers #SouthAfrica #Specials (ref 20261209-am)'))
        self.assertEqual(text.count('#'), 4)

    def test_the_ref_marker_still_reconciles_the_slot(self):
        text = campaign.caption(DEAL, 'tiktok', '20261209-am')
        self.assertTrue(campaign.has_tag(text, '20261209-am'))
        self.assertTrue(campaign.has_tag(text.replace('\n', ' '), '20261209-am'))
        self.assertFalse(campaign.has_tag(text, '20261209-pm'))
        self.assertTrue(campaign.has_tag('x utm_content=20261209-am\n', '20261209-am'))

    def test_other_channels_and_giveaway_posts_keep_their_caption(self):
        for service in ('facebook', 'youtube'):
            self.assertIn('utm_content=20261209-am', campaign.caption(DEAL, service, '20261209-am'))
        giveaway = {**DEAL, 'hook_style': None, 'is_example': True}
        self.assertIn('utm_content=20261209-pm', campaign.caption(giveaway, 'tiktok', '20261209-pm'))

    def test_story_bank_posts_use_search_hashtags_too(self):
        story = {**DEAL, 'hook_style': 'numbers', 'is_example': True, 'title': 'Big bottle bias',
                 'caption': 'Bigger is not always cheaper. Free account, link in bio.'}
        story.pop('search_phrase'); story.pop('search_hashtags')
        text = campaign.caption(story, 'tiktok', '20261209-early')
        self.assertTrue(text.startswith('Big bottle bias\n\n'))
        self.assertIn('Search free: link in bio.', text)
        self.assertIn('#GroceryPrices #SaveMoney #SouthAfrica (ref 20261209-early)', text)


class SearchTerms(unittest.TestCase):
    def test_phrase_and_specific_hashtags(self):
        self.assertEqual(deals.search_terms('Selati White Sugar 5kg', ['Checkers', 'Pick n Pay']),
                         ('Cheapest Selati White Sugar 5kg in South Africa', '#Selati #Checkers #SouthAfrica #Specials'))
        self.assertEqual(deals.search_terms('PS5 DualSense Controller - Remix Green (CFI)', ["Hirsch's"])[1],
                         '#PS5 #Hirschs #SouthAfrica #Specials')
        self.assertEqual(deals.search_terms('NIVEA MEN Shower Gel 250ml', ['Takealot'])[1],
                         '#Nivea #Takealot #SouthAfrica #Specials')

    def test_real_special_hook_says_the_product_first(self):
        story = deals.drop_story({'name': 'Kenwood 45cm Fan', 'shop': "Hirsch's", 'now': 999.99, 'usual': 1499.99,
                                  'gap': 500.0, 'cut_on': '5 Dec', 'found_sast': '2026-12-07T09:00'})
        self.assertTrue(story['hook'][1].startswith('Kenwood 45cm Fan: a real special'))


if __name__ == '__main__':
    unittest.main()
