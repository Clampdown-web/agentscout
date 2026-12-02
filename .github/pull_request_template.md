## Summary

<!-- What this pull request changes. -->

## Checklist

- [ ] Built HTML is included for every change to a generator or data file
- [ ] Page-update PRs that should stay current with main carry the `auto-rebuild` label (docs/pipeline.md)
- [ ] sitemap.xml is updated when pages were added, removed, or had their indexability change
- [ ] New indexable pages in this PR: 0
- [ ] Directory listing pages use the CorpusIQ look (dark, indigo, shared template), with no neon package cards

New indexable pages are new HTML documents with no `noindex` that are listed in sitemap.xml. There is no daily limit on new pages and no reason line is required. Neon package cards are for store products only (Whop, Gumroad, Stripe). Kagi Search stays catalog-only and noindex.
