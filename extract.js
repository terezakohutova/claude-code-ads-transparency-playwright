// Reads one Google Ads Transparency Center results page (English UI, hl=en) from its visible text.
// Paste the whole function into Playwright MCP browser_evaluate, or let atc_lookup.py run it.
// Returns { query, adCount, advertisers, verified, empty, rateLimited, loadError, warnings }.
// Rule: when the page does not look the way this function expects, return null and a warning, never a guess.
() => {
  const text = document.body.innerText.replace(/ /g, ' ');   // counts use a no-break space
  const lines = text.split('\n').map(s => s.trim()).filter(Boolean);
  const warnings = [];
  const isIcon = l => /^[a-z]+(_[a-z]+)*$/.test(l);               // Material icon names: videocam, arrow_drop_down
  const COUNT = /^~?\d[\d., ]*\s*[KM]?\s+ads?$/i;
  // Filter row under the count: date, platform and format pickers, each a label plus an icon.
  const FILTER = /^(Any time|Today|Yesterday|Last .+|Custom.*|All platforms|Google .+|YouTube|Maps|Play|Shopping|All formats|Text|Image|Video)$/i;

  // The real count is the one directly followed by the date filter. A stray "3 ads" elsewhere is ignored.
  const ci = lines.findIndex((l, i) => COUNT.test(l) && lines.slice(i + 1, i + 3).some(n => n === 'calendar_today' || /^Any time$|^Last /i.test(n)));
  const loadError = /trouble loading|try refreshing the page|something went wrong/i.test(text);
  const rateLimited = ci < 0 && /too many requests|unusual traffic|error 429/i.test(text);
  const emptyMsg = /no ads found|no results|couldn.t find anything|didn.t find any ads/i.test(text);
  const zero = ci >= 0 && /^0\s+ads$/i.test(lines[ci]);
  const empty = (ci < 0 || zero) && emptyMsg && !loadError && !rateLimited;
  if (ci >= 0 && !zero && emptyMsg) warnings.push('page shows both a count and an empty-result message');

  let query = null, adCount = null;
  const advertisers = [], verified = [];
  if (ci >= 0) {
    adCount = lines[ci].replace(/\s+ads?$/i, '');
    for (let i = ci - 1; i >= Math.max(0, ci - 3); i--) {
      const l = lines[i];
      if (l.length < 80 && !/^This (domain|advertiser)|^We provide|^Ads (shown )?in /i.test(l)) { query = l; break; }
    }
    let i = ci + 1;
    // A filter label is always followed by its icon (arrow_drop_down, or close when a filter is set), so an
    // advertiser called "Google Ireland" on the first card is not taken for the platform picker.
    const isFilter = j => FILTER.test(lines[j]) && /^(arrow_drop_down|close)$/.test(lines[j + 1] || '');
    while (i < lines.length && (isIcon(lines[i]) || isFilter(i))) i++;
    const end = lines.findIndex((l, j) => j >= i && /^(See all ads|Discover more on related sites)$/i.test(l));
    if (end < 0) warnings.push('end of the ad cards not found; advertisers not read');
    else {
      lines.slice(i, end).forEach((l, k, block) => {
        if (isIcon(l) || l === 'Verified') return;
        if (/trouble loading|try refreshing|no ads|no results|couldn.t find/i.test(l)) return;
        if (!advertisers.includes(l)) advertisers.push(l);
        if (block[k + 1] === 'Verified' && !verified.includes(l)) verified.push(l);
      });
      if (!advertisers.length && adCount !== '0') warnings.push('count found but no advertiser names on the first cards');
    }
  } else if (!empty) {
    warnings.push('no ad count found on the page');
  }
  if (loadError) { adCount = null; advertisers.length = 0; verified.length = 0; }
  return { query, adCount: empty ? '0' : adCount, advertisers, verified, empty, rateLimited, loadError, warnings };
}
