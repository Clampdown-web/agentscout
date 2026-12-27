#!/usr/bin/env python3
"""Split sitemap.xml into per-section sitemaps plus a sitemap index (list job 3, Dec 10 2026).

    python3 scripts/build_sitemaps.py

Reads the current URL set from sitemap.xml (one <urlset>, or an already-split
index) and writes sitemap-tools.xml, sitemap-best.xml, sitemap-tasks.xml,
sitemap-categories.xml, sitemap-compare.xml, sitemap-for.xml, sitemap-news.xml,
sitemap-launches.xml, sitemap-other.xml, then rewrites
sitemap.xml as a <sitemapindex> over them. The retired overlap files
sitemap-priority.xml and sitemap-core.xml are removed (TASK-78).

lastmod is preserved exactly as it stands: those dates come from the
content-hash manifest in data/lastmod.json (build_lastmod.py), seeded from git
history -- never a batch date. Idempotent: re-running it rewrites the same
files. build_site.py calls the same function (build_extras.split_sitemap_sections)
at the end of the build, after the last tool publish.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import build_extras  # noqa: E402


def run(root="."):
    """Split the sitemap in root. Returns {filename: url count}."""
    return build_extras.split_sitemap_sections(root)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    counts = run(root)
    for name, n in counts.items():
        print(f"  {name}: {n}")
