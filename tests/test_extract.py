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


if __name__ == "__main__":
    unittest.main()
