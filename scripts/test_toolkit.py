#!/usr/bin/env python3
"""TASK-71: Creator Toolkit page, menu order, video overlay, Bot Store open default."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    page = (ROOT / "toolkit.html").read_text(encoding="utf-8")
    for needle in (
        "The Free AgentScout",
        "AI Creator Toolkit",
        "data-tk-tools",
        "data-tk-mcp",
        "data-tk-live",
        "data-tk-date",
        "assets/toolkit-explainer.mp4",
        "Expand Full Screen",
        "tk-overlay",
        "100dvh",
        "requestFullscreen",
        "webkitEnterFullscreen",
        "playbackRate",
        "60-Second Starter Stack Builder",
        "Grow on X",
        "Ship Apps Faster",
        "Automate Ops",
        "Connect MCPs",
        "Copy-Ready Prompt Vault",
        "Grok Build",
        "Wire a live MCP server and smoke test",
        "The 5-Step Builder Loop",
        "Live Searchable Tool Showcase",
        "tools/tenured.html",
        "tools/ai-check.html",
        "Explore the Rest of AgentScout",
        'rel="canonical" href="https://agentscouthq.com/toolkit.html"',
        "app.js?v=202612200447",
    ):
        assert needle in page, f"toolkit.html missing {needle}"
    assert page.count("<h1") == 1, "toolkit.html must have one H1"
    assert "Sponsor or Featured Slots" not in page

    tpl = (ROOT / "data" / "detail.tpl").read_text(encoding="utf-8")
    assert tpl.index(">Home</span>") < tpl.index("Creator Toolkit") < tpl.index("saved.html"), \
        "menu order must be Home, Creator Toolkit, Saved"
    assert tpl.count("toolkit.html") >= 2, "template needs menu + footer toolkit links"

    app = (ROOT / "app.js").read_text(encoding="utf-8")
    assert "menuToolkit" in app and "footerToolkit" in app
    assert "menuToolkit(rows[i]).after(a)" in app, "Saved must land after Creator Toolkit"

    store = (ROOT / "bot-store" / "index.html").read_text(encoding="utf-8")
    assert '<details class="bs-all" id="see-all" open>' in store, "Bot Store catalog must open by default"
    builder = (ROOT / "build_bot_store.py").read_text(encoding="utf-8")
    assert '<details class="bs-all" id="see-all" open>' in builder

    build_site = (ROOT / "build_site.py").read_text(encoding="utf-8")
    assert "_sync_toolkit_counts()" in build_site, "daily refresh must sync toolkit counts"

    sitemap = (ROOT / "sitemap-other.xml").read_text(encoding="utf-8")
    assert "https://agentscouthq.com/toolkit.html" in sitemap
    print("test_toolkit ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
