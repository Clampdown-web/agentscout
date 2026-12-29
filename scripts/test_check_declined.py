#!/usr/bin/env python3
"""Slug, name, and domain matches against data/declined_tools.json."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import check_declined

ROOT = Path(__file__).resolve().parents[1]

ENTRY = {
    "slug": "affine",
    "name": "AFFiNE",
    "domains": ["affine.pro"],
    "declined_on": "2026-12-03",
    "reason": "AI is a side feature",
}
DOMAIN_ENTRY = {
    "slug": "valuedge",
    "name": "ValuEdge",
    "domains": ["valuedge.app"],
    "declined_on": "2026-12-03",
    "reason": "market data feed out of scope",
}


def _tree(entries, tools, pages):
    tmp = Path(tempfile.mkdtemp(prefix="declined-"))
    (tmp / "data").mkdir()
    (tmp / "data" / "declined_tools.json").write_text(json.dumps(entries), encoding="utf-8")
    (tmp / "tools.json").write_text(json.dumps(tools), encoding="utf-8")
    if pages:
        (tmp / "tools").mkdir()
        for name, body in pages.items():
            (tmp / "tools" / name).write_text(body, encoding="utf-8")
    return tmp


class CheckDeclinedTest(unittest.TestCase):
    def test_slug_match_in_catalog_and_on_a_page(self):
        page = "<h1><span>Other</span></h1><a href=\"https://other.example/\">site</a>"
        root = _tree([ENTRY], [{"slug": "affine", "name": "Other", "website": "https://other.example/"}], {"affine.html": page})
        found = check_declined.problems(root)
        self.assertTrue(any("tools.json" in line and "slug affine" in line for line in found))
        self.assertTrue(any("tools/affine.html" in line and "slug affine" in line for line in found))

    def test_name_match_is_case_insensitive_and_exact(self):
        tools = [
            {"slug": "not-affine", "name": "affine", "website": "https://other.example/"},
            {"slug": "affine-notes", "name": "AFFiNE Notes", "website": "https://notes.example/"},
        ]
        page = "<h1 class=\"icoh\"><span>AFFINE</span></h1>"
        root = _tree([ENTRY], tools, {"notes.html": page})
        found = check_declined.problems(root)
        self.assertTrue(any("tools.json lists affine" in line and "name AFFiNE" in line for line in found))
        self.assertFalse(any("AFFiNE Notes" in line for line in found))
        self.assertTrue(any("tools/notes.html" in line and "name AFFiNE" in line for line in found))

    def test_domain_match_strips_www_and_subpath(self):
        tools = [{
            "slug": "edge",
            "name": "Edge Feed",
            "url": "https://www.valuedge.app/connect",
            "website": "https://www.valuedge.app/connect",
        }]
        page = "<h1><span>Edge Feed</span></h1><a href=\"https://www.valuedge.app/docs/start\">visit</a>"
        root = _tree([DOMAIN_ENTRY], tools, {"edge.html": page})
        found = check_declined.problems(root)
        self.assertTrue(any("tools.json" in line and "domain valuedge.app" in line for line in found))
        self.assertTrue(any("tools/edge.html" in line and "domain valuedge.app" in line for line in found))
        near = _tree(
            [DOMAIN_ENTRY],
            [{"slug": "other", "name": "Other", "website": "https://valuedge.app.evil.com/path"}],
            {},
        )
        self.assertEqual(check_declined.problems(near), [])

    def test_clean_catalog_and_page_pass(self):
        tools = [{"slug": "chippo", "name": "Chippo", "website": "https://chippo.ai/"}]
        page = "<h1><span>Chippo</span></h1><a href=\"https://chippo.ai/\">visit</a>"
        root = _tree([ENTRY, DOMAIN_ENTRY], tools, {"chippo.html": page})
        self.assertEqual(check_declined.problems(root), [])

    def test_redirect_stub_is_not_a_listing(self):
        stub = """<!doctype html><html><head>
<meta http-equiv="refresh" content="0;url=../categories/productivity.html">
<title>Moved · AgentScout</title>
</head><body><p>This page has moved.</p></body></html>
"""
        root = _tree([ENTRY], [{"slug": "chippo", "name": "Chippo", "website": "https://chippo.ai/"}], {"affine.html": stub})
        self.assertEqual(check_declined.problems(root), [])

    def test_seed_lists_the_declines(self):
        rows = json.loads((ROOT / "data" / "declined_tools.json").read_text(encoding="utf-8"))
        slugs = [row["slug"] for row in rows]
        # Existing declines must stay, in order. Future declines can be
        # appended to data/declined_tools.json alone.
        expected = [
                "affine", "scanmysaas", "valuedge", "ai-character-swap", "airapvideomk", "tilla",
                "webdrift-website-assistant", "common-ground", "onehop",
                "sipplay", "autroly", "kling-4-0", "happywanai", "happy-wan-app", "happywanhub",
                "imageupscale-com", "orluna-agentfi", "poly-phone-coding",
                "seedance2ai-io-seedance-3-updates", "surgemodel",
                "modalcube-tools", "scorexml", "ofone-os", "talk-to-gina",
                "pww", "all-ad-specs", "cubes-2048", "apiany",
                "chatgpt-image-2", "chatgpt-image-io", "solarxlist", "budtrader",
                "bidproof", "pvzgame-app", "ecom-outpost", "civrobuild",
                "sameless", "vidrun-ai", "oc-maker",
                "makeimg", "whimclip", "car-check", "perpmeter", "aura-flex-generator",
                "ki-bild-generator", "escortfox-mcp-server-api", "unlimited-svg",
                "zetrivon-reviewer-challenge",
                "zeitgraphs", "routara", "global-vc-connect", "onei-ai",
                "ai-watermark-remover", "dreamto", "knit", "skydive-ai",
                "pslscore-ai", "letsrank", "prostitution-laws", "botavern",
                "nook", "lynk-coach",
                "legislatureiq", "media-coverage-iq",
                "dibbi", "autocat", "runwhere", "ideatoshort",
                "muse-video", "deep-face-cam", "visomaster",
                "creamclip", "seed3d3", "passumi", "geardex", "heyapis", "learn-credit-repair", "yes-ai",
        ]
        self.assertEqual(slugs[:len(expected)], expected)
        self.assertEqual(len(slugs), len(set(slugs)), "duplicate declined tool slugs")
        by_slug = {row["slug"]: row for row in rows}
        self.assertEqual(by_slug["affine"]["domains"], ["affine.pro"])
        self.assertEqual(by_slug["scanmysaas"]["domains"], ["scanmysaas.com"])
        self.assertEqual(by_slug["valuedge"]["domains"], ["valuedge.app"])
        self.assertEqual(by_slug["ai-character-swap"]["domains"], ["aicharacterswap.org"])
        self.assertEqual(by_slug["airapvideomk"]["domains"], ["airapvideomk.com"])
        self.assertEqual(by_slug["tilla"]["domains"], ["tillacrypto.com"])
        self.assertEqual(by_slug["webdrift-website-assistant"]["name"], "WebDrift Website Assistant")
        self.assertEqual(by_slug["webdrift-website-assistant"]["domains"], ["webdrift.io"])
        self.assertEqual(by_slug["webdrift-website-assistant"]["declined_on"], "2026-12-05")
        self.assertEqual(by_slug["webdrift-website-assistant"]["reason"], "agency setup service, not self-serve")
        self.assertEqual(by_slug["common-ground"]["domains"], ["common-ground-agents.minna.chatgpt.site"])
        self.assertEqual(by_slug["common-ground"]["reason"], "ChatGPT-hosted page only, no own site or repo")
        self.assertEqual(by_slug["onehop"]["domains"], ["onehop.ai"])
        self.assertEqual(by_slug["onehop"]["reason"], "model reseller gateway")
        self.assertEqual(by_slug["common-ground"]["declined_on"], "2026-12-05")
        self.assertEqual(by_slug["onehop"]["declined_on"], "2026-12-05")
        self.assertEqual(by_slug["sipplay"]["domains"], ["sipplay.ai"])
        self.assertEqual(by_slug["autroly"]["domains"], ["autroly.com"])
        self.assertEqual(by_slug["kling-4-0"]["domains"], ["kling4.tv"])
        self.assertEqual(by_slug["happywanai"]["domains"], ["happy-wan-ai.com"])
        self.assertEqual(by_slug["happy-wan-app"]["domains"], ["happy-wan.app"])
        self.assertEqual(by_slug["happywanhub"]["domains"], ["happywanhub.com"])
        self.assertEqual(by_slug["imageupscale-com"]["domains"], ["imageupscale.com"])
        self.assertEqual(by_slug["orluna-agentfi"]["domains"], ["orluna.xyz"])
        self.assertEqual(by_slug["poly-phone-coding"]["domains"], ["polyhelper.ai"])
        self.assertEqual(by_slug["sipplay"]["declined_on"], "2026-12-18")
        self.assertNotIn("imageupscale.app", by_slug["imageupscale-com"]["domains"])
        for row in rows:
            self.assertRegex(row["declined_on"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(row["reason"].strip())
            self.assertTrue(row["name"].strip())


if __name__ == "__main__":
    unittest.main()
