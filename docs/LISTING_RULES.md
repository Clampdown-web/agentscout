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

This floor blocks a new listing. It also blocks a page that flips from noindex to indexable.

An edit to a listing that is already on main is report-only. The rewrite of kagi-mcp is the example: the description is 86 characters and 15 words after the cleanup (a hyphenated word counts as two), and that edit must not fail the build or the pull request. The gate writes it into the report and continues.

## One sentence repeated

Block a new listing, and block a noindex-to-indexable flip, when the page's own text is one sentence repeated. The description equals or nearly equals the About text, the "What is this tool?" FAQ answer, and the meta description, and there is no other sentence about that tool.

Template lines do not count as another sentence. Those lines are the category boilerplate, "pricing as the maker states it", "we have not verified the price", and "similar tools include".

An edit to an existing listing that is still one sentence is report-only. It is not a block.

## Directory and research copy

The hold key is the explicit field `copy_source`. The only values that start a hold are `directory` and `research`.

The hold does not look at `maker_submitted`. On real maker listings that field is null. Today's Reviewed submission rows, including Verdict Protocol and ClaimGate, have no `maker_submitted` flag. Keying the hold on maker status would stop those rows. The older `source` field is also not the hold key. A row whose `source` is `directory` or `Reviewed submission` is not held unless `copy_source` itself is `directory` or `research`.

A hold applies only to a listing that is not yet published. The build writes `noindex` on that page and leaves it out of the sitemap for that run. The row is excluded from the run. The gate still exits 0. One held row must never fail the whole build or the whole pull request.

A listing that is already indexable is not held. `copy_source` of directory or research, a description under the length floor, and a repeated sentence are report-only on that page. The page stays indexable. The gate writes the line into the report and continues.

`copy_reviewed` clears the hold. It is an object with a `date` (`YYYY-MM-DD`) and a `reviewer`. The reviewer is `CEO Grok` or `SEO bot`. Those two set the field after they check the copy. There is no owner-review step. A reviewer name that is anyone else leaves the hold in place.

```json
"copy_source": "directory",
"copy_reviewed": {"date": "2026-11-28", "reviewer": "CEO Grok"}
```

## Opening a page to search engines

Block a flip from noindex to indexable unless the page has real enriched content, not the template:

- At least 4 tool-specific sentences that are not the description repeated.
- Verified pricing, or an explicit pricing note. A label such as Paid, Free, Freemium, or Open source counts as the maker's stated price. "See site", "unknown", and an empty price do not. A note of at least 40 characters that is not the stock "we have not verified this price" line also counts.
- At least one feature or one audience detail. The stock "builders" or "ready to use" label does not count. A feature line, or a `who` line about the people who use the tool, does.

Compare the page with base main. A page that was already indexable on main is not a flip. It stays up. The report counts how many of those live pages would fail this bar. It does not take them down.

## Paid Fast-Track

A paid Fast-Track listing (`fast_track`, or `listing_tier` of `fast_track`) that is promoted by a flip gets an enrichment step before that flip. The build calls `enrich_fast_track_before_flip` before it decides which pages become indexable. The step reads the enriched record already on the listing (`tool_rich.json` and `data/quality_tool_extras.json`). It does not invent copy.

The gate does not fail the build or the pull request for a Fast-Track listing. Same-day paid delivery is not stopped by this gate. The existing thin-page rule still keeps a one-line page noindex until the enriched fields are on the listing. After that step has real enriched content, the same run can promote the page.

## Search terms in titles and descriptions

Every page `<title>` ends with ` · AgentScout` (owner rule, Dec 1 2026). When a title is over the cap (65 for tool pages and news, 60 for other pages) the description part is shortened and the brand stays. `build_title_brand.py` runs at the end of `build_site.py` and fails the build if any title lacks AgentScout. For a quick fix on committed HTML, run `python3 build_title_brand.py`; `python3 build_title_brand.py --check` only reports.

Owner decision, 28 Nov 2026, 11:01 AM Pacific.

Web addresses (URLs, endpoints, and IP addresses) and version strings are not required search terms. Leave them out of descriptions and meta descriptions. Put them in the technical section of the page only.

Product names, client names, category names, and protocol names stay required. A rewrite of a title or a meta description keeps those names when they were already there.

## Daily free indexable page cap

There is no daily cap on new free indexable pages. The owner removed the 2-a-day cap on 2 Dec 2026 (it was set on 28 Nov 2026). Every listing that passes the quality gate and has a real logo gets a full page. The guards still report how many pages were added on a day, and nothing fails on that count. The paid sub-cap of 2 paid pages a day is unchanged. The gate's other rules, the title brand rule, and the noindex list are unchanged.

## Already on the site

Listings already on main keep their pages. The gate reports them. It blocks a new listing that misses the new-listing minimum, and it blocks a noindex-to-indexable flip that breaks the length rule, the one-sentence rule, or the enrichment bar above. A `copy_source` hold applies only to a listing that is not yet published. An already indexable listing stays indexable, including when `copy_source` is directory or research, the description is short, or the page repeats one sentence. Those are report-only. Star counts, link-check dates, and logo paths are not copy changes.

## Pages kept out of Google on purpose (gentle cut, Dec 2 2026)
`data/noindex_list.json` lists pages that stay live and linked but are built `noindex,follow` and left out of `sitemap.xml` and `sitemap-core.xml` (`build_noindex_list.py`, called at the end of `apply_thin_page_rule` and `_quality_finish` in `build_site.py`; the build fails if a listed page is still indexable or listed). Canonicals and titles are unchanged, and the pages stay in the site search. To change the list, edit the data file; `python3 build_noindex_list.py` applies it to committed pages, `--check` reports, `--revert` undoes it. Owner checkpoints: movement check Jan 2, 2027; go-deeper decision Jan 30, 2027.
