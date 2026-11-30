"""Offline tests: extract.js run in headless Chromium on saved page text. No network.

tests/fixtures/*.txt are the visible text of two real result pages (saved 2026-11-30); the rest are built
here to cover a no-break space in the count, a single ad and a rate-limit page.
"""
import html
import sys
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from atc_lookup import EXTRACT  # noqa: E402

FIX = HERE / "fixtures"


def page_text(name):
    return (FIX / name).read_text(encoding="utf-8")


class ExtractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()
        cls.page = cls.browser.new_page()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def run_on(self, text):
        self.page.set_content("<pre>" + html.escape(text) + "</pre>")
        return self.page.evaluate(EXTRACT)

    def test_domain_with_several_advertisers(self):
        r = self.run_on(page_text("domain-multi.txt"))
        self.assertEqual(r["query"], "ikea.com")
        self.assertEqual(r["adCount"], "~2K")
        self.assertEqual(r["advertisers"], ["Dentsu Czech Republic s.r.o.", "WPP Media Poland Sp. z o.o."])
        self.assertIn("WPP Media Poland Sp. z o.o.", r["verified"])
        self.assertFalse(r["empty"])
        self.assertFalse(r["rateLimited"])

    def test_domain_without_ads(self):
        r = self.run_on(page_text("domain-none.txt"))
        self.assertTrue(r["empty"])
        self.assertEqual(r["adCount"], "0")
        self.assertEqual(r["advertisers"], [])

    def test_count_with_no_break_space_and_single_ad(self):
        base = page_text("domain-multi.txt")
        r = self.run_on(base.replace("~2K ads", "1 234 ads"))
        self.assertEqual(r["adCount"], "1 234")
        r = self.run_on(base.replace("~2K ads", "1 ad"))
        self.assertEqual(r["adCount"], "1")
        r = self.run_on(base.replace("~2K ads", "10 ads"))
        self.assertEqual(r["adCount"], "10")
        self.assertFalse(r["empty"], "10 ads must not read as an empty result")

    def test_rate_limit_page_is_flagged_not_read_as_no_ads(self):
        r = self.run_on("Ads Transparency Center\nError 429\nToo many requests. Please try again later.")
        self.assertTrue(r["rateLimited"])
        self.assertIsNone(r["adCount"])
        self.assertFalse(r["empty"])

    def test_format_filter_page(self):
        # saved live with format=VIDEO: the filter row reads "Video / close" instead of "All formats"
        r = self.run_on(page_text("domain-format-video.txt"))
        self.assertEqual(r["adCount"], "~300")
        self.assertEqual(r["advertisers"], ["Al Futtaim Trading L.L.C", "WPP Media Poland Sp. z o.o.", "Jellyfish U.K. Ltd"])
        self.assertNotIn("Jellyfish U.K. Ltd", r["verified"])
        self.assertEqual(r["warnings"], [])

    def test_failed_data_load_gives_no_result(self):
        base = page_text("domain-multi.txt")
        cards = base[base.index("All formats\n") + len("All formats\n"):base.index("See all ads")]
        r = self.run_on(base.replace(cards, "Trouble loading ads\nTry refreshing the page\n"))
        self.assertTrue(r["loadError"])
        self.assertIsNone(r["adCount"])
        self.assertEqual(r["advertisers"], [])

    def test_unknown_icons_and_stray_counts_are_not_read(self):
        base = page_text("domain-multi.txt")
        r = self.run_on(base.replace("Dentsu Czech Republic s.r.o.\n", "play_arrow\nmore_vert\nDentsu Czech Republic s.r.o.\n", 1)
                        .replace("Ads shown in Europe", "Ads shown in Europe\n0 ads\n3 ads"))
        self.assertEqual(r["adCount"], "~2K")
        self.assertFalse(r["empty"])
        self.assertNotIn("play_arrow", r["advertisers"])
        self.assertIn("Dentsu Czech Republic s.r.o.", r["advertisers"])

    def test_reworded_count_gives_null_and_warning(self):
        r = self.run_on(page_text("domain-multi.txt").replace("~2K ads", "~2K results"))
        self.assertIsNone(r["adCount"])
        self.assertTrue(r["warnings"])

    def test_advertiser_named_like_an_error_is_not_a_rate_limit(self):
        r = self.run_on(page_text("domain-multi.txt").replace("Dentsu Czech Republic s.r.o.", "Unusual Traffic Ltd"))
        self.assertFalse(r["rateLimited"])
        self.assertIn("Unusual Traffic Ltd", r["advertisers"])

    def test_round_two_cases(self):
        base = page_text("domain-multi.txt")
        # a one-word lowercase advertiser is a name, not an icon
        r = self.run_on(base.replace("Dentsu Czech Republic s.r.o.", "notino"))
        self.assertIn("notino", r["advertisers"])
        # status wording inside an advertiser name is not a status
        r = self.run_on(base.replace("Dentsu Czech Republic s.r.o.", "Something Went Wrong Records"))
        self.assertFalse(r["loadError"])
        self.assertEqual(r["adCount"], "~2K")
        r = self.run_on(base.replace("Dentsu Czech Republic s.r.o.", "No Results Media"))
        self.assertIn("No Results Media", r["advertisers"])
        self.assertEqual(r["warnings"], [])
        # "0 ads" above real cards is a contradiction and says so
        r = self.run_on(base.replace("~2K ads", "0 ads"))
        self.assertTrue(any("count is 0" in w for w in r["warnings"]))
        # "No ads to show" next to a real count is flagged
        r = self.run_on(base.replace("See all ads", "No ads to show\nSee all ads"))
        self.assertTrue(any("empty-result" in w for w in r["warnings"]))
        # a stray count line above the real one is never the query
        r = self.run_on(base.replace("~2K ads", "3 ads\n~2K ads"))
        self.assertEqual(r["adCount"], "~2K")
        self.assertNotEqual(r["query"], "3 ads")

    def test_missing_end_marker_warns(self):
        base = page_text("domain-multi.txt")
        r = self.run_on(base.replace("See all ads", "").replace("Discover more on related sites", ""))
        self.assertTrue(any("not found" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
