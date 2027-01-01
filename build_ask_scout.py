"""Keep the Ask AgentScout box on the homepage through the 4 AM build.

The homepage is patched in place, not rewritten from a template. This script
reinserts the box between the Live Audience card and the search form, and
shares the catalog the homepage already loads so Ask does not fetch a second
copy of tools.json.
"""
from __future__ import annotations

import os
import re

PAGE = "index.html"
START = "<!--ask-scout-->"
END = "<!--/ask-scout-->"
CSS_TAG = '<link rel="stylesheet" href="ask-scout.css?v=202701011412">'
JS_TAG = '<script src="ask-scout.js?v=202701011510" defer></script>'
SHARE = "window.ASTools=tools;window.ASHealth=LH;"
LOAD_OLD = "applyHealth(pair[1]);applyDirectory(pair[0],fromURL);return pair[0]"
LOAD_NEW = "applyHealth(pair[1]);applyDirectory(pair[0],fromURL);" + SHARE + "return pair[0]"
EXPOSE = "window.loadCatalog=loadCatalog;"
EXPOSE_OLD = "function loadCatalog(){"

BOX = """<!--ask-scout-->
<section class="ask-scout" id="ask-scout" aria-labelledby="ask-scout-h" style="scroll-margin-top:123px">
  <div class="ask-scout-head">
    <span class="ask-scout-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 8V5"/><circle cx="12" cy="4" r="1"/><circle cx="9" cy="13" r="1"/><circle cx="15" cy="13" r="1"/><path d="M9 17h6"/></svg></span>
    <div class="ask-scout-copy">
      <h2 id="ask-scout-h"><span class="ask-scout-askword">Ask</span> <span class="ask-scout-agent">Agent</span><span class="ask-scout-scout">Scout</span></h2>
      <p class="ask-scout-sub">Ask what you should use to build, and we'll suggest the 4 best-fit tools.</p>
    </div>
  </div>
  <form class="sprow ask-scout-row" id="ask-scout-form" role="search" aria-label="Ask AgentScout">
    <label class="srl" for="ask-scout-q">Ask what you should use to build, and we'll suggest the 4 best-fit tools.</label>
    <input id="ask-scout-q" name="ask" type="search" maxlength="200" placeholder="e.g. build a voice agent" autocomplete="off" enterkeyhint="search">
    <button type="submit" class="btn primary">Ask</button>
  </form>
  <p class="ask-scout-status" id="ask-scout-status" hidden aria-live="polite"></p>
  <div class="ask-scout-result" id="ask-scout-result" hidden></div>
</section>
<!--/ask-scout-->"""


def _ensure_assets(html):
    if "ask-scout.css" not in html:
        html = html.replace("</head>", CSS_TAG + "</head>", 1)
    else:
        html = re.sub(r'<link rel="stylesheet" href="ask-scout\.css\?v=\d+">', CSS_TAG, html, count=1)
    if "ask-scout.js" not in html:
        html = html.replace("</body>", JS_TAG + "</body>", 1)
    else:
        html = re.sub(r'<script src="ask-scout\.js\?v=\d+" defer></script>', JS_TAG, html, count=1)
    return html


def _share_catalog(html):
    if SHARE not in html and LOAD_OLD in html:
        html = html.replace(LOAD_OLD, LOAD_NEW, 1)
    elif SHARE not in html and LOAD_NEW in html:
        pass
    if EXPOSE not in html and "function loadCatalog(){" in html:
        html = html.replace(
            "return catalogPromise;\n}\nfunction armSearch()",
            "return catalogPromise;\n}\n" + EXPOSE + "\nfunction armSearch()",
            1,
        )
    return html


ASK_WEBAPP_LD = (
    '<script type="application/ld+json">'
    '{"@context": "https://schema.org", "@type": "WebApplication", "name": "Ask AgentScout", '
    '"url": "https://agentscouthq.com/#ask-scout", "applicationCategory": "BusinessApplication", '
    '"operatingSystem": "Any (web browser)", "isAccessibleForFree": true, '
    '"offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, '
    '"description": "Type what you need into Ask AgentScout and it suggests verified AI agent tools and MCP servers from the AgentScout directory.", '
    '"publisher": {"@type": "Organization", "name": "AgentScout", "url": "https://agentscouthq.com/"}}'
    "</script>"
)


def _ensure_webapp(html):
    if '"name": "Ask AgentScout"' in html and '"@type": "WebApplication"' in html:
        return html
    if ASK_WEBAPP_LD in html:
        return html
    return html.replace("</head>", ASK_WEBAPP_LD + "</head>", 1)


def inject(html):
    html = _ensure_assets(html)
    html = _ensure_webapp(html)
    html = _share_catalog(html)
    # The traffic card ends inside .hero-top. The box must sit after that row
    # closes and immediately before the search form, or it becomes a third column.
    if START in html and END in html:
        a, b = html.index(START), html.index(END) + len(END)
        html = html[:a] + html[b:]
        html = re.sub(r"\n{3,}", "\n\n", html)
    match = re.search(r'\s*<form class="spanel"', html)
    if not match:
        return html
    return html[:match.start()] + "\n" + BOX + html[match.start():]


def run(page=PAGE):
    if not os.path.exists(page):
        return False
    with open(page, encoding="utf-8") as fh:
        before = fh.read()
    after = inject(before)
    if after != before:
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(after)
        return True
    return False


if __name__ == "__main__":
    changed = run()
    print("ask scout:", "updated" if changed else "unchanged")
