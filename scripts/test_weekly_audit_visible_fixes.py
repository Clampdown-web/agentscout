#!/usr/bin/env python3
"""Guard the Dec 30 weekly-audit visible fixes."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CROSS = (
    "For how a site shows up in web search and AI-style search, see the "
    '<a href="ai-visibility-check.html">AI visibility check</a>.'
)


class WeeklyAuditVisibleFixesTest(unittest.TestCase):
    def test_mcp_landing_counts_use_thousands_separators(self):
        best = (ROOT / "s" / "best-mcp-servers.html").read_text(encoding="utf-8")
        free = (ROOT / "s" / "free-mcp-servers.html").read_text(encoding="utf-8")
        landing = (ROOT / "build_landing.py").read_text(encoding="utf-8")
        self.assertIn("Here are the top 25 of 3,322 from the AgentScout directory.", best)
        self.assertNotIn("Here are the top 25 of 3322 from the AgentScout directory.", best)
        self.assertIn("Here are the top 25 of 1,092 from the AgentScout directory.", free)
        self.assertNotIn("Here are the top 25 of 1092 from the AgentScout directory.", free)
        self.assertIn('f"{n:,}"', landing)
        self.assertNotIn('" of "+str(n)', landing)

    def test_mcp_report_keeps_one_visibility_sentence(self):
        page = (ROOT / "mcp-test-report.html").read_text(encoding="utf-8")
        kit = (ROOT / "tools" / "report-kit" / "publish_site.py").read_text(encoding="utf-8")
        vis = (ROOT / "tools" / "report-kit" / "publish_visibility.py").read_text(encoding="utf-8")
        self.assertEqual(page.count(CROSS), 1)
        self.assertEqual(kit.count(CROSS), 1)
        self.assertIn("Keep exactly one copy", vis)

    def test_bot_store_paynote_sits_on_its_own_row(self):
        page = (ROOT / "bot-store" / "index.html").read_text(encoding="utf-8")
        builder = (ROOT / "build_bot_store.py").read_text(encoding="utf-8")
        rule = ".bs-card>.bs-actions{flex-direction:row;flex-wrap:wrap;align-items:stretch;justify-content:center}"
        note = ".bs-card>.bs-actions .paynote{flex:1 1 100%;width:100%;max-width:100%;min-width:0}"
        self.assertIn(rule, page)
        self.assertIn(note, page)
        self.assertIn(rule, builder)
        self.assertIn(note, builder)
        for ref in (
            "client_reference_id=ops-monitor",
            "client_reference_id=seo-aeo",
            "client_reference_id=market-intel",
            "client_reference_id=ceo-coordinator",
        ):
            self.assertIn(ref, page)
        self.assertEqual(
            page.count("EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right."),
            page.count('class="paynote"'),
        )

    def test_maestro_ranked_table_uses_letter_fallback(self):
        page = (ROOT / "best" / "mcp-servers-for-cursor.html").read_text(encoding="utf-8")
        table = page.split("Ranked comparison", 1)[1].split("</table>", 1)[0]
        self.assertIn('data-l="M"', table)
        self.assertNotIn("maestro-b2b-ad-library.webp", table)
        self.assertIn("maestro-b2b-ad-library.webp", page)


if __name__ == "__main__":
    unittest.main()
