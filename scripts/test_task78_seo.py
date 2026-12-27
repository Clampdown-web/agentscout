#!/usr/bin/env python3
"""TASK-78 Ahrefs Site Audit 10927962 regressions (source-level)."""
import os, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import atexit
import build_extras as X
atexit.unregister(X._apply_featured)
import build_title_brand as tb

class Task78(unittest.TestCase):
    def test_meta_never_overlong_and_keeps_mcp_term(self):
        x = {"name": "Some Very Long Named MCP Server Tool For Everything",
             "description": " ".join(["word"] * 80),
             "category": "MCP servers", "pricing": "Free"}
        m = X.meta(x)
        self.assertLessEqual(len(m), 155, m)
        self.assertIn("MCP servers", m)
        self.assertIn(x["name"], m)
    def test_clip_title_and_desc_caps(self):
        self.assertLessEqual(len(X.clip_title("Word " * 30 + "· AgentScout", 65)), 65)
        self.assertLessEqual(len(X.clip_text("word " * 60, 160)), 160)
    def test_long_product_title_fits_cap(self):
        t = tb.brand_title("Hotel & Vacation Rental MCP - live prices & reviews across Booking, Airbnb, Vrbo: what it does, pricing and alternatives · AgentScout", 65)
        self.assertLessEqual(len(t), 65, t)
        self.assertTrue(t.endswith("· AgentScout"))
    def test_no_code_repository_on_software_application(self):
        self.assertNotIn('"codeRepository"', (ROOT / "build_site.py").read_text())
    def test_sitemap_split_has_no_duplicate_urls(self):
        with tempfile.TemporaryDirectory() as d:
            os.chdir(d)
            Path("sitemap.xml").write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                '  <url><loc>https://agentscouthq.com/</loc><lastmod>2026-12-26</lastmod></url>\n'
                '  <url><loc>https://agentscouthq.com/categories/mcp-servers.html</loc></url>\n'
                '  <url><loc>https://agentscouthq.com/mcp/status/</loc></url>\n</urlset>\n')
            Path("sitemap-priority.xml").write_text("stale")
            Path("sitemap-core.xml").write_text("stale")
            X.split_sitemap_sections(d)
            self.assertFalse(Path("sitemap-priority.xml").exists())
            self.assertFalse(Path("sitemap-core.xml").exists())
            seen = []
            for f in Path(d).glob("sitemap-*.xml"):
                seen += X._read_urlset_entries(f.read_text())
            locs = [u for u, _ in seen]
            self.assertEqual(len(locs), len(set(locs)), locs)
            self.assertEqual(len(locs), 3)
    def test_heavy_pages_ssr_capped(self):
        self.assertIn("len(_ordered)>300", (ROOT / "build_extras.py").read_text())
        self.assertIn("rows[:100]", (ROOT / "build_status.py").read_text())
        self.assertIn('doc["servers"][:100]', (ROOT / "build_status.py").read_text())

    def test_slim_hydration_keeps_disc_and_responds(self):
        src = (ROOT / "build_extras.py").read_text()
        self.assertIn('"meta":meta or {}', src)
        self.assertIn('spec.meta', src)
        self.assertIn('is-disc', src.split("function cardHtml")[1].split("function rowHtml")[0])
        self.assertIn('data-resp', src.split("function cardHtml")[1].split("function rowHtml")[0])
        self.assertIn('x.open_source', src)
        blob = X.slim_payload("cards", "../api/tools.json", "../", [], [], 1, meta={"a": [1, 1, 0.5, 4]})
        self.assertIn('"a":[1,1,0.5,4]', blob)
    def test_no_stale_retired_sitemap_refs(self):
        for f in ("build_aeo.py", "scripts/smoke_production.py", "build_verified_facts.py",
                  "build_lastmod.py", "build_noindex_list.py", "scripts/guardrails/pages.py"):
            txt = (ROOT / f).read_text()
            self.assertNotIn("sitemap-core.xml", txt, f)
            self.assertNotIn("sitemap-priority.xml", txt, f)

if __name__ == "__main__":
    unittest.main()
