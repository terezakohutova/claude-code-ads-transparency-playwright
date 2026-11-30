# Google Ads Transparency Center from a clean Playwright browser

For a competitor check I want two numbers per competitor: roughly how many ads they run in a country, and which advertiser accounts run them. Google publishes both in the [Ads Transparency Center](https://adstransparency.google.com). Getting them from a Claude Code agent took three wrong turns first:

| Tried | What happened |
|---|---|
| WebFetch | The Center is a JavaScript app. The fetched HTML has no ads and no counts. |
| Claude in Chrome | My Chrome is signed in to my own Google account, and an agent clicking around Google pages while signed in is the last thing I want. |
| The Center's own data endpoint | It refuses GET, and a POST from an agent is something my hooks block, on purpose. |

What works is a separate, logged-out Chromium from Playwright: no cookies, no account, no history. Read the counts and names from the page text, never click an ad, and wait 4 to 10 seconds between queries.

The wait matters more than it looks. Query too fast and the Center answers with HTTP 429 and an empty page, and an empty page reads exactly like "this competitor runs no ads". The script flags a rate-limited result instead of reporting zero.

## Run it

```
pip install playwright
python -m playwright install chromium
python atc_lookup.py ikea.com lidl.cz --region CZ
python atc_lookup.py ikea.com --region CZ --format TEXT --json out.json
```

Output of a real run on 2026-11-30 ([examples/sample-run.txt](examples/sample-run.txt), JSON in [examples/sample-run.json](examples/sample-run.json)):

```
ikea.com: ~2K ads in CZ; advertisers: IKEA Bratislava, s.r.o. (verified), Dentsu Czech Republic s.r.o., WPP Media Poland Sp. z o.o. (verified)
lidl.cz: ~5K ads in CZ; advertisers: Lidl Česká republika s.r.o. (verified)
this-domain-surely-has-no-ads-12345.cz: 0 ads in CZ; advertisers: -
```

Read the advertiser list as "accounts on the ad cards the page shows first", not a complete list: two runs a few minutes apart gave two and three names for the same domain. The ad count is the Center's own rounded number. For the creatives themselves, one screenshot per advertiser is enough; the ads are images.

## In a Claude Code session

With the [Playwright MCP server](https://github.com/microsoft/playwright-mcp), which starts its own browser profile:

1. `browser_navigate` to `https://adstransparency.google.com/?region=CZ&hl=en&domain=<competitor domain>`. On a cookie consent page, choose "Reject all".
2. `browser_evaluate` with the function in [extract.js](extract.js). It returns `{ query, adCount, advertisers, verified, empty, rateLimited }`.
3. Wait 4 to 10 seconds before the next domain. A `rateLimited` result is a "try again later", not a zero.

`hl=en` matters: the extractor reads the English interface. `atc_lookup.py` runs the same `extract.js`, so the agent and the script can't disagree.

## Tests

```
python -m unittest discover -s tests -v
```

Offline: `extract.js` runs in headless Chromium on the saved text of two real result pages ([tests/fixtures/](tests/fixtures)) and on built cases: a count with a no-break space ("1 234 ads"), a single ad, "10 ads" (which an early version read as an empty result), and a rate-limit page. CI runs them on Linux and Windows.

## Limits

- The Center has no public API for this, and its layout can change. When it does, the count comes back as `null` with a note to check by hand, rather than as a wrong number.
- It shows ads Google served in the chosen region, not spend.

## License

MIT, see [LICENSE](LICENSE).
