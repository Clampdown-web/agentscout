"""Keep a tool that is still in tools.json from becoming a redirect stub.

build_redirects.detect compares the live sitemap with the sitemap this build
just wrote. A URL that disappeared, and whose HTML file is not on disk, is
turned into a redirect. That is correct for a page that was removed. It is
wrong for a listing that is still in the catalog: OMNIGATE and Nest & Pixel
were live indexable pages, and a build whose catalog was behind main wrote
leaderboard stubs over those URLs.

install() wraps the redirect builder so a catalog slug is never auto-added
and never overwritten with a stub.
"""

from __future__ import annotations

import json


def catalog_slugs() -> set[str]:
    try:
        with open("tools.json", encoding="utf-8") as fh:
            tools = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(tools, list):
        return set()
    return {x.get("slug") for x in tools if isinstance(x, dict) and x.get("slug")}


def is_catalog_tool_page(src: str, slugs: set[str]) -> bool:
    src = (src or "").lstrip("/")
    if not src.startswith("tools/") or not src.endswith(".html"):
        return False
    return src[len("tools/") : -len(".html")] in slugs


def drop_catalog_redirects(mapped: dict, slugs: set[str]) -> dict:
    """Remove redirect entries whose source is still a catalog listing."""
    if not isinstance(mapped, dict):
        return {}
    dropped = [key for key in list(mapped) if is_catalog_tool_page(key, slugs)]
    for key in dropped:
        print("redirects: catalog listing, removing redirect", key, "->", mapped.pop(key))
    return mapped


def install(module) -> None:
    """Wrap build_redirects.detect and run. Safe to call more than once."""
    if getattr(module, "_catalog_redirect_guard", False):
        return
    original_detect = module.detect

    def detect(mapped):
        slugs = catalog_slugs()
        cleaned = drop_catalog_redirects(mapped if isinstance(mapped, dict) else {}, slugs)
        result = original_detect(cleaned)
        if not isinstance(result, dict):
            return result
        return drop_catalog_redirects(result, slugs)

    module.detect = detect
    module._catalog_redirect_guard = True
