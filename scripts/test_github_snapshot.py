#!/usr/bin/env python3
"""GitHub snapshot release picking skips pre-releases and drafts."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import github_snapshot as snap  # noqa: E402


AUTOGPT_RELEASES = [
    {
        "name": "Preview seed fixture (rolling)",
        "tag_name": "preview-seed-fixture",
        "prerelease": True,
        "draft": False,
        "published_at": "2026-08-06T04:50:42Z",
        "html_url": "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/preview-seed-fixture",
    },
    {
        "name": "🚀 AutoGPT Platform v0.12.27",
        "tag_name": "autogpt-platform-beta-v0.12.27",
        "prerelease": False,
        "draft": False,
        "published_at": "2026-12-28T04:12:14Z",
        "html_url": "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.27",
    },
    {
        "name": "🚀 AutoGPT Platform v0.12.26",
        "tag_name": "autogpt-platform-beta-v0.12.26",
        "prerelease": False,
        "draft": False,
        "published_at": "2026-12-27T07:39:09Z",
        "html_url": "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.26",
    },
    {
        "name": "🚀 AutoGPT Platform v0.12.25",
        "tag_name": "autogpt-platform-beta-v0.12.25",
        "prerelease": False,
        "draft": True,
        "published_at": "2026-12-26T17:57:57Z",
        "html_url": "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.25",
    },
    {
        "name": "🚀 AutoGPT Platform v0.12.24",
        "tag_name": "autogpt-platform-beta-v0.12.24",
        "prerelease": False,
        "draft": False,
        "published_at": "2026-12-26T08:07:18Z",
        "html_url": "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.24",
    },
]


HTML = """
<section id="release-preview-seed-fixture">
  <h2 class="sr-only">Preview seed fixture (rolling)</h2>
  <a href="/Significant-Gravitas/AutoGPT/releases/tag/preview-seed-fixture">Preview seed fixture (rolling)</a>
  <span class="Label Label--warning">Pre-release</span>
  <relative-time datetime="2026-08-06T04:50:42Z">Aug 6</relative-time>
</section>
<section id="release-autogpt-platform-beta-v0.12.27">
  <h2 class="sr-only">🚀 AutoGPT Platform v0.12.27</h2>
  <a href="/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.27">🚀 AutoGPT Platform v0.12.27</a>
  <span class="Label Label--success">Latest</span>
  <relative-time datetime="2026-12-28T04:12:14Z">Dec 28</relative-time>
</section>
<section id="release-secret-draft">
  <h2 class="sr-only">Secret draft</h2>
  <a href="/Significant-Gravitas/AutoGPT/releases/tag/secret-draft">Secret draft</a>
  <span class="Label">Draft</span>
  <relative-time datetime="2026-12-28T01:00:00Z">Dec 28</relative-time>
</section>
<section id="release-autogpt-platform-beta-v0.12.26">
  <h2 class="sr-only">🚀 AutoGPT Platform v0.12.26</h2>
  <a href="/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.26">🚀 AutoGPT Platform v0.12.26</a>
  <relative-time datetime="2026-12-27T07:39:09Z">Dec 27</relative-time>
</section>
"""


class ReleaseSkipTest(unittest.TestCase):
    def test_api_list_skips_prerelease_and_draft(self):
        rows = snap.rows_from_api_releases(AUTOGPT_RELEASES, n=3)
        self.assertEqual(
            [row[0] for row in rows],
            [
                "🚀 AutoGPT Platform v0.12.27",
                "🚀 AutoGPT Platform v0.12.26",
                "🚀 AutoGPT Platform v0.12.24",
            ],
        )
        self.assertEqual(rows[0][1], "2026-12-28")
        self.assertTrue(all("preview-seed-fixture" not in row[2] for row in rows))

    def test_api_latest_rejects_prerelease_and_draft(self):
        self.assertIsNone(snap.row_from_api_release(AUTOGPT_RELEASES[0]))
        self.assertIsNone(snap.row_from_api_release(AUTOGPT_RELEASES[3]))
        latest = snap.row_from_api_release(AUTOGPT_RELEASES[1])
        self.assertEqual(latest[0], "🚀 AutoGPT Platform v0.12.27")
        self.assertEqual(latest[2], AUTOGPT_RELEASES[1]["html_url"])

    def test_prefer_latest_puts_releases_latest_first(self):
        rows = snap.rows_from_api_releases(AUTOGPT_RELEASES, n=3)
        older = rows[1]
        picked = snap.prefer_latest(rows, older, n=3)
        self.assertEqual(picked[0], older)

    def test_html_list_skips_prerelease_and_draft(self):
        rows = snap.rows_from_releases_html(HTML, n=3)
        self.assertEqual(
            [row[0] for row in rows],
            ["🚀 AutoGPT Platform v0.12.27", "🚀 AutoGPT Platform v0.12.26"],
        )
        self.assertEqual(rows[0][1], "2026-12-28")
        self.assertEqual(
            rows[0][2],
            "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.27",
        )

    def test_apply_releases_writes_schema_fields(self):
        g = {"repo": "Significant-Gravitas/AutoGPT"}
        rows = snap.rows_from_api_releases(AUTOGPT_RELEASES, n=3)
        snap.apply_releases(g, rows)
        self.assertEqual(g["release_tag"], "🚀 AutoGPT Platform v0.12.27")
        self.assertEqual(g["release_date"], "2026-12-28")
        self.assertEqual(
            g["release_url"],
            "https://github.com/Significant-Gravitas/AutoGPT/releases/tag/autogpt-platform-beta-v0.12.27",
        )
        self.assertEqual(g["releases"], rows)


if __name__ == "__main__":
    unittest.main()
