import unittest

from flipfinder.models import Listing
from flipfinder.sources.files import FileSource
from flipfinder.valuation import find_deals, is_junk, estimate_resale


def L(t, p, s=0):
    return Listing("x", t, p, s)


class T(unittest.TestCase):
    def test_junk(self):
        self.assertTrue(is_junk("Switch for parts not working"))
        self.assertFalse(is_junk("Switch OLED white"))

    def test_needs_enough_comps(self):
        self.assertIsNone(estimate_resale([L("a", 10)] * 3))

    def test_finds_underpriced(self):
        pool = [L("Switch", 300)] * 10 + [L("Switch cheap", 180)]
        deals = find_deals(pool, pool, min_profit=15)
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0].listing.price, 180)
        self.assertGreater(deals[0].profit, 40)

    def test_junk_not_flagged(self):
        pool = [L("Switch", 300)] * 10 + [L("Switch for parts", 50)]
        self.assertEqual(find_deals(pool, pool), [])

    def test_sample_csv(self):
        pool = FileSource("flipfinder/sample_listings.csv").search("switch")
        deals = find_deals(pool, pool, min_profit=15)
        self.assertTrue(deals and deals[0].listing.price == 165)


if __name__ == "__main__":
    unittest.main()


class AlertTests(unittest.TestCase):
    def test_dedupe(self):
        from flipfinder import alerts
        pool = [L("Switch", 300)] * 10 + [L("Switch cheap", 180)]
        deals = find_deals(pool, pool)
        seen = set()
        self.assertEqual(len(alerts.fresh(deals, seen)), 1)
        self.assertEqual(len(alerts.fresh(deals, seen)), 0)
