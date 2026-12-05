# AgentScout sponsor page relaunch — draft notes

Prepared: Friday, Dec 4, 2026, about 10:40 PM PT (America/Los_Angeles).
Status: draft only. Nothing was merged, pushed, deployed, unhidden, or changed on Stripe or Cloudflare.

## (a) Current live or hidden state

The live page is **publicly reachable but hidden from search engines**.

- URL: https://agentscouthq.com/sponsor.html
- HTTP status: 200, no redirect (checked Dec 4, 2026, about 10:29 PM PT).
- Last-modified header: Dec 4, 2026, 9:53 PM PT.
- Search: `<meta name="robots" content="noindex,follow">`. robots.txt does not block it.
- Sitemap: not in sitemap.xml (7,015 URLs) or sitemap-core.xml (227 URLs).
- Menu and footer: it is linked. The menu has both “Get Featured” and “Sponsor.” The footer has “Get Featured.”
- Also listed in https://agentscouthq.com/llms.txt.

Anyone who opens the menu or has the link can see it. Google and Bing should not list it in search results.

## (b) Change list (what needs updating on the live page)

1. **Traffic numbers are misleading.** The page shows “753+ 30-day pageviews.” That is far below Cloudflare (about 300 visits a day; the Dec 4, 2026, 9:16 PM PT pull already had 3,948 views over about 7 days). 753 is roughly a month of Google Analytics users (about 24–31 a day). The draft replaces this with sourced Cloudflare, Analytics, and newsletter figures, and states that on Dec 4 almost all visits were direct, with 0 from Google.
2. **“2,153+ X reach” is not reach.** Combined followers were 2,153 as of Dec 4, 2026, 9:16 PM PT: @clampdown19 2,135 and @AgentScoutHQ 18. Calling this “reach” overstates it. Most followers are on the personal account.
3. **The newsletter is oversold.** The $99/week plan is sold with a “#1 newsletter top slot,” but Beehiiv shows **7 active subscribers** (read-only check, Dec 4, 2026). The draft says this plainly.
4. **Sitemap count is stale.** The page says “6,000+ sitemap pages.” The live sitemap has **7,015** URLs. The submit page’s structured data says 6,997+.
5. **Tool and MCP counts are close, with one caveat.** “6,234 tools” matches the About page; the sitemap has 6,233 `/tools/` URLs. “3,246 MCP servers tracked” matches the MCP category page on Dec 4, which also says 3,226 of those were live that day.
6. **“Permanent SEO/AEO” overclaims today’s Google traffic.** The $49 name and copy imply search value. On Dec 4, Google sent 0 visits. The draft keeps the $49 offer but talks about labeled featured placement, not paid ranks or implied Google traffic.
7. **$49 “permanent /best/ and /compare/ inclusion” sits awkwardly next to “rankings are never paid.”** The draft keeps the “rankings are never paid” rule and says featured/sponsored slots are labeled. Any change to that $49 deliverable should be approved first.
8. **Listing offers and sponsorship are mixed in one grid.** The draft splits “List your tool” ($0 / $15 / $49) from “Sponsor AgentScout.”
9. **Branding is off.** Live dark mode uses #0E1015 / #171A22, and the default stylesheet is light. The draft uses the official dark colors #070a14 / #0d1222, the official magnifying-glass logo, and neon cards in #14b8a6, #0ea5e9, #6366f1, and #ec4899.
10. **Storefront card images are stale.** Existing Stripe images still say “2,645+ pages” and point at /bot-store. The draft uses new cards that point at sponsor.html and do not use Bot Store prices or that URL.
11. **The 5-column comparison table needs a sideways swipe on a 390px phone** (`table.cmp` has min-width 520px, inside a scroll wrapper, so the page itself may not overflow, but the table is awkward). The draft uses stacked cards instead. Long “Pay with Stripe” labels were also set to wrap, because the live `.btn` style uses `white-space:nowrap`.
12. **Organization schema includes a dead GitHub link:** https://github.com/clampdown19/agentscout returns 404. https://github.com/Clampdown-web/agentscout returns 200.
13. **$49 Directory Launch Pack is not on the live sponsor or submit page.** The $99/week plan already includes submissions to about 25 other directories. This draft does not bring the pack back as a $49 sponsor tier, because that would collide with the $49 category pin. A later listing add-on could be discussed separately.
14. **Old $29 Stripe links are already gone** from the live sponsor, submit, and home pages, and from llms.txt. They must stay gone: `https://buy.stripe.com/fZufZi7X5cJNbtbdPRe7m02` and `https://buy.stripe.com/aFa28s0uDdNR7cV8vxe7m04`.
15. **Cloudflare email-protection URLs return 404 if opened by themselves.** That is normal for those hidden addresses; the addresses still work on the page. The draft uses a normal support@agentscouthq.com mailto, which the live site should keep protected.

Broken-link check of the live sponsor page (Dec 4, 2026): every ordinary page, image, video, poster, stylesheet, and current Stripe link returned HTTP 200. The only 404s were the Cloudflare email-protection URLs and the email-decode script when fetched directly.

## (c) Draft sponsor tiers (suggestions only)

Live listing offers, kept as-is and not treated as new sponsorships:

- Free listing, $0.
- Fast-Track + 7-day launch boost, $15, current Stripe link.
- 30-day category pin, $49, current Stripe link.

Bot Store prices ($39 / $59 / $59 / $69, $149 bundle, and $35–$349 packs) stay off this page.

Suggested sponsor tiers:

1. **Weekly sitewide sponsor — $99 a week (keep the live price and Stripe link).** Exclusive sponsored banner for 7 days, a mention in the weekly email (7 subscribers today), and posts on both X accounts. The current weekly plan’s ~25 directory submissions stay with this offer. *Reasoning: this is already the live sponsor price. At about 300 visits a day, that is roughly 2,100 visits in a week for an exclusive, labeled banner, and it stays separate from the $49 pin.*
2. **Monthly sitewide sponsor — $349 a month, suggested. No Stripe link yet.** Four weeks of that banner, plus an email mention each week. *Reasoning: a little less than four $99 weeks ($396), so a month is easier to book without undercutting the weekly rate.*
3. **Sponsored guide or task mention — $149 one-time, suggested. No Stripe link yet.** One labeled mention on an agreed guide or task page, with rel="sponsored", and no change to rankings. *Reasoning: an evergreen mention should cost more than the $49 pin and more than one $99 week, so it is not a cheaper substitute.*
4. **Launch month bundle — $499 for the month, suggested. No Stripe link yet.** The monthly banner, plus one guide mention, plus scheduled posts on both X accounts. *Reasoning: a premium launch package, clearly above weekly and monthly, and not a Bot Store item.*

There is no newsletter-only tier, because the list has 7 subscribers. New-tier buttons in the draft only open an email to support@agentscouthq.com.

## (d) “Submit a tool” checks

Live sponsor page (https://agentscouthq.com/sponsor.html):

- “Submit a tool” appears in the menu and the footer, both as `submit.html`. From /sponsor.html that correctly becomes https://agentscouthq.com/submit.html (HTTP 200).
- Other listing buttons use `submit.html#free-form`, which also resolves correctly.
- Legacy GitHub issue links: 0.
- https://agentscouthq.com/submit.html loads with the form `#sf` and the submit button `#sbtn`.

This draft:

- Every “Submit a tool” and free-form link uses the root path `/submit.html` or `/submit.html#free-form`.
- GitHub issue links: 0.
- Old $29 Stripe links: 0.

## (e) Where the draft files are

All under `/workspace/sponsor-relaunch/` (not in the site repo, not live):

- `sponsor.html` — the draft page (still noindex).
- `notes.md` — this file.
- `assets/agentscout-logo.png` — official magnifying-glass logo.
- `assets/card-weekly-sitewide-99.png`
- `assets/card-monthly-sitewide-349.png`
- `assets/card-guide-mention-149.png`
- `assets/card-launch-bundle-499.png`
- `build_cards.py` — script that built the neon cards.

This was not pushed to a branch. Open `sponsor.html` from that folder to review it. Publishing, unhiding, sitemap changes, and new Stripe links still need owner approval later.
