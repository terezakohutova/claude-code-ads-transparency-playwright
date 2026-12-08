<img src=".github/brand/header.png" alt="Acc. No. 010 · Ads Transparency Lookup: Competitor ad counts and advertisers from Google's Ads Transparency Center, in a clean logged-out browser." width="100%">

# Google Ads Transparency Center from a clean Playwright browser

For a competitor check I want two numbers per competitor: roughly how many ads they run in a country, and which advertiser accounts run them. Google publishes both in the [Ads Transparency Center](https://adstransparency.google.com). Getting them from a Claude Code agent took three wrong turns first:

| Tried | What happened |
|---|---|
| WebFetch | The Center is a JavaScript app. The fetched HTML has no ads and no counts. |
| Claude in Chrome | My Chrome is signed in to my own Google account, and an agent clicking around Google pages while signed in is the last thing I want. |
| The Center's own data endpoint | It refuses GET, and a POST from an agent is something my hooks block, on purpose. |

What works is a separate, logged-out Chromium from Playwright: no cookies, no account, no history. Read the counts and names from the page text, never click an ad, and wait 4 to 10 seconds between queries.

The wait matters more than it looks. Query too fast and the Center answers with HTTP 429 and an empty page, and an empty page reads exactly like "this competitor runs no ads". When a page is rate limited or says "Trouble loading ads", the script reports no result at all (count `null`, a note to retry), never a zero.

## Run it

```
pip install playwright
python -m playwright install chromium
python atc_lookup.py ikea.com lidl.cz --region CZ
python atc_lookup.py ikea.com --region CZ --format TEXT --json out.json
```

Output of a real run on 2026-11-30 ([examples/sample-run.txt](examples/sample-run.txt), JSON in [examples/sample-run.json](examples/sample-run.json)):

```
ikea.com: ~2K ads in CZ; advertisers: Al Futtaim Trading L.L.C (verified), WPP Media Poland Sp. z o.o. (verified), IKEA Bratislava, s.r.o. (verified)
lidl.cz: ~5K ads in CZ; advertisers: Lidl Česká republika s.r.o. (verified)
this-domain-surely-has-no-ads-12345.cz: 0 ads in CZ; advertisers: -
```

Read the advertiser list as "accounts on the ad cards the page shows first", not a complete list: runs a few minutes apart gave different names for the same domain. The ad count is the Center's own rounded number. For the creatives themselves, one screenshot per advertiser is enough; the ads are images.

## In a Claude Code session

With the [Playwright MCP server](https://github.com/microsoft/playwright-mcp), which starts its own browser profile:

1. `browser_navigate` to `https://adstransparency.google.com/?region=CZ&hl=en&domain=<competitor domain>`. On a cookie consent page, choose "Reject all".
2. `browser_evaluate` with the function in [extract.js](extract.js). It returns `{ query, adCount, advertisers, verified, empty, rateLimited, loadError, warnings }`.
3. Wait 4 to 10 seconds before the next domain. A `rateLimited` or `loadError` result is a "try again later", not a zero, and a non-empty `warnings` list means "check this page by hand". The function cannot see HTTP status codes; the script also listens for 429 responses, the MCP flow can check `browser_network_requests`.

`hl=en` matters: the extractor reads the English interface. `atc_lookup.py` runs the same `extract.js`, so the agent and the script can't disagree.

## Tests

```
python -m unittest discover -s tests -v
```

Offline: `extract.js` runs in headless Chromium on the saved text of three real result pages ([tests/fixtures/](tests/fixtures): several advertisers, no ads, a format filter) and on built cases: a count with a no-break space ("1 234 ads"), a single ad, "10 ads" (which an early version read as an empty result), a rate-limit page, a "Trouble loading ads" page, stray "0 ads" and "3 ads" lines elsewhere on the page, unknown icon names among the cards, a reworded count, an advertiser called "Unusual Traffic Ltd" and a page with the end of the cards missing, a one-word lowercase advertiser name, advertiser names that contain status wording ("Something Went Wrong Records", "No Results Media") and a "0 ads" count above real cards. Most of those came from two rounds of blind review. CI runs them on Linux and Windows.

## Limits

- The Center has no public API for this, and its layout can change. The extractor takes only a count that sits directly above the date filter and only names between the filter row and "See all ads"; anything else gives `null` or a warning instead of a guess. A layout change it cannot detect can still give a wrong answer, which is why the fixtures are real saved pages: when Google changes the page, save a new one and see which test breaks.
- It shows ads Google served in the chosen region, not spend.

## License

MIT, see [LICENSE](LICENSE).

---

<sub>Acc. No. 010 in <a href="https://github.com/terezakohutova">Tereza Kohutová's collection</a> of tested tools for marketing work with Claude Code.</sub>
