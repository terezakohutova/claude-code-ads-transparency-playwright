"""Competitor check in Google Ads Transparency Center from a clean, logged-out browser.

    python atc_lookup.py ikea.com lidl.cz --region CZ
    python atc_lookup.py ikea.com --region CZ --json out.json

For each domain: the approximate ad count and the advertiser accounts behind it, read from the page text by
extract.js (the same function you can paste into Playwright MCP browser_evaluate). Nothing is clicked except a
"Reject all" on a cookie consent page; ads are never opened. Queries are spaced 4 to 10 s apart, because the
Center answers fast queries with HTTP 429 and an empty page, which looks exactly like "this advertiser runs no
ads".
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright

EXTRACT = (Path(__file__).with_name("extract.js")).read_text(encoding="utf-8")
EXTRACT = "\n".join(l for l in EXTRACT.splitlines() if not l.lstrip().startswith("//"))


def url_for(domain, region, fmt):
    q = {"region": region, "hl": "en", "domain": domain}
    if fmt:
        q["format"] = fmt
    return "https://adstransparency.google.com/?" + urlencode(q)


def reject_consent(page):
    if "consent." not in page.url:
        return
    for label in ("Reject all", "Odmítnout vše"):
        btn = page.get_by_role("button", name=label)
        if btn.count():
            btn.first.click()
            page.wait_for_load_state("networkidle")
            return


def lookup(page, domain, region, fmt):
    status = {}
    page.on("response", lambda r: status.update(code=r.status) if "adstransparency" in r.url and r.status == 429 else None)
    page.goto(url_for(domain, region, fmt), wait_until="domcontentloaded", timeout=60000)
    reject_consent(page)
    try:
        # the ad count line ("~2K ads") or the empty-result message, whichever renders first
        page.wait_for_function(
            r"/\n~?\d[\d., ]*\s*[KM]?\s+ads?\n/i.test(document.body.innerText.replace(/\u00a0/g, ' '))"
            r" || /no ads found/i.test(document.body.innerText)",
            timeout=20000,
        )
    except Exception:
        pass
    page.wait_for_timeout(1500)
    res = page.evaluate(EXTRACT)
    res["domain"] = domain
    res["rateLimited"] = res["rateLimited"] or status.get("code") == 429
    if res["rateLimited"] or res["loadError"]:
        # never report a zero (or anything) from a page that did not load its data
        res.update(adCount=None, empty=False, advertisers=[], verified=[])
        res["note"] = "rate limited or failed to load: no result, retry later"
    elif res["adCount"] is None:
        res["note"] = "no count found on the page; check it by hand"
    elif res["warnings"]:
        res["note"] = "; ".join(res["warnings"])
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("domains", nargs="+")
    ap.add_argument("--region", default="CZ", help="two-letter region code (default CZ)")
    ap.add_argument("--format", choices=["TEXT", "IMAGE", "VIDEO"], help="only one ad format")
    ap.add_argument("--json", help="also write the results to this file")
    ap.add_argument("--min-pause", type=float, default=4.0)
    ap.add_argument("--max-pause", type=float, default=10.0)
    a = ap.parse_args(argv)

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()          # fresh profile: no login, no cookies, no history
        context = browser.new_context(locale="en-US")
        for i, d in enumerate(a.domains):
            if i:
                time.sleep(random.uniform(a.min_pause, a.max_pause))
            page = context.new_page()
            r = lookup(page, d, a.region, a.format)
            page.close()
            results.append(r)
            adv = ", ".join(n + (" (verified)" if n in r["verified"] else "") for n in r["advertisers"]) or "-"
            print(f"{d}: {r['adCount'] or '?'} ads in {a.region}; advertisers: {adv}" + (f"  [{r['note']}]" if r.get("note") else ""))
        browser.close()
    if a.json:
        Path(a.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
