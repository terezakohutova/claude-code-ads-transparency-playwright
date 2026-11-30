// Reads one Google Ads Transparency Center results page (English UI, hl=en) from its visible text.
// Paste the whole function into Playwright MCP browser_evaluate, or let atc_lookup.py run it.
// Returns { query, adCount, advertisers, verified, empty, rateLimited }.
() => {
  const text = document.body.innerText.replace(/\u00a0/g, ' ');   // counts use a no-break space
  const lines = text.split('\n').map(s => s.trim()).filter(Boolean);
  const countLine = lines.find(l => /^~?\d[\d., ]*\s*[KM]?\s+ads?$/i.test(l)) || null;
  const empty = /no ads (?:found|to show)|didn.t find any ads|(?:^|\n)0 ads(?:\n|$)/i.test(text);
  const rateLimited = /too many requests|unusual traffic|error 429/i.test(text);
  // Advertiser names sit between the filter row ("All formats") and "See all ads".
  const ICONS = new Set(['arrow_drop_down', 'videocam', 'image', 'check', 'search', 'calendar_today', 'Verified']);
  const start = lines.findIndex(l => l === 'All formats');
  const end = lines.findIndex((l, i) => i > start && /^(See all ads|Discover more on related sites)$/i.test(l));
  const names = [], verified = [];
  if (start >= 0 && end > start && !empty) {
    const block = lines.slice(start + 1, end);
    block.forEach((l, i) => {
      if (ICONS.has(l)) return;
      if (!names.includes(l)) names.push(l);
      if (block[i + 1] === 'Verified' && !verified.includes(l)) verified.push(l);
    });
  }
  // The heading above the count is the searched domain or the advertiser's own name.
  const ci = countLine ? lines.indexOf(countLine) : -1;
  return {
    query: ci > 0 ? lines.slice(Math.max(0, ci - 3), ci).reverse().find(l => l.length < 80 && !/^This domain/.test(l)) || null : null,
    adCount: countLine ? countLine.replace(/\s+ads?$/i, '') : (empty ? '0' : null),
    advertisers: names,
    verified,
    empty,
    rateLimited,
  };
}
