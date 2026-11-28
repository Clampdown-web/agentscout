#!/usr/bin/env python3
"""Write best/mcp-server-directories.html and its sitemap row.

Lives under scripts/ so the site-wide exit hooks in build_extras do not
rewrite the rest of the catalog when this page is rendered on its own.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import build_mcp_directories

if __name__ == "__main__":
    build_mcp_directories.page()
