# Listing rules

Every scheduled run, build, enrichment, and ingest job must read this file first.

The numbers live in `data/listing_rules.json`. The script that enforces them is `scripts/guards/listing_quality_gate.py`. It prints one plain-English reason per listing, writes `reports/listing-quality.md`, and exits non-zero only when a listing is blocked. A hold does not fail the run.

## What this file is for

Some listings ship with one sentence copied from the tool's own site. That sentence is the summary, the About text, the FAQ answer, and the meta description. The rest of the page is the directory template, and the price says it is not verified. These rules stop a new page, or a page newly opened to search engines, from publishing in that shape.

## New listings

Owner requirement, 28 Nov 2026, 12:03 PM Pacific.

Every new listing must meet this minimum before it can publish. This covers tools added by add_tools, the morning pipeline and daily discovery, and maker submissions.

- The description is at least 120 characters and at least 20 words.
- The listing has at least 4 product-specific sentences.
- The listing has a feature or an audience detail.
- The main copy is natural writing, with no raw URLs and no tech strings.
- Pricing is verified at the source, and the check date is recorded.
- No invented details.

A new listing that fails this minimum is blocked. It is held out of publishing and flagged for owner review. A listing that is already live stays report-only.

## Description length

A description must be at least 120 characters and at least 20 words.

This floor blocks a new listing. A page that is already on main, including a page that flips from noindex to indexable, is report-only.

An edit to a listing that is already on main is report-only. The rewrite of kagi-mcp is the example: the description is 86 characters and 15 words after the cleanup (a hyphenated word counts as two), and that edit must not fail the build or the pull request. The gate writes it into the report and continues.

## One sentence repeated

Block a new listing when the page's own text is one sentence repeated. A page that is already on main, including a noindex-to-indexable flip, is report-only for that repeated sentence. The description equals or nearly equals the About text, the "What is this tool?" FAQ answer, and the meta description, and there is no other sentence about that tool.

Template lines do not count as another sentence. Those lines are the category boilerplate, "pricing as the maker states it", "we have not verified the price", and "similar tools include".

An edit to an existing listing that is still one sentence is report-only. It is not a block.

## Directory and research copy

The hold key is the explicit field `copy_source`. The only values that start a hold are `directory` and `research`.

The hold does not look at `maker_submitted`. On real maker listings that field is null. Today's Reviewed submission rows, including Verdict Protocol and ClaimGate, have no `maker_submitted` flag. Keying the hold on maker status would stop those rows. The older `source` field is also not the hold key. A row whose `source` is `directory` or `Reviewed submission` is not held unless `copy_source` itself is `directory` or `research`.

A `copy_source` note applies only to a listing that is not yet published. The build does not write `noindex` for that note, and it does not leave the page out of the sitemap. The gate still exits 0. One noted row must never fail the whole build or the whole pull request.

A listing that is already indexable is not held. `copy_source` of directory or research, a description under the length floor, and a repeated sentence are report-only on that page. The page stays indexable. The gate writes the line into the report and continues.

`copy_reviewed` clears the hold. It is an object with a `date` (`YYYY-MM-DD`) and a `reviewer`. The reviewer is `CEO Grok` or `SEO bot`. Those two set the field after they check the copy. There is no owner-review step. A reviewer name that is anyone else leaves the hold in place.

```json
"copy_source": "directory",
"copy_reviewed": {"date": "2026-11-28", "reviewer": "CEO Grok"}
```

## Opening a page to search engines

An existing page that flips from noindex to indexable stays indexable. The gate reports the gaps below and does not block the flip. A new listing is still blocked when it misses the new-listing minimum. The report counts an existing page that lacks:

- At least 4 tool-specific sentences that are not the description repeated.
- Verified pricing, or an explicit pricing note. A label such as Paid, Free, Freemium, or Open source counts as the maker's stated price. "See site", "unknown", and an empty price do not. A note of at least 40 characters that is not the stock "we have not verified this price" line also counts.
- At least one feature or one audience detail. The stock "builders" or "ready to use" label does not count. A feature line, or a `who` line about the people who use the tool, does.

Compare the page with base main. A page that was already indexable on main is not a flip. It stays up. The report counts how many of those live pages would fail this bar. It does not take them down.

## Paid Fast-Track

A paid Fast-Track listing (`fast_track`, or `listing_tier` of `fast_track`) that is promoted by a flip gets an enrichment step before that flip. The gate calls `enrich_fast_track_before_flip` before it reports the flip. The step reads the enriched record already on the listing (`tool_rich.json` and `data/quality_tool_extras.json`). It does not invent copy.

The gate does not fail the build or the pull request for a Fast-Track listing. Same-day paid delivery is not stopped by this gate. The Nov 4 thin-page rule no longer keeps a page noindex.

## Search terms in titles and descriptions

Every page `<title>` ends with ` · AgentScout` (owner rule, Dec 1 2026). When a title is over the cap (65 for tool pages and news, 60 for other pages) the description part is shortened and the brand stays. `build_title_brand.py` runs at the end of `build_site.py` and fails the build if any title lacks AgentScout. For a quick fix on committed HTML, run `python3 build_title_brand.py`; `python3 build_title_brand.py --check` only reports.

Owner decision, 28 Nov 2026, 11:01 AM Pacific.

Web addresses (URLs, endpoints, and IP addresses) and version strings are not required search terms. Leave them out of descriptions and meta descriptions. Put them in the technical section of the page only.

Product names, client names, category names, and protocol names stay required. A rewrite of a title or a meta description keeps those names when they were already there.

## Daily free indexable page cap

The daily free indexable page cap is 2. That is the owner rule as of 28 Nov 2026, 11:01 AM Pacific, and it counts only a newly added HTML file. Paid listings sit outside this free cap. Opening a tool page that already exists does not count. The Nov 4 build cap (`NEW_TOOL_CAP`) is removed and does not noindex a page. Owner decision, 2 Dec 2026, 12:36 PM Pacific.

## Already on the site

Listings already on main keep their pages. The gate reports them. It blocks a new listing that misses the new-listing minimum. It does not block a noindex-to-indexable flip of an existing page. A `copy_source` note does not noindex a page. An already indexable listing stays indexable, including when `copy_source` is directory or research, the description is short, or the page repeats one sentence. Those are report-only. Star counts, link-check dates, and logo paths are not copy changes.

## Tool pages in the index (Dec 2 2026)

Owner decision, 2 Dec 2026, 12:36 PM Pacific. Every tool page is indexable and listed in `sitemap.xml`, including catalog-only rows. Kagi Search (tool id 5699) stays `noindex,follow` and out of the sitemap. `sponsor.html` is not published; `/sponsor.html` redirects to `submit.html` and stays out of the sitemap.

Owner decision, 2 Dec 2026, 1:26 PM Pacific. News story pages and the monthly news hubs are indexable, including `news/2026/12/`. Alternatives pages under `best/` are indexable whether or not they are on `data/index_keep_alternatives.json`. Redirect stubs, outreach drafts, `r/` sample reports, and the utility pages that were already `noindex` stay as they are.

Owner decision, 2 Dec 2026. These real list pages are indexable, each with a canonical link to itself, and they belong in `sitemap.xml`. The launch week archives `launches/2026-w42.html` through `launches/2026-w46.html`, including their extra pages, and `launches/page-2.html`. The category lists `categories/mcp-servers-p19.html`, `categories/mcp-servers-p20.html`, `categories/mcp-servers-p21.html`, `categories/frameworks-p2.html`, `categories/frameworks-p3.html`, and `categories/frameworks-p4.html`. The popular lists `s/open-source-ai-sre-agents.html` and `s/open-source-local-ai-agents.html`. A closed launch week with fewer than 10 tools stays noindex. `categories/models.html`, `categories/mcp-infra.html`, Kagi Search, and the other pages that were already noindex stay noindex.

`data/noindex_list.json` is empty. The build does not apply it. `python3 build_noindex_list.py --revert` undoes a previous cut. `data/index_hold.json` and `data/index_admit.json` are not read by the build and do not noindex or hold a page.
