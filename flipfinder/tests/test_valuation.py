import unittest
from datetime import datetime, timedelta, timezone

from flipfinder import alerts
from flipfinder.history import History
from flipfinder.models import Listing
from flipfinder.sources.files import FileSource
from flipfinder.valuation import (estimate_resale, find_deals, is_junk, matches_query, max_buy_price)


def L(t, p, s=0, **kw):
    return Listing("x", t, p, s, **kw)


MARKET = [L("Switch OLED", 300)] * 10


class T(unittest.TestCase):
    def test_junk(self):
        self.assertTrue(is_junk("Switch for parts not working"))
        self.assertFalse(is_junk("Switch OLED white"))

    def test_needs_enough_comps(self):
        self.assertIsNone(estimate_resale([L("a", 10)] * 3))

    def test_finds_underpriced(self):
        pool = MARKET + [L("Switch OLED cheap", 180)]
        d = find_deals(pool, pool, min_profit=15)
        self.assertEqual(len(d), 1)
        self.assertGreater(d[0].profit, 40)
        self.assertLess(d[0].max_buy, 300)

    def test_junk_not_flagged(self):
        pool = MARKET + [L("Switch OLED for parts", 50)]
        self.assertEqual(find_deals(pool, pool), [])

    def test_query_match_excludes_other_models(self):
        self.assertTrue(matches_query("Nintendo Switch OLED white", "switch oled"))
        self.assertFalse(matches_query("Nintendo Switch Lite", "switch oled"))

    def test_max_buy_meets_both_targets(self):
        mb = max_buy_price(300, 40, 6, 20, 0.25)
        self.assertLessEqual(mb, 300 - 40 - 6 - 20)
        self.assertLessEqual(mb * 1.25, 300 - 40 - 6 + 0.01)

    def test_budget_and_seller_filters(self):
        pool = MARKET + [L("Switch OLED a", 150), L("Switch OLED b", 150, seller_pct=90)]
        self.assertEqual(len(find_deals(pool, pool, max_price=100)), 0)
        self.assertEqual(len(find_deals(pool, pool, min_seller_pct=97)), 1)

    def test_auction_window_and_uplift(self):
        soon = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
        late = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
        pool = MARKET + [L("Switch OLED auc", 150, is_auction=True, ends_at=soon),
                         L("Switch OLED auc2", 150, is_auction=True, ends_at=late)]
        d = find_deals(pool, pool)
        self.assertEqual([x.listing.title for x in d], ["Switch OLED auc"])
        self.assertTrue(any("don't bid above" in n for n in d[0].notes))

    def test_best_offer_suggestion(self):
        pool = MARKET + [L("Switch OLED offers", 280, best_offer=True)]
        d = find_deals(pool, pool)
        self.assertEqual(len(d), 1)
        self.assertIsNotNone(d[0].offer)
        self.assertGreaterEqual(d[0].offer_profit, 15)

    def test_sell_platform_changes_profit(self):
        pool = MARKET + [L("Switch OLED x", 180)]
        a = find_deals(pool, pool, sell_on="ebay")[0].profit
        b = find_deals(pool, pool, sell_on="local")[0].profit
        self.assertGreater(b, a)

    def test_sample_csv(self):
        pool = FileSource("flipfinder/sample_listings.csv").search("switch")
        d = find_deals(pool, pool, query="nintendo switch oled")
        self.assertTrue(d and d[0].listing.price == 165)

    def test_history_trend(self):
        h = History(":memory:")
        for _ in range(3):
            h.record_estimate("q", 400, 20)
        self.assertEqual(h.median_30d("q"), 400)
        pool = MARKET + [L("Switch OLED x", 150)]
        d = find_deals(pool, pool, history_median=400)
        self.assertTrue(any("softening" in n for n in d[0].notes))


class EbayParseTests(unittest.TestCase):
    def test_parse_item_summary(self):
        from flipfinder.sources.ebay import EbaySource
        l = EbaySource._parse({
            "title": "Switch OLED", "price": {"value": "199.99"}, "buyingOptions": ["FIXED_PRICE", "BEST_OFFER"],
            "shippingOptions": [{"shippingCost": {"value": "7.5"}}], "itemWebUrl": "u",
            "seller": {"feedbackPercentage": "99.5", "feedbackScore": 1200}})
        self.assertEqual((l.price, l.shipping, l.best_offer, l.seller_pct), (199.99, 7.5, True, 99.5))
        self.assertIsNone(EbaySource._parse({"title": "no price"}))


class AlertTests(unittest.TestCase):
    def test_dedupe(self):
        pool = MARKET + [L("Switch OLED cheap", 180)]
        deals = find_deals(pool, pool)
        seen = set()
        self.assertEqual(len(alerts.fresh(deals, seen)), 1)
        self.assertEqual(len(alerts.fresh(deals, seen)), 0)


if __name__ == "__main__":
    unittest.main()


class ReportTests(unittest.TestCase):
    def test_render_deals_errors_and_escaping(self):
        from flipfinder.report import render
        pool = MARKET + [L("Switch OLED <script>x</script>", 180, url="https://e.com/1?a=1&b='2'")]
        deals = find_deals(pool, pool)
        page = render([("switch oled", d) for d in deals], [("levi 501", "Set EBAY_CLIENT_ID")], ["switch oled", "levi 501"])
        self.assertIn("+$", page)
        self.assertIn("Set EBAY_CLIENT_ID", page)
        self.assertNotIn("<script>x", page)
        self.assertIn("noindex", page)

    def test_render_empty(self):
        from flipfinder.report import render
        self.assertIn("No deals right now", render([], [], ["q"]))
