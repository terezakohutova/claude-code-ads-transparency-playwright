// Reads one Google Ads Transparency Center results page (English UI, hl=en) from its visible text.
// Paste the whole function into Playwright MCP browser_evaluate, or let atc_lookup.py run it.
// Returns { query, adCount, advertisers, verified, empty, rateLimited, loadError, warnings }.
// Rule: when the page does not look the way this function expects, return null and a warning, never a guess.
() => {
  const text = document.body.innerText.replace(/ /g, ' ');   // counts use a no-break space
  const lines = text.split('\n').map(s => s.trim()).filter(Boolean);
  const warnings = [];
  // Material icon names: a known one-word icon, or any lowercase snake_case name (arrow_drop_down, play_arrow).
  // A single unknown lowercase word stays a name: an advertiser can be called "notino".
  const ICONS = new Set(['videocam', 'image', 'check', 'search', 'close', 'menu', 'help', 'info', 'public', 'language']);
  const isIcon = l => ICONS.has(l) || /^[a-z]+(_[a-z]+)+$/.test(l);
  const COUNT = /^~?\d[\d., ]*\s*[KM]?\s+ads?$/i;
  // Filter row under the count: date, platform and format pickers, each a label plus an icon.
  const FILTER = /^(Any time|Today|Yesterday|Last .+|Custom.*|All platforms|Google .+|YouTube|Maps|Play|Shopping|All formats|Text|Image|Video)$/i;

  // The real count is the line directly followed by the date filter. A stray "3 ads" elsewhere is ignored.
  const ci = lines.findIndex((l, i) => COUNT.test(l) && /^(calendar_today|Any time|Last .+)$/i.test(lines[i + 1] || ''));
  // Status messages are whole lines, so an advertiser called "Something Went Wrong Records" is not one.
  const LOAD_ERR = /^(Trouble loading ads|Try refreshing the page|Something went wrong\.?)$/i;
  const EMPTY_MSG = /^(No ads found|No ads to show|No results)$|^Sorry, we couldn.t find anything/i;
  const loadError = lines.some(l => LOAD_ERR.test(l));
  const rateLimited = ci < 0 && lines.some(l => /^(Too many requests|Error 429)|unusual traffic from your (computer )?network/i.test(l));
  const emptyMsg = lines.some(l => EMPTY_MSG.test(l));
  const zero = ci >= 0 && /^0\s+ads$/i.test(lines[ci]);
  const empty = (ci < 0 || zero) && emptyMsg && !loadError && !rateLimited;
  if (ci >= 0 && !zero && emptyMsg) warnings.push('page shows both a count and an empty-result message');

  let query = null, adCount = null;
  const advertisers = [], verified = [];
  if (ci >= 0) {
    adCount = lines[ci].replace(/\s+ads?$/i, '');
    for (let i = ci - 1; i >= Math.max(0, ci - 3); i--) {
      const l = lines[i];
      if (l.length < 80 && !COUNT.test(l) && !/^This (domain|advertiser)|^We provide|^Ads (shown )?in /i.test(l)) { query = l; break; }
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
        if (LOAD_ERR.test(l) || EMPTY_MSG.test(l)) return;
        if (!advertisers.includes(l)) advertisers.push(l);
        if (block[k + 1] === 'Verified' && !verified.includes(l)) verified.push(l);
      });
      if (!advertisers.length && adCount !== '0') warnings.push('count found but no advertiser names on the first cards');
      if (advertisers.length && adCount === '0') warnings.push('count is 0 but the page shows ad cards');
    }
  } else if (!empty) {
    warnings.push('no ad count found on the page');
  }
  if (loadError) { adCount = null; advertisers.length = 0; verified.length = 0; }
  return { query, adCount: empty ? '0' : adCount, advertisers, verified, empty, rateLimited, loadError, warnings };
}
