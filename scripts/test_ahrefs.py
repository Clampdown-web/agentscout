#!/usr/bin/env python3
"""Ahrefs Web Analytics tag stays once inside <head> on public pages."""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ahrefs  # noqa: E402
import csp  # noqa: E402

TAG = ahrefs.TAG


class AhrefsTagTest(unittest.TestCase):
    def test_tag_is_the_issued_snippet(self):
        self.assertEqual(
            TAG,
            '<script src="https://analytics.ahrefs.com/analytics.js" data-key="2gidVjTCm6uEqYs8/OXvyg" async></script>',
        )

    def test_insert_once_inside_head_and_do_not_duplicate(self):
        page = (
            '<!doctype html><html><head><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="script-src \'self\'">'
            "</head><body></body></html>"
        )
        once = ahrefs.apply(page, "about.html")
        twice = ahrefs.apply(once, "about.html")
        self.assertEqual(once, twice)
        self.assertEqual(once.count(TAG), 1)
        self.assertLess(once.find(TAG), once.find("</head>"))
        self.assertIn("https://analytics.ahrefs.com", csp._CSP.search(once).group(1))
        import ga4
        stamped = ga4.apply(once, "about.html")
        self.assertEqual(stamped.count(TAG), 1)

    def test_extra_copies_in_head_collapse_to_one(self):
        page = (
            "<!doctype html><html><head>"
            + TAG
            + TAG
            + "</head><body></body></html>"
        )
        out = ahrefs.insert(page)
        self.assertEqual(out.count(TAG), 1)
        self.assertLess(out.find(TAG), out.find("</head>"))

    def test_skipped_files_are_not_tagged(self):
        page = "<!doctype html><html><head></head><body></body></html>"
        self.assertEqual(ahrefs.apply(page, "og.html"), page)
        self.assertEqual(ahrefs.apply(page, "preview/draft.html"), page)
        self.assertEqual(ahrefs.apply(page, "data/outreach/mail.html"), page)

    def test_template_and_redirect_source_carry_the_exact_tag(self):
        tpl = (ROOT / "data/detail.tpl").read_text(encoding="utf-8")
        self.assertEqual(tpl.count(TAG), 1)
        self.assertLess(tpl.find(TAG), tpl.lower().find("</head>"))
        redirects = (ROOT / "build_redirects.py").read_text(encoding="utf-8")
        self.assertIn("ahrefs.TAG", redirects)
        for rel in (
            "tools/report-kit/build_report.py",
            "tools/report-kit/ai-visibility/build_report.py",
        ):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(TAG, src, rel)

    def test_every_public_html_file_has_the_tag_once_in_head(self):
        checked, problems = ahrefs.audit(ROOT)
        self.assertGreater(checked, 100)
        self.assertEqual(problems, [], "\n".join(problems[:40]))


if __name__ == "__main__":
    unittest.main()
