# Directory and research copy sweep, 28 Nov 2026

This sweep compares listing descriptions to tagline text already stored in the repo. It does not fetch maker sites. No listing copy was rewritten.

## Scope

Rows in scope are existing `tools.json` listings whose `copy_source` is `directory` or `research`. Those are the hold values in `docs/LISTING_RULES.md`. Promarkia is excluded: this pass does not change that listing. Kurodyne is a paid Fast-Track listing and was not modified, and its source is a maker submission, so it is outside this sweep.

`copy_source` was set from repo evidence only:

- `maker` when `maker_submitted` is true, or `source` is Submission, Maker submission, or Reviewed submission. Reviewed submission is the maker-listing label in `docs/LISTING_RULES.md` (Verdict Protocol and ClaimGate). It is not a hold.
- `directory` when `source` is exactly `directory`.
- `research` when `source` is Daily research or starts with Research, including the art and film research sweeps.
- `unknown` when the discovery label does not say who wrote the copy. GitHub, MCP registry, awesome lists, Smithery, Product Hunt, Web search, X, news, the original seed set, owner requests, and official-site lookups stay `unknown`.

## How a match was decided

The description was compared with stored prose in `tool_rich.json` (`long`, `features`, `who`, `faq`, `pros`, `cons`, `setup`, `pricing`), `data/quality_tool_extras.json`, and any `tagline` quote in that rich record. A page's lede, `og:description`, or `twitter:description` counted only when it differed from the description. An equal lede or social description is the description rendered again, not a separate maker tagline.

A match is verbatim when the normalized strings are equal. A near-verbatim match uses the gate rule in `data/listing_rules.json`: Jaccard at least 0.82, or the shorter string contained in the longer one at 85 percent of the longer string's length. The same rule is `nearly()` in `scripts/guards/listing_quality_gate.py`.

## Match counts

- Matches: 14
- Indexable: 14
- Noindex: 0
- Stub or no page: 0

## Matches

| Slug | Index state | Source | Why flagged |
| --- | --- | --- | --- |
| `9router` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "Unlimited FREE AI coding. Connect Claude Code, Codex, Cursor, Cline, Copilot, Antigravity to FREE Claude/GPT/Gemini via 40+ providers." |
| `cmux` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "Open source Ghostty-based macOS terminal with vertical tabs and notifications for AI coding agents. Built for multitasking, organization, and programmability" |
| `dataline` | indexable | directory | near-verbatim match against stored tool_rich.long: Jaccard 0.94. Stored text: "Dataline (formerly Tearline) turns natural-language intent into structured, confidence-scored Web3 market data for AI agents." |
| `diagram-design` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "Editorial diagram design for Claude Code, Codex, GitHub Copilot, Cursor, Factory Droid, and Pi. 44 diagram types." |
| `docmost` | indexable | directory | near-verbatim match against stored tool_rich.features: Jaccard 0.93; the shorter string is inside the longer one. Stored text: "Docmost is an open-source collaborative wiki and documentation software. It is an open-source alternative to Confluence" |
| `dsh-our-free-model` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "dsh ， 、 API Key， DeepSeek V4.1 Flash、Kimi K3 —— ， 。 All you do is install this plugin in dsh: no login, no sign-up, no API key — the frontier models are just there, DeepSeek V4...." |
| `ecc` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "The agent harness performance optimization system. Skills, instincts, memory, security, and research-first development for Claude Code, Codex, Opencode, Cursor and beyond" |
| `excelize` | indexable | directory | verbatim match against stored tool_rich.features: the normalized strings are the same. Stored text: "Go language library for reading and writing Microsoft Excel™ (XLAM / XLSM / XLSX / XLTM / XLTX) spreadsheets." |
| `kater` | indexable | directory | near-verbatim match against stored tool_rich.long: the description sits inside the stored sentence, and the shorter string is 85% or more of the longer one. Token Jaccard is 0.77, so the containment rule is what flagged it. Stored text: "Kater is an AI data analyst that answers business questions from your data warehouse." |
| `keploy` | indexable | directory | verbatim match against stored tool_rich.features: the normalized strings are the same. Stored text: "Keploy records API traffic and turns it into isolated integration and end-to-end tests." |
| `qodo` | indexable | directory | near-verbatim match against stored tool_rich.long: Jaccard 0.90; the shorter string is inside the longer one. Stored text: "Qodo makes AI code review and testing agents that work in the IDE, the terminal and pull requests to catch issues before merge." |
| `siyuan` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "An open-source, privacy-first, self-hosted knowledge workspace where humans and AI agents work together 、 、 ，" |
| `viam` | indexable | directory | near-verbatim match against stored tool_rich.long: the description sits inside the stored sentence, and the shorter string is 85% or more of the longer one. Token Jaccard is 0.75, so the containment rule is what flagged it. Stored text: "Viam is a software platform for building and operating robots and smart machines." |
| `worldmonitor` | indexable | directory | verbatim match against stored tool_rich.long: the normalized strings are the same. Stored text: "Real-time global intelligence dashboard — AI-powered news aggregation, geopolitical monitoring, and infrastructure tracking in a unified situational awareness interface." |

## Rows in scope that did not match

696 directory or research listings had no stored tagline field that matched the description. They are not listed above. A short description by itself is not treated as a match when the repo does not also store the maker's tagline.
