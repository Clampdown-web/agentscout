"""Comparison page /best/mcp-server-directories.html.

Rival catalog figures are a snapshot read from each site's public pages on
28 Nov 2026. They are not refreshed by the daily build. AgentScout's own
counts are read from status.json at build time.

Smithery's catalog size was not checked. PulseMCP and the official MCP
Registry did not state a size in the pages this read could open. Glama's
homepage that day said 132,609 servers and 55,634 remote connectors (an
earlier read the same day said 132,603 and 55,632). MCP Market's homepage
said 57,856 servers. Its agent guide did not state a total.
"""
import json
import os
import re

PATH = "best/mcp-server-directories.html"
CANON_PATH = "mcp-server-directories.html"
SNAPSHOT = "28 Nov 2026"
# Held out of the sitemap on 28 Nov 2026. Main had already added two free
# indexable URLs that Pacific day (omnigate, nest-pixel), and the free cap is 2.
# Set this True on a Pacific day that still has room, then render the page again.
PUBLISH = False
# Public homepages only. Read 28 Nov 2026.
HOME = {
    "glama": "https://glama.ai/",
    "pulsemcp": "https://www.pulsemcp.com/",
    "smithery": "https://www.smithery.ai/",
    "mcpso": "https://mcp.so/",
    "market": "https://mcpmarket.com/",
    "mcpservers": "https://mcpservers.org/",
    "registry": "https://registry.modelcontextprotocol.io/",
}


def _mon(iso):
    y, m, d = str(iso)[:10].split("-")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{int(d)} {months[int(m) - 1]} {y}"


def _clock(stamp):
    """'2026-11-28 04:34' -> '4:34 AM PT' when the catalog zone is Pacific."""
    parts = str(stamp).strip().split()
    if len(parts) < 2 or ":" not in parts[1]:
        return str(stamp)
    hour, minute = parts[1].split(":", 1)
    h = int(hour)
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{minute} {suffix} PT"


def _counts():
    catalog = json.load(open("status.json"))["catalog"]
    need = ("mcp_servers", "live", "down", "directory_last_checked", "mcp_last_checked")
    missing = [k for k in need if k not in catalog]
    if missing:
        raise SystemExit("status.json catalog is missing " + ", ".join(missing))
    n, live, down = catalog["mcp_servers"], catalog["live"], catalog["down"]
    if not all(isinstance(x, int) for x in (n, live, down)):
        raise SystemExit("status.json catalog counts are not integers")
    return {
        "n": n,
        "live": live,
        "down": down,
        "day": _mon(catalog["directory_last_checked"]),
        "iso": str(catalog["directory_last_checked"])[:10],
        "clock": _clock(catalog.get("mcp_last_checked") or ""),
    }


def _a(key, label):
    return f'<a href="{HOME[key]}" target="_blank" rel="noopener noreferrer">{label}</a>'


def _row(name, best, size, health):
    return (
        "<tr>"
        f'<th scope="row">{name}</th>'
        f"<td>{best}</td>"
        f"<td>{size}</td>"
        f"<td>{health}</td>"
        "</tr>"
    )


def page():
    """Write the comparison page and its sitemap row. Returns the canonical URL."""
    import build_best as best

    c = _counts()
    title = "Best MCP Server Directories (2026) · AgentScout"
    h1 = "Best MCP Server Directories in 2026: Glama, PulseMCP, Smithery, mcp.so and More"
    desc = (
        "How the main MCP server directories differ: size, how fresh the listings are, "
        "and which ones check that servers are still up. Updated 28 Nov 2026."
    )
    if len(title) > 60 or not (40 <= len(desc) <= 156):
        raise SystemExit(f"seo length title={len(title)} desc={len(desc)}")
    canon = best.B + "best/" + CANON_PATH
    n, live, down, day = f"{c['n']:,}", f"{c['live']:,}", f"{c['down']:,}", c["day"]

    qa = (
        "There is no single best MCP server directory. "
        "Glama is the wide catalog, and it lets you try a server in the browser. "
        "The official MCP Registry is the canonical list for a hosted server. "
        f"AgentScout is much smaller: {n} MCP servers, link-checked once a day, with pricing notes and a status history. "
        f"On {day} that check found {live} up and {down} down."
    )
    rows = "".join([
        _row(_a("glama", "Glama"),
             "Breadth, and trying a server in the browser",
             f"132,609 servers and 55,634 remote connectors, as stated on the site, {SNAPSHOT}",
             "Publishes a scan and a score. Does not state a public up-or-down list, or how often it scans."),
        _row(_a("pulsemcp", "PulseMCP"),
             "Not stated in a page this read could open",
             "Not stated",
             "Not stated"),
        _row(_a("smithery", "Smithery"),
             "Connecting agents to tools, with auth handled",
             "Not checked",
             "Not stated"),
        _row(_a("mcpso", "mcp.so"),
             "A community listing with client setup and a source link",
             f"20,947 listings and 1,644 remote, as stated on the site, {SNAPSHOT}",
             "Not stated"),
        _row(_a("market", "MCP Market"),
             "Servers and agent skills, with install notes and FAQs",
             f"57,856 servers, as stated on the homepage, {SNAPSHOT}. A separate agent guide on the site does not state a total.",
             "Not stated"),
        _row(_a("mcpservers", "mcpservers.org"),
             "A curated browse of servers, remote servers, skills, and clients",
             f"25,067 servers, as stated on the site, {SNAPSHOT}",
             "Not stated"),
        _row(_a("registry", "Official MCP Registry"),
             "The canonical entry for a published server",
             "Not stated",
             "Not stated"),
        _row('<a href="../categories/mcp-servers.html">AgentScout</a>',
             "A short link-checked list with pricing notes and status history",
             f"{n} MCP servers",
             f"Yes. Link-checked daily. On {day}, {live} were up and {down} were down."),
    ])
    faq = [
        ("What is the best MCP server directory or registry?",
         "It depends on the job. Glama is the wide catalog, and it lets you try a server in the browser. "
         "The official MCP Registry is the canonical list for a hosted server. "
         f"AgentScout is a much shorter list of {n} MCP servers, link-checked daily, with pricing as the maker states it and a public status history."),
        ("How do Glama, PulseMCP, and Smithery differ?",
         f"Glama states 132,609 servers and 55,634 remote connectors as of {SNAPSHOT}, and it says each server is scanned and scored, with a way to try one in the browser. "
         "PulseMCP did not state a catalog size or an up-or-down check in the page this read could open that day. "
         "Smithery's homepage does not state a catalog size, so that size was not checked. "
         "The homepage says Smithery is now part of Arcade and that its MCP proxy shut down on 31 Oct 2026. It describes connecting agents to tools with auth handled."),
        ("Where can I find MCP servers?",
         "Pick the directory for the job. Glama for breadth, the official MCP Registry for a canonical hosted entry, "
         "mcp.so or mcpservers.org for a large community list, MCP Market for servers and agent skills, "
         "and AgentScout for a short list that is link-checked daily, with pricing notes and status history."),
        ("Does AgentScout say whether an MCP server is up or down?",
         f"Yes. AgentScout link-checks the MCP servers in its directory once a day and publishes the result, including history. "
         f"On {day}, {live} of {n} were up and {down} were down. "
         f"The check that day finished at {c['clock']}. This is a link check. It does not mean each server's tools were exercised."),
    ]
    banned = ("verified", "tested", "hand-tested", "personally reviewed", "fully automated", "largest")
    blob = " ".join([qa] + [q + " " + a for q, a in faq]).lower()
    hit = [w for w in banned if w in blob]
    if hit:
        raise SystemExit("banned wording in the directories page: " + ", ".join(hit))
    fq = "".join(
        f'<h3 style="font-size:15px;margin:18px 0 4px">{best.e(q)}</h3><p style="margin:0">{best.e(a)}</p>'
        for q, a in faq
    )
    share = (
        '<div class="shareacts"><span class="sharewrap"><button type="button" class="btn sharebtn" data-share aria-label="Share this page">'
        '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M16 6l-4-4-4 4"/><path d="M12 2v13"/></svg>Share</button>'
        '<span class="sharecount" hidden></span></span></div>'
    )
    body = (
        f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Best lists</a> / {best.e(h1)}</div>'
        f'<section style="padding-top:20px;text-align:left"><h1 style="text-align:left" data-pagefind-weight="10">{best.e(h1)}</h1>{share}'
        f'<p class="qa"><b>Quick answer:</b> {qa}</p>'
        f'<p class="lede" style="margin-left:0;text-align:left">These directories do different jobs. '
        f'Size is whatever each site states itself. AgentScout is much smaller than the ones that publish a large count. '
        f'How often the other directories check servers is not stated in the sources read on {SNAPSHOT}.</p>'
        f'<h2 style="font-size:17px;margin:22px 0 8px">How the directories compare</h2>'
        f'<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">'
        f'Rival figures are as stated on each site on {SNAPSHOT}. AgentScout figures are from its link check on {day} ({c["clock"]}). '
        f'Smithery\'s catalog size was not checked. PulseMCP and the official registry did not state a size in the pages this read could open.'
        f'</caption>'
        f'<thead><tr><th scope="col">Directory</th><th scope="col">Best at</th>'
        f'<th scope="col">Catalog size, as the site states it</th><th scope="col">Up or down checks</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div></div>'
        f'<h2 style="font-size:17px;margin:28px 0 8px">Which directory to open</h2>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open {_a("glama", "Glama")} when you want breadth and a way to try a server in the browser. '
        f'Glama says it lists 132,609 servers and 55,634 remote connectors, and that each server is scanned and scored. '
        f'It calls itself a superset of the official MCP Registry. It does not say how often it scans.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">{_a("pulsemcp", "PulseMCP")} is one of the names in this search. '
        f'On {SNAPSHOT} its pages did not return a catalog size or an up-or-down check to this read, so this page does not give it a number or a specialty.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open {_a("smithery", "Smithery")} when you want a service that connects agents to tools and handles auth. '
        f'The homepage says Smithery is now part of Arcade, and that its MCP proxy shut down on 31 Oct 2026. '
        f'The homepage does not state a catalog size. That size was not checked. It does not state an up-or-down check.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open {_a("mcpso", "mcp.so")} when you want a community list that puts client setup and a source link on each listing. '
        f'The site states 20,947 listings and 1,644 remote servers, as of {SNAPSHOT}. It does not state an up-or-down check.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open {_a("market", "MCP Market")} when you want servers and agent skills together, with install notes and FAQs. '
        f'The homepage states 57,856 servers on {SNAPSHOT}. A separate agent guide on the site does not state a total. It does not state an up-or-down check.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open {_a("mcpservers", "mcpservers.org")} when you want a curated browse of servers, remote servers, agent skills, and clients. '
        f'The site states 25,067 servers on {SNAPSHOT}. It does not state an up-or-down check.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open the {_a("registry", "official MCP Registry")} when you want the canonical entry for a published server. '
        f'The public homepage does not state a catalog size. It does not state an up-or-down check of each server.</p>'
        f'<p style="margin:0 0 12px;max-width:68ch">Open <a href="../categories/mcp-servers.html">AgentScout</a> when you want a short list that is link-checked daily, '
        f'with <a href="../mcp/pricing.html">pricing as the maker states it</a> and a <a href="../mcp/status/">public status history</a>. '
        f'It is much smaller than the directories above that publish a count. On {day} it listed {n} MCP servers. '
        f'The link check that day, at {c["clock"]}, found {live} up and {down} down. '
        f'The work is founder-run, mostly automated with AI agents.</p>'
        f'<h2 style="font-size:16px;margin:32px 0 10px">FAQ</h2>{fq}'
        f'<p style="margin-top:24px">More</p><ul class="guide-list">'
        f'<li><a href="./">All best lists</a></li>'
        f'<li><a href="../mcp/status/">MCP server status</a></li>'
        f'<li><a href="../mcp/pricing.html">MCP server pricing</a></li>'
        f'<li><a href="../categories/mcp-servers.html">All MCP servers</a></li>'
        f'</ul>'
        f'<p class="disclose">Rival counts are what those sites stated on {SNAPSHOT}. '
        f'AgentScout counts are from status.json on {day}. Nothing else on this page is estimated. No one paid for a place in this comparison.</p></section>'
        f'<span id="pfm" hidden><span data-pagefind-filter="type:Guides & best-of"></span>'
        f'<span data-pagefind-sort="date:{c["iso"]}"></span>'
        f'<span data-pagefind-meta="type:Guides & best-of"></span></span>'
    )
    # The quick answer names directories. Link the first mention of each, after escaping is not needed:
    # qa is plain text inside the paragraph. Add the three links the answer relies on.
    linked = qa
    linked = linked.replace("Glama", _a("glama", "Glama"), 1)
    linked = linked.replace("official MCP Registry", _a("registry", "official MCP Registry"), 1)
    linked = linked.replace("AgentScout", '<a href="../categories/mcp-servers.html">AgentScout</a>', 1)
    body = body.replace(f'<p class="qa"><b>Quick answer:</b> {qa}</p>', f'<p class="qa"><b>Quick answer:</b> {linked}</p>', 1)
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "name": title, "description": desc, "url": canon,
             "isPartOf": {"@type": "WebSite", "name": "AgentScout", "url": best.B},
             "dateModified": c["iso"]},
            {"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faq
            ]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": best.B},
                {"@type": "ListItem", "position": 2, "name": "Best lists", "item": best.B + "best/"},
                {"@type": "ListItem", "position": 3, "name": h1, "item": canon},
            ]},
        ],
    }
    best._write_best_chrome(PATH, title, desc, canon, body, ld)
    if not PUBLISH:
        import build_extras
        html = open(PATH, encoding="utf-8").read()
        open(PATH, "w", encoding="utf-8").write(build_extras.add_noindex(html))
        print(f"mcp directories: held noindex (daily free cap). title {len(title)} chars, description {len(desc)} chars, AgentScout {n} on {day}")
        return None
    _sitemap(canon, c["iso"])
    print(f"mcp directories: title {len(title)} chars, description {len(desc)} chars, AgentScout {n} on {day}")
    return canon


def _sitemap(loc, day):
    if not os.path.exists("sitemap.xml"):
        return
    sm = open("sitemap.xml", encoding="utf-8").read()
    if loc in sm:
        return
    row = f"  <url><loc>{loc}</loc><lastmod>{day}</lastmod></url>\n"
    sm = sm.replace("</urlset>", row + "</urlset>")
    open("sitemap.xml", "w", encoding="utf-8").write(sm)
