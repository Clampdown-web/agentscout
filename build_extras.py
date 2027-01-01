"""Badges section, comparison pages, badges page and sitemap. Called from build_site.py."""
import json,re,datetime,os
import pacific
import atexit as _ax0
def _pf_last():
    import sys as _s
    if _s.argv and 'scripts/' in _s.argv[0]: return  # check/helper scripts: the build itself reindexes at exit
    import build_search; build_search.run()
_ax0.register(_pf_last)  # site search index, runs after every other exit hook (Oct 21 2026)
_cap=lambda s:str(s)[:1].upper()+str(s)[1:]  # keeps acronyms (RAG, MCP, SQL, QA) intact
B="https://agentscouthq.com/"

def _llms_report_lines():
    """Regular report prices and checkout links for llms.txt."""
    mcp = json.load(open("data/mcp_test_report.json", encoding="utf-8"))
    vis = json.load(open("data/ai_visibility_check.json", encoding="utf-8"))
    by_id = {row["id"]: row for row in mcp["products"]}
    vis_row = next(row for row in vis["products"] if row["id"] == "ai-visibility")
    mcp_row = by_id["mcp-server-test"]
    bundle = by_id["bundle"]
    return [
        f"- [MCP server test report]({B}mcp-test-report.html): written test of a public MCP server, with a private page, PDF, and dated badge (${mcp_row['price']}). {mcp.get('delivery_promise') or 'Delivered within 2 business days'}.",
        f"- [AI visibility check]({B}ai-visibility-check.html): how a public site shows up in web search and AI-style search for real buyer questions, with a private page and PDF (${vis_row['price']}). {vis.get('delivery_promise') or 'Delivered within 2 business days'}.",
        f"- [Two-report bundle]({B}mcp-test-report.html): MCP server test and AI visibility check together (${bundle['price']}). {mcp.get('delivery_promise') or 'Delivered within 2 business days'}. Checkout: {bundle['checkout_url']}",
    ]

# Sitewide /videos/ labels. index.html is the source unify_all_nav_and_footer() copies.
NAV_GUIDES = '<a class="navvid" href="videos/">🎬 Guides</a>'
FOOT_GUIDES = '<a href="videos/">Quick-Start Guides (8)</a>'
HERO_GUIDES = '🎬 Quick-Start Guides (8) →'
import csp as _csp
e=_csp.escape  # one escape for maker-supplied text in every generator
def clip_text(s, n):
    """Shorten s to at most n characters, ending on a word boundary (never mid-word)."""
    s=" ".join(str(s or "").split())
    if len(s)<=n: return s
    cut=s[:n]
    if n<len(s) and not s[n].isspace():
        i=cut.rfind(" ")
        if i>0: cut=cut[:i]
    cut=cut.rstrip(" ·-–—,;:(")
    if cut.count("(")>cut.count(")"):
        j=cut.rfind("(")
        if j>0: cut=cut[:j].rstrip(" ·-–—,;:")
    return cut or s[:n]
def clip_title(s, n=65):
    """Title cap (65). Keeps a trailing ' · AgentScout' / ' | AgentScout' and drops whole words so the brand is never cut mid-word."""
    s=" ".join(str(s or "").split())
    if len(s)<=n: return s
    for brand in (" · AgentScout"," | AgentScout"):
        if s.endswith(brand) and len(brand)<n:
            head=clip_text(s[:-len(brand)].rstrip(), n-len(brand))
            if head and len(head)+len(brand)<=n: return head+brand
    return clip_text(s, n)
def su(u):
    u=str(u or "").strip()
    return u if re.match(r"(?i)^https?://",u) else "#"

# Standard outbound tracking on tool-page Visit buttons (owner-approved Oct 20 2026). Official-site links and JSON-LD stay clean.
# Per-tool opt-out: tools.json "no_utm": true (for sites that break on query params).
# Sitemap seed (Nov 18 2026, indexing hygiene): HTML pages and directory URLs only.
# feed.xml, llms.txt and llms-full.txt stay published for readers and AI crawlers
# but are not sitemap URLs, so every <loc> ends in .html or /.
SITEMAP_SEED=["","new.html","quiz.html","generate.html","how-it-started.html","mcp-test-report.html","ai-visibility-check.html","toolkit.html","launches/"]
# Paid placements (Nov 18 2026, indexing hygiene): outbound links to these tools' own
# hosts carry rel="sponsored" (Google paid-link disclosure). The list lives in
# data/sponsored_links.json so later tasks can reuse it.
_SPONSORED=None
def sponsored_slugs():
    global _SPONSORED
    if _SPONSORED is None:
        try: _SPONSORED=set(json.load(open("data/sponsored_links.json")).get("slugs") or [])
        except Exception: _SPONSORED=set()
    return _SPONSORED
_PAID_REL=None
def paid_rel_slugs():
    """Slugs whose outbound links to the tool's own host must carry rel="sponsored nofollow noopener noreferrer".

    Dec 2 2026 (SEO recovery step 1): affiliate slugs (data/sponsored_links.json, which also get the visible
    "Affiliate link" label) plus every paid placement: tools.json fast_track / paid listing_tier entries and
    featured.json entries with paid:true that have not expired. Only the rel attribute is added; no visible
    label changes (sponsored_badge still follows sponsored_slugs only)."""
    global _PAID_REL
    if _PAID_REL is None:
        out=set(sponsored_slugs())
        try:
            for x in json.load(open("tools.json")):
                if isinstance(x,dict) and x.get("slug") and _paid_listing(x): out.add(x["slug"])
        except Exception: pass
        try:
            today=datetime.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().isoformat()
            for f in json.load(open("featured.json")):
                if isinstance(f,dict) and f.get("paid") and f.get("slug") and not (f.get("expires") and f["expires"]<today): out.add(f["slug"])
        except Exception: pass
        _PAID_REL=out
    return _PAID_REL
_PAID_FEATURED=None
def paid_featured_slugs():
    """Slugs with an active paid featured.json placement (a paid Fast-Track or Category Pin).

    Same source the Featured blocks use: featured.json entries with paid:true that have
    not expired. The visible Sponsored badge follows this set only, so the badge and the
    homepage/category card always agree, and the badge drops when the entry expires.
    Affiliate slugs (data/sponsored_links.json) and tools.json-only paid flags keep
    their sponsored rel but get no visible badge here."""
    global _PAID_FEATURED
    if _PAID_FEATURED is None:
        out=set()
        try:
            today=datetime.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().isoformat()
            for f in json.load(open("featured.json")):
                if isinstance(f,dict) and f.get("paid") and f.get("slug") and not (f.get("expires") and f["expires"]<today): out.add(f["slug"])
        except Exception: pass
        _PAID_FEATURED=out
    return _PAID_FEATURED
def _host_of(u):
    h=re.sub(r"^https?://","",str(u or "")).split("/")[0].split("?")[0].lower()
    return h[4:] if h.startswith("www.") else h
def sponsored_rel(html,slug,host):
    """Add rel="sponsored" to outbound links to this tool's own host (listed slugs only).

    Only rewrites rel="noopener noreferrer" anchors whose href host matches the
    tool's host (www-insensitive); other links and unlisted slugs are untouched.
    Later passes must not strip it: they rewrite blocks, nav and scripts, never rel.
    """
    if slug not in paid_rel_slugs() or not host: return html
    want=_host_of(host)
    def _fix(m):
        tag=m.group(0)
        hm=re.search(r'href="([^"]+)"',tag)
        if not hm or _host_of(hm.group(1))!=want: return tag
        if 'rel="sponsored nofollow noopener noreferrer"' in tag: return tag
        if 'rel="sponsored noopener noreferrer"' in tag:
            return tag.replace('rel="sponsored noopener noreferrer"','rel="sponsored nofollow noopener noreferrer"',1)
        if 'rel="noopener noreferrer"' not in tag: return tag
        return tag.replace('rel="noopener noreferrer"','rel="sponsored nofollow noopener noreferrer"',1)
    return re.sub(r'<a\b[^>]*>',_fix,html)
def visit_rel(slug):
    """rel for a tool's outbound Visit link: sponsored for listed slugs, plain otherwise."""
    return "sponsored nofollow noopener noreferrer" if slug in paid_rel_slugs() else "noopener noreferrer"
def sponsored_badge(slug):
    """Visible affiliate label. Same span on best, compare, category, leaderboard, and status rows."""
    return ' <span class="b">Affiliate link</span>' if slug in sponsored_slugs() else ""
def paid_badge(slug):
    """Visible Sponsored badge for a tool with an active paid placement. Same label as the
    homepage/category card; tool-page badge styling (class "b", the existing badge span)."""
    return '<span class="b">Sponsored</span>' if slug in paid_featured_slugs() else ""
def category_pin_slugs():
    """Active $49/$99 placements. These may appear only as a labeled Sponsored slot."""
    out=set()
    try:
        today=datetime.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().isoformat()
        for f in json.load(open("featured.json")):
            if not (isinstance(f,dict) and f.get("paid") and f.get("slug")): continue
            if f.get("expires") and f["expires"]<today: continue
            note=str(f.get("note") or "")
            if "$49" in note or "$99" in note or "Category Pin" in note or "Sitewide Sponsor" in note:
                out.add(f["slug"])
    except Exception:
        pass
    return out
def sponsored_slot_html(tools, depth="../", match=None):
    """Separate Sponsored slot. Never inserted into an editorial ranked list."""
    by={x["slug"]:x for x in tools}
    rows=[]
    for slug in sorted(category_pin_slugs()):
        x=by.get(slug)
        if not x: continue
        if match and not match(x): continue
        rows.append(f'<li><a href="{depth}tools/{e(slug)}.html">{e(x["name"])}</a> <span class="b">Sponsored</span></li>')
    if not rows: return ""
    return ('<aside class="sponsored-slot" aria-label="Sponsored"><p><b>Sponsored</b></p><ul>'
            +"".join(rows)+'</ul><p class="disclose">Our rankings are never paid, and sponsored spots are always labeled.</p></aside>')
# The keep list in data/index_keep_alternatives.json no longer decides indexability.
# Alternatives pages stay in the sitemap (owner, Dec 2 2026, 1:26 PM PT).
_KEPT_ALTS=None
def kept_alternatives():
    global _KEPT_ALTS
    if _KEPT_ALTS is None:
        try: _KEPT_ALTS=set(json.load(open("data/index_keep_alternatives.json")).get("keep") or [])
        except Exception: _KEPT_ALTS=set()
    return _KEPT_ALTS
# Real free-tool pages. They stay indexable, so the sitemap writer has to list
# them. build_growth appends them, then the next full sitemap rewrite dropped them.
FREE_TOOL_SITEMAP=["free-tools/ai-tool-launch-day-checklist.html","free-tools/roast-my-ai-tool-listing.html"]
def indexable_extra_urls():
    """Canonical URLs of indexable pages the main sitemap loop does not build itself."""
    import os
    out=[]
    for rel in FREE_TOOL_SITEMAP:
        if not os.path.exists(rel): continue
        head=open(rel,encoding="utf-8").read(4000)
        if 'name="robots" content="noindex' in head or 'http-equiv="refresh"' in head: continue
        out.append(B+rel)
    # A full sitemap rewrite used to drop the week archives. A closed week with
    # at least 10 tools stays indexable and keeps its own canonical (owner, 2 Dec 2026).
    import build_seo_follow as _seo
    if os.path.isdir("launches"):
        for name in sorted(os.listdir("launches")):
            if not name.endswith(".html") or name == "index.html": continue
            rel = "launches/" + name
            if _seo._launch_indexable(rel):
                out.append(B + rel)
    return out
def sitemap_drop(u):
    """True when a URL must not appear in sitemap.xml: the retired sponsor.html path.
    News stories, monthly hubs, and alternatives pages stay. Redirect stubs are
    left out by the writers that emit them, not by this filter."""
    return u==B+"sponsor.html"
NOINDEX_TAG='<meta name="robots" content="noindex,follow">'
def add_noindex(html):
    """Insert a noindex,follow robots meta after <head>; idempotent (TASK-18)."""
    if 'name="robots" content="noindex' in html[:4000]: return html
    if "<head>" in html: return html.replace("<head>","<head>\n"+NOINDEX_TAG,1)
    return NOINDEX_TAG+"\n"+html
def strip_noindex(html):
    """Remove a noindex robots meta (kept pages must stay indexable); idempotent (TASK-18)."""
    return re.sub(r'\n?<meta name="robots" content="noindex[^"]*">\n?',"",html,count=1)
# Kagi Search (tools.json id 5699) stays noindex. Every other tool page is indexable.
# Owner decision, Dec 2 2026, 12:36 PM Pacific: the Nov 4 thin-page rule, the daily
# new-page cap, and the index hold/admit files no longer keep a tool page out.
KAGI_TOOL_ID=5699
SITEMAP_URL_LIMIT=50000
SITEMAP_BYTE_LIMIT=50*1024*1024
_DATE_MOD=re.compile(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})')
_ISO_DAY=re.compile(r"^\d{4}-\d{2}-\d{2}$")
def kagi_slug(tools):
    """Slug for tool id 5699. Falls back to kagi-search when the row is absent."""
    for x in tools or []:
        if isinstance(x,dict) and x.get("id")==KAGI_TOOL_ID:
            return x.get("slug") or "kagi-search"
    return "kagi-search"
def _read_head(path,n=4000):
    try: return open(path,encoding="utf-8").read(n)
    except OSError: return ""
def _page_has_noindex(path):
    return 'name="robots" content="noindex' in _read_head(path)
def _page_lastmod(path,tool):
    m=_DATE_MOD.search(_read_head(path,12000))
    if m: return m.group(1)
    for key in ("verified","added"):
        val=str((tool or {}).get(key) or "")
        if _ISO_DAY.match(val): return val
    return ""
def _write_if_changed(path,html):
    try: cur=open(path,encoding="utf-8").read()
    except OSError: cur=None
    if cur==html: return False
    open(path,"w",encoding="utf-8").write(html)
    return True
def _drop_sitemap_locs(path,drop):
    """Remove <url> blocks whose <loc> is in drop. Other URLs stay, lastmod included."""
    if not drop or not __import__("os").path.exists(path): return 0
    kept=[]; skip=False; n=0
    for line in open(path,encoding="utf-8").read().splitlines(True):
        if skip:
            if "</url>" in line: skip=False
            continue
        m=re.search(r"<loc>([^<]+)</loc>",line)
        if m and m.group(1) in drop:
            n+=1
            if "</url>" not in line: skip=True
            continue
        kept.append(line)
    if n: open(path,"w",encoding="utf-8").write("".join(kept))
    return n
def split_sitemap_if_needed(path="sitemap.xml"):
    """Leave one sitemap when it is within Google's 50,000 URL and 50MB limits.

    Over either limit, write sitemap-part-N.xml files and replace path with a
    sitemap index. Returns the part count (1 when no split was needed).
    """
    import os
    raw=open(path,"rb").read()
    text=raw.decode("utf-8")
    blocks=re.findall(r"[ \t]*<url>.*?</url>\n?",text,re.S)
    if len(blocks)<=SITEMAP_URL_LIMIT and len(raw)<=SITEMAP_BYTE_LIMIT:
        print(f"sitemap {path}: {len(blocks)} urls, {len(raw)} bytes")
        return 1
    parts=[]; cur=[]; size=200
    for block in blocks:
        b=block.encode("utf-8")
        if cur and (len(cur)>=SITEMAP_URL_LIMIT or size+len(b)>SITEMAP_BYTE_LIMIT):
            parts.append(cur); cur=[]; size=200
        cur.append(block); size+=len(b)
    if cur: parts.append(cur)
    head='<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    tail="</urlset>\n"
    names=[]
    for i,chunk in enumerate(parts,1):
        name=f"sitemap-part-{i}.xml"
        open(name,"w",encoding="utf-8").write(head+"".join(chunk)+tail)
        names.append(name)
    index=['<?xml version="1.0" encoding="UTF-8"?>','<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for name in names:
        index.append(f"  <sitemap><loc>{B}{name}</loc></sitemap>")
    index.append("</sitemapindex>")
    open(path,"w",encoding="utf-8").write("\n".join(index)+"\n")
    print(f"sitemap index {path}: {len(names)} parts, {len(blocks)} urls")
    return len(names)
# ---- Section sitemaps (Dec 10 2026, list job 3: sitemap split) ----
# sitemap.xml is a <sitemapindex> over one file per site section. TASK-78:
# sitemap-priority.xml and sitemap-core.xml are retired -- they duplicated
# section URLs (Ahrefs: 365 duplicate URLs across sitemaps), so every
# canonical URL now appears in exactly one sitemap file. The union of the
# section files is exactly the old sitemap.xml URL set. Every writer and
# reader below goes through these helpers so a split sitemap stays in sync:
# sitemap_read_union() reads the union whether sitemap.xml is still a
# <urlset> or already an index, sitemap_append_url() adds a URL to the file
# that owns it, and sitemap_write_lastmod() rewrites lastmod values in place.
SITEMAP_NS="http://www.sitemaps.org/schemas/sitemap/0.9"
SITEMAP_SECTIONS=(
    ("sitemap-tools.xml","tools"),
    ("sitemap-best.xml","best"),
    ("sitemap-tasks.xml","tasks"),
    ("sitemap-categories.xml","categories"),
    ("sitemap-compare.xml","compare"),
    ("sitemap-for.xml","for"),
    ("sitemap-news.xml","news"),
    ("sitemap-launches.xml","launches"),
    ("sitemap-other.xml",None),  # catch-all: root, guides, prompts, mcp, s, free-tools, ...
)
def sitemap_section_for_url(url):
    """Section file that owns a sitemap URL (first path segment wins)."""
    p=str(url or "")
    if p.startswith(B): p=p[len(B):]
    seg=p.split("/",1)[0] if p else ""
    for name,want in SITEMAP_SECTIONS:
        if want is not None and seg==want: return name
    return "sitemap-other.xml"
def _sitemap_urlset_head():
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="'+SITEMAP_NS+'">\n'
def _sitemap_url_row(loc,lastmod):
    tag=f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
    return f"  <url><loc>{loc}</loc>{tag}</url>\n"
def _read_urlset_entries(text):
    """(loc, lastmod-or-None) pairs in file order from a <urlset> document."""
    return [(m.group(1),m.group(2) or None) for m in re.finditer(r"<url><loc>([^<]+)</loc>(?:<lastmod>([^<]*)</lastmod>)?</url>",text)]
def sitemap_is_index(root="."):
    """True when sitemap.xml is already a <sitemapindex> (split layout)."""
    import os
    try: return "<sitemapindex" in open(os.path.join(root,"sitemap.xml"),encoding="utf-8").read(2000)
    except OSError: return False
def sitemap_section_files(root="."):
    """Section filenames the index points at, in index order (empty pre-split)."""
    import os
    if not sitemap_is_index(root): return []
    text=open(os.path.join(root,"sitemap.xml"),encoding="utf-8").read()
    names=[]
    for m in re.finditer(r"<sitemap><loc>([^<]+)</loc>",text):
        loc=m.group(1)
        if loc.startswith(B): loc=loc[len(B):]
        if loc.endswith(".xml") and "/" not in loc and loc not in names: names.append(loc)
    return names
def sitemap_read_union(root="."):
    """All (loc, lastmod) pairs across the split, in file order.

    Works whether sitemap.xml is still one <urlset> or already an index over
    the section files. Retired overlap files (sitemap-core.xml,
    sitemap-priority.xml) are never included; each URL appears once.
    """
    import os
    path=os.path.join(root,"sitemap.xml")
    if not os.path.exists(path): return []
    text=open(path,encoding="utf-8").read()
    raw=[]
    if "<sitemapindex" in text[:2000]:
        for name in sitemap_section_files(root):
            p=os.path.join(root,name)
            if not os.path.exists(p): raise SystemExit(f"sitemap index lists {name} but the file is missing")
            raw+=_read_urlset_entries(open(p,encoding="utf-8").read())
    else:
        raw=_read_urlset_entries(text)
    out=[]; seen=set()
    for loc,lm in raw:
        if loc in seen: continue
        seen.add(loc); out.append((loc,lm))
    return out
def sitemap_all_text(root="."):
    """sitemap.xml plus every section file, concatenated (for substring checks)."""
    import os
    parts=[]
    for name in ["sitemap.xml"]+sitemap_section_files(root):
        p=os.path.join(root,name)
        if os.path.exists(p): parts.append(open(p,encoding="utf-8").read())
    return "\n".join(parts)
def sitemap_append_url(url,lastmod,root="."):
    """Add one <url> to the sitemap file that owns it. No-op when present.

    Pre-split this is sitemap.xml; post-split it is the section file.
    Returns True when the URL was added.
    """
    import os
    if not os.path.exists(os.path.join(root,"sitemap.xml")): return False
    have={u for u,_ in sitemap_read_union(root)}
    if url in have: return False
    if sitemap_is_index(root):
        name=sitemap_section_for_url(url)
        path=os.path.join(root,name)
        text=open(path,encoding="utf-8").read() if os.path.exists(path) else _sitemap_urlset_head()+"</urlset>\n"
        if "</urlset>" not in text: raise SystemExit(f"{name} has no </urlset>; refusing to append {url}")
        open(path,"w",encoding="utf-8").write(text.replace("</urlset>",_sitemap_url_row(url,lastmod)+"</urlset>",1))
        return True
    path=os.path.join(root,"sitemap.xml")
    text=open(path,encoding="utf-8").read()
    if "</urlset>" not in text: raise SystemExit(f"sitemap.xml has no </urlset>; refusing to append {url}")
    open(path,"w",encoding="utf-8").write(text.replace("</urlset>",_sitemap_url_row(url,lastmod)+"</urlset>",1))
    return True
def sitemap_write_lastmod(mapping,root="."):
    """Rewrite <lastmod> for the URLs in mapping, in whichever file holds them.

    Entries without a lastmod in the file are left alone. When split, the
    index's per-section <lastmod> is refreshed to each section's max date.
    Returns the number of entries changed.
    """
    import os
    files=["sitemap.xml"] if not sitemap_is_index(root) else sitemap_section_files(root)
    changed=0
    pat=re.compile(r"(<loc>([^<]+)</loc>)<lastmod>[^<]*</lastmod>")
    for name in files:
        path=os.path.join(root,name)
        if not os.path.exists(path): continue
        text=open(path,encoding="utf-8").read()
        def rep(m):
            nonlocal changed
            loc=m.group(2)
            if loc not in mapping or mapping[loc] is None: return m.group(0)
            if m.group(0).endswith(f"<lastmod>{mapping[loc]}</lastmod>"): return m.group(0)
            changed+=1
            return f"{m.group(1)}<lastmod>{mapping[loc]}</lastmod>"
        new=pat.sub(rep,text)
        if new!=text: open(path,"w",encoding="utf-8").write(new)
    if sitemap_is_index(root):
        split_sitemap_index(root)
    return changed
def split_sitemap_index(root="."):
    """Rewrite sitemap.xml as an index over the section files.

    Each <sitemap> carries the max lastmod of its section (honest dates, from
    the section files themselves). Only writes when the content changes.
    """
    import os
    names=[n for n in sitemap_section_files(root) if n not in ("sitemap-priority.xml","sitemap-core.xml")]
    if not names: names=[n for n,_ in SITEMAP_SECTIONS]
    lines=['<?xml version="1.0" encoding="UTF-8"?>','<sitemapindex xmlns="'+SITEMAP_NS+'">']
    for name in names:
        p=os.path.join(root,name)
        if not os.path.exists(p): continue
        dates=[lm for _,lm in _read_urlset_entries(open(p,encoding="utf-8").read()) if lm]
        tag=f"<lastmod>{max(dates)}</lastmod>" if dates else ""
        lines.append(f"  <sitemap><loc>{B}{name}</loc>{tag}</sitemap>")
    lines.append("</sitemapindex>")
    text="\n".join(lines)+"\n"
    _write_if_changed(os.path.join(root,"sitemap.xml"),text)
def split_sitemap_sections(root="."):
    """Split sitemap.xml into per-section files plus a sitemap index.

    Reads the current URL set (one <urlset> or an already-split index),
    keeps every entry's lastmod exactly as it is (those dates come from the
    content-hash manifest in data/lastmod.json, seeded from git history --
    build_lastmod.py -- never a batch date), and writes the section files,
    the index (retired overlap files are removed). Idempotent: re-running it on a split
    sitemap rewrites the same files. Returns {filename: url count}.
    """
    import os
    entries=sitemap_read_union(root)
    if not entries: raise SystemExit("split_sitemap_sections: sitemap.xml has no URLs")
    # Duplicates inside one source file are corruption.
    _srcs=sitemap_section_files(root) if sitemap_is_index(root) else ["sitemap.xml"]
    for _name in _srcs:
        _es=_read_urlset_entries(open(os.path.join(root,_name),encoding="utf-8").read())
        if len({_u for _u,_ in _es})!=len(_es): raise SystemExit(f"split_sitemap_sections: duplicate locs in {_name}")
    locs=[u for u,_ in entries]
    if B+"sponsor.html" in locs: raise SystemExit("split_sitemap_sections: sponsor.html must stay out of the sitemap")
    if B+"tools/kagi-search.html" in locs: raise SystemExit("split_sitemap_sections: Kagi Search must stay out of the sitemap")
    by={name:[] for name,_ in SITEMAP_SECTIONS}
    for loc,lm in entries: by[sitemap_section_for_url(loc)].append((loc,lm))
    counts={}
    for name,_ in SITEMAP_SECTIONS:
        rows=[_sitemap_url_row(loc,lm) for loc,lm in by[name]]
        _write_if_changed(os.path.join(root,name),_sitemap_urlset_head()+"".join(rows)+"</urlset>\n")
        counts[name]=len(rows)
    for _retired in ("sitemap-priority.xml","sitemap-core.xml"):
        _p=os.path.join(root,_retired)
        if os.path.exists(_p): os.remove(_p)  # TASK-78: overlap files retired
    split_sitemap_index(root)
    counts["sitemap.xml"]=len(counts)
    total=sum(counts[n] for n,_ in SITEMAP_SECTIONS)
    print(f"split sitemaps: {total} urls in {len(SITEMAP_SECTIONS)} sections (no overlaps); index lists {counts['sitemap.xml']} files")
    return counts
def publish_tool_pages(tools):
    """Make every tool page indexable except Kagi Search (tool id 5699).

    Strips noindex from those pages and adds any missing URLs to sitemap.xml.
    Does not read index_hold.json, index_admit.json, or data/noindex_list.json.
    Does not change any page outside tools/.
    """
    import os
    rows=[x for x in (tools or []) if isinstance(x,dict) and x.get("slug")]
    hide=kagi_slug(rows)
    hidden=_link_health().hidden_slugs()
    opened=0; indexed=[]
    for x in rows:
        slug=x["slug"]; path=f"tools/{slug}.html"
        if not os.path.isfile(path): continue
        if slug==hide or slug in hidden:
            _write_if_changed(path, add_noindex(open(path,encoding="utf-8").read()))
            continue
        html=open(path,encoding="utf-8").read()
        new=strip_noindex(html)
        if new!=html:
            open(path,"w",encoding="utf-8").write(new); opened+=1
        if not _page_has_noindex(path): indexed.append(x)
    sm="sitemap.xml"
    if not os.path.exists(sm):
        open(sm,"w",encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n</urlset>\n')
    have={u for u,_ in sitemap_read_union()}
    drop=set()
    for loc in have:
        if not loc.startswith(B+"tools/") or not loc.endswith(".html"): continue
        rel=loc[len(B):]
        if not os.path.isfile(rel) or _page_has_noindex(rel): drop.add(loc)
    removed=0
    if drop:
        # Drops land in the file that owns the URL (sitemap-tools.xml post-split).
        by_file={}
        for loc in drop: by_file.setdefault(sitemap_section_for_url(loc) if sitemap_is_index() else sm,[]).append(loc)
        for path,locs in by_file.items(): removed+=_drop_sitemap_locs(path,set(locs))
        have={u for u,_ in sitemap_read_union()}
    added=0
    for x in indexed:
        url=f"{B}tools/{x['slug']}.html"
        if url in have: continue
        lm=_page_lastmod(f"tools/{x['slug']}.html", x)
        if sitemap_append_url(url,lm or ""): added+=1
    if added and sitemap_is_index(): split_sitemap_index()
    parts=split_sitemap_if_needed(sm)
    write_core_sitemap(rows)
    import build_counts as _bc
    _bc.refresh_pages()
    nrev=_bc.indexable_tool_pages()
    if os.path.exists("index.html"):
        home=open("index.html",encoding="utf-8").read()
        home2,n=re.subn(r'(data-live-reviewed"?>)[\d,]*', lambda m: m.group(1)+f"{int(nrev):,}", home, count=1)
        if n and home2!=home: open("index.html","w",encoding="utf-8").write(home2)
    urls=len(sitemap_read_union())
    print(f"tool pages: opened {opened}; indexable tools {len(indexed)}; kagi slug {hide} stays noindex; sitemap {urls} urls")
    return {"opened":opened,"indexed_tools":len(indexed),"kagi":hide,"sitemap_urls":urls,"sitemap_removed":removed}
def canonical_hrefs(page):
    """Internal links use the directory URL, never .../index.html (Nov 18 2026, indexing hygiene).

    Strips a trailing index.html from relative hrefs, keeping any query/fragment:
    index.html -> ./, ../index.html -> ../, categories/index.html -> categories/,
    ../index.html?uc=x#directory -> ../?uc=x#directory. Absolute URLs are untouched.
    index.html must be a whole final path segment: tools/pageindex.html is a tool
    page, not an index, and is left alone.
    """
    def _fix(m):
        path,tail=(m.group(2) or ""),m.group(3)
        if not path and not m.group(1): path="./"  # bare index.html -> ./; ../index.html -> ../
        return f'href="{m.group(1)}{path}{tail}"'
    return re.sub(r'href="((?:\.\./)*)((?:[^":]*?/)?)index\.html((?:[?#][^"]*)?)"',_fix,page)
UTM="utm_source=agentscout&utm_medium=referral&utm_campaign=directory"
def utm(u,x=None):
    u=su(u)
    if u=="#" or (x and x.get("no_utm")) or re.search(r"(?i)[?&]utm_[a-z]+=",u): return u
    base,hsh,frag=u.partition("#")
    if re.match(r"(?i)^https?://[^/?]+$",base): base+="/"
    sep="" if base.endswith(("?","&")) else ("&" if "?" in base else "?")
    return base+sep+UTM+hsh+frag
PAIRS=[("claude-code","openai-codex-cli"),("cursor","windsurf"),("cline","roo-code"),("langgraph","crewai"),("crewai","autogen"),
("browser-use","stagehand"),("exa","tavily"),("livekit-agents","pipecat"),("vapi","retell-ai"),("n8n","make"),("dify","flowise"),
("langfuse","langsmith"),("e2b","modal"),("bolt","v0")]
NEW=json.load(open("compare_new.json")); NEW.pop("_note",None)  # Oct 18 batch: recommendation copy, keyed by slug
PAIRS+=[tuple(k.split("-vs-")) for k in NEW]
# Hand-written comparison pages with no generator (Dec 1 2026). The page file lives in compare/ and is not
# rewritten here, but the compare index, its CollectionPage hasPart list and sitemap.xml are rebuilt on every run,
# so each page is listed here to stay linked and in the sitemap. Fields: slug, title, card letters, card blurb.
HAND_COMPARE=[("glama-vs-agentscout","Glama vs AgentScout","G","A",
 "MCP servers: Glama states a much larger directory you can try in the browser. AgentScout is a shorter link-checked list with pricing as makers state it.")]
# Logo <img> error handler (Oct 18 2026 logo fix): retry twice (1.5 s, 3 s) with a cache-busting query before
# falling back to the letter, so a transient GitHub Pages 503/404 (e.g. during a deploy) no longer drops logos for good.
ONERR='onerror="'+"var i=this,n=+(i.dataset.r||0);if(n<2){i.dataset.r=n+1;setTimeout(function(){i.src=i.src.split('?')[0]+'?r='+(n+1)},1500*(n+1))}else i.remove()"+'"'
def wordmark(d=""):
    """AgentScout wordmark inline in a heading or sentence (same logo-wordmark.svg as the site header, so it is already cached
    and follows the theme). alt="AgentScout" keeps the text reading "... built by AgentScout". Sized/aligned in styles.css (.aswm)."""
    return f'<span class="sr-only">AgentScout</span><img class="aswm" src="{d}logo-wordmark.svg" alt="" aria-hidden="true" width="168" height="32">'
BUILT_BY=lambda d="": f'Free AI tools built by {wordmark(d)}'
def logo_src(path):
    """Prefer a right-sized WebP sibling. PNG stays on disk for OG cards."""
    raw = str(path or "")
    if raw.lower().endswith(".png"):
        webp = raw[:-4] + ".webp"
        if os.path.exists(webp):
            return webp
    return raw
def ico(x,d="../",cls=""):
    L=e(x["name"].strip()[:1].upper()); src=logo_src(x.get("logo")); im=f'<img src="{d}{src}" alt="{e(x["name"])} logo" width="40" height="40" loading="lazy" decoding="async" {ONERR}>' if src else ""
    if cls=="lg": im=im.replace('width="40" height="40" loading="lazy"','width="56" height="56" fetchpriority="high"')  # tool-page header logo is above the fold: load it right away
    return f'<span class="ico {cls}"><span aria-hidden="true" data-l="{L}"></span>{im}</span>'  # letter drawn by CSS (::before), so it never joins the name in copied or extracted text
def ico24(x): return ico(x,"","sm").replace('width="40" height="40"','width="24" height="24"')
def cslug(a,b): return f"{a}-vs-{b}"
LAUNCH_RANKS={}  # slug -> (rank, week_id, week_label). Filled by build_growth before tool pages are patched.
def _paid_listing(x):
    tier=str(x.get("listing_tier") or "").lower().replace("-","_")
    return bool(x.get("fast_track") or tier in ("fast_track","category_pin","featured_49","sponsor","weekly_sponsor"))
def _embed(depth, kind, th, url, alt, w=220, h=54, tab=True):
    img=f"{B}badges/{kind}-{th}.svg" if "/" not in kind else f"{B}{kind}"
    local=(f"{depth}badges/{kind}-{th}.svg" if "/" not in kind else f"{depth}{kind}")
    html_snip=f'<a href="{url}" target="_blank" rel="noopener noreferrer"><img src="{img}" alt="{alt}" width="{w}" height="{h}"></a>'
    md=f"[![{alt}]({img})]({url})"
    role=(f' role="tabpanel" id="bd-panel-{e(th)}" aria-labelledby="bd-tab-{e(th)}"' if tab else "")
    local_preview = local if "?" in local else f"{local}?v=20261230"
    return (f'<div class="embed"{role} data-bdpanel="{e(th)}"><img src="{local_preview}" alt="{e(alt)} ({th})" width="{w}" height="{h}">'
            f'<label>HTML ({th})</label><textarea readonly rows="3" aria-label="HTML badge code ({th})" onclick="this.select()">{e(html_snip)}</textarea>'
            f'<button class="btn" type="button" onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent=\'Copied\'">Copy HTML</button>'
            f'<label>Markdown ({th})</label><textarea readonly rows="2" aria-label="Markdown badge code ({th})" onclick="this.select()">{e(md)}</textarea>'
            f'<button class="btn" type="button" onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent=\'Copied\'">Copy Markdown</button></div>')
def badge_html(x,depth="../"):
    url=f"{B}tools/{x['slug']}.html"; kind="featured" if x.get("featured") or _paid_listing(x) else "listed"; lab=("Featured" if kind=="featured" else "Listed")
    panels="".join(_embed(depth, kind, th, url, f"{lab} on AgentScout") for th in ("light","dark")).replace('data-bdpanel="dark"','data-bdpanel="dark" hidden',1)
    rank=LAUNCH_RANKS.get(x["slug"])
    launch=""
    if rank:
        n,wid,wlabel=rank
        path=f"badges/launch/{x['slug']}.svg"
        alt=f"Launched on AgentScout, #{n} this week"
        launch=(f'<h3 style="font-size:15px;margin:18px 0 8px">Launched on AgentScout · #{n} this week</h3>'
                f'<p class="muted" style="margin:0 0 8px">Rank {n} for {e(wlabel)} ({e(wid)}). The number is baked into the image so it stays the rank from that week.</p>'
                +_embed(depth, path, "light", url, alt, 260, 54, tab=False).replace('data-bdpanel="light"','data-bdpanel="launch"',1))
    note=("Thank you for listing with AgentScout. This badge is optional. Showing it does not change your rank or your place in the directory." if kind=="featured"
          else "Optional. Showing this badge does not change your rank or earn a Featured spot.")
    return (f'<h2 style="font-size:16px;margin:36px 0 6px">Get your badge</h2>'
            f'<p class="muted" style="margin:0 0 14px">Built {e(x["name"])}? {note} It links to this page. <a href="{depth}badges.html">About badges</a></p>'
            f'<div class="badgebox" data-badgebox><div class="bdtabs" role="tablist" aria-label="Badge color"><button type="button" role="tab" id="bd-tab-light" class="on" data-bd="light" aria-selected="true" aria-controls="bd-panel-light" tabindex="0">Light</button><button type="button" role="tab" id="bd-tab-dark" data-bd="dark" aria-selected="false" aria-controls="bd-panel-dark" tabindex="-1">Dark</button></div>'
            f'<div class="embeds">{panels}{launch}</div></div>')
# First-party MCP probe data (Nov 18 2026, indexing content): the daily probe writes one row per
# server per run to data/mcp-health/*.jsonl. The latest row per slug is the source for the
# "Our check" block on tool pages and for the responded-counts-as-enriched rule.
_MCP_PROBES = None
def latest_mcp_probes(root="."):
    """Latest probe row per slug, keyed by slug. Rows are read newest-first by ts so the
    first row seen for a slug wins; rows without a ts sort last. Cached per process."""
    global _MCP_PROBES
    if _MCP_PROBES is not None:
        return _MCP_PROBES
    import glob as _glob
    import os as _os
    rows = []
    for path in sorted(_glob.glob(_os.path.join(root, "data", "mcp-health", "*.jsonl"))):
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict) and isinstance(row.get("slug"), str):
                        rows.append(row)
        except OSError:
            continue
    rows.sort(key=lambda r: str(r.get("ts") or ""), reverse=True)
    out = {}
    for row in rows:
        out.setdefault(row["slug"], row)
    _MCP_PROBES = out
    return out
def mcp_probe(slug, root="."):
    """Latest probe row for one slug, or None when the server was never probed."""
    return latest_mcp_probes(root).get(slug)
def mcp_responded(slug, root="."):
    """True when the latest probe row for the slug says the server responded."""
    row = mcp_probe(slug, root)
    return bool(row) and row.get("outcome") == "responded"
_OUTCOME_LABEL = {"responded": "Responded", "needs_auth": "Needs auth", "failed": "Failed"}
def _probe_date(ts):
    try:
        return datetime.date.fromisoformat(str(ts)[:10]).strftime("%b %-d, %Y")
    except (ValueError, TypeError):
        return str(ts or "")[:10]
def mcp_check_html(x, root="."):
    """'Our check' block for a probed MCP server (Nov 18 2026, indexing content).
    Transport, last handshake outcome, tool count + first ~10 tool names, latency,
    protocol version and probe date, all from the latest data/mcp-health row for
    the slug. Empty string when the slug was never probed. Tool names are shown
    only when the row records them (rows written before the probe recorded names
    omit the line rather than claiming none)."""
    row = mcp_probe(x.get("slug") or "", root)
    if not row:
        return ""
    outcome = str(row.get("outcome") or "failed")
    label = _OUTCOME_LABEL.get(outcome, outcome.replace("_", " ").title())
    lines = [("Transport", str(row.get("transport") or "—")),
             ("Last handshake", label)]
    tc = row.get("tool_count")
    if outcome == "responded" and isinstance(tc, int):
        names = [n for n in (row.get("tool_names") or []) if isinstance(n, str) and n][:10]
        tools = f"{tc} tool{'s' if tc != 1 else ''}"
        if names:
            tools += ": " + ", ".join(names)
            if tc > len(names):
                tools += f", and {tc - len(names)} more"
        lines.append(("Tools", tools))
    lat = row.get("latency_ms")
    if isinstance(lat, int):
        lines.append(("Latency", f"{lat:,} ms"))
    pv = row.get("protocol_version")
    if pv:
        lines.append(("Protocol version", str(pv)))
    lines.append(("Checked", _probe_date(row.get("ts"))))
    items = "".join(f"<dt>{e(a)}</dt><dd>{e(b)}</dd>" for a, b in lines)
    return (f'<section class="mcp-check" data-mcp-check="1" aria-label="Our MCP check">'
            f'<h2 style="font-size:16px;margin-bottom:10px">Our check</h2>'
            f'<p class="muted" style="margin:0 0 10px">We probed this MCP server ourselves with an initialize and tools/list handshake. '
            f'The numbers below are from our latest probe, not the maker&rsquo;s claims.</p>'
            f'<dl>{items}</dl></section>')
def featured_generic(x):
    """Example Featured snippet. Same tool page as the Listed example; the SVG paths stay put."""
    url=f"{B}tools/{x['slug']}.html"
    out=""
    for th in ["light","dark"]:
        img=f"{B}badges/featured-{th}.svg"
        h=f'<a href="{url}" target="_blank" rel="noopener noreferrer"><img src="{img}" alt="Featured on AgentScout" width="220" height="54"></a>'
        m=f"[![Featured on AgentScout]({img})]({url})"
        cp=lambda kind:f'<button class="btn" type="button" onclick="navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent=\'Copied\'">Copy {kind}</button>'
        out+=f'<div class="embed"><img src="badges/featured-{th}.svg" alt="Featured on AgentScout ({th})" width="220" height="54"><label>HTML ({th})</label><textarea readonly rows="3" aria-label="HTML ({th}) badge code" onclick="this.select()">{e(h)}</textarea>{cp("HTML")}<label>Markdown ({th})</label><textarea readonly rows="2" aria-label="Markdown ({th}) badge code" onclick="this.select()">{e(m)}</textarea>{cp("Markdown")}</div>'
    return f'<h2 id="featured-badge" style="font-size:18px;margin:32px 0 8px">Featured on AgentScout badge</h2><p style="margin:0 0 14px">Copy a ready-made snippet. It links to the {e(x["name"])} page, the same way the Listed badge does.</p><div class="embeds">{out}</div>'
def cmp_links(x,t):
    ps=[(a,b) for a,b in PAIRS if x["slug"] in (a,b)]
    if not ps: return ""
    bs={y["slug"]:y for y in t}
    li="".join(f'<a class="b uc" href="../compare/{cslug(a,b)}.html">{e(bs[a]["name"])} vs {e(bs[b]["name"])}</a>' for a,b in ps)
    return f'<h2 style="font-size:16px;margin:0 0 10px">Compare</h2><div class="badges" style="margin-bottom:32px">{li}</div>'
def stamp_assets(s):
    """Every generator, including news via shell(), writes styles.css?v= at ASSET_V."""
    import build_tasks
    v=build_tasks.ASSET_V
    return re.sub(r'(app\.js|styles\.css|home-mobile\.css|track\.js|compare-picker\.js|consent\.js|share\.js|reviews\.js|submit-turnstile\.js)\?v=\d+', lambda mm: mm.group(1)+"?v="+v, s)
def shell(depth,title,desc,canon,body,ld):
    title=clip_title(title,65); desc=clip_text(desc,160)  # TASK-78: Ahrefs title/meta length caps, word-boundary
    tpl=open("data/detail.tpl").read()
    head=tpl.split("<title>")[0].replace("../",depth)
    foot="<footer"+tpl.split("<footer",1)[1].replace("../",depth)
    nav=tpl.split("</head>",1)[1].split("<main")[0].replace("../",depth)
    page = f'''{head}<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{canon}"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}">
<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False).replace("</","<\\/")}</script>
</head>{nav}<main class="wrap">{body}</main>
{foot}'''
    # detail.tpl writes home links as ../ ; a root page (depth "") strips that to an
    # empty href, so point it at ./ instead. Subdirectory and / depths are unaffected.
    return canonical_hrefs(stamp_assets(page)).replace('href=""','href="./"')
def facts(x):
    f=[("Description",x["description"]),("Category",x["category"]),("Audience","For builders" if x["audience"]=="builders" else "Ready to use"),
       ("Pricing (as stated)",(x.get("pricing_detail") or x["pricing"])),("Maturity",x["maturity"]),
       ("GitHub stars",f'{x["github_stars"]:,}' if x.get("github_stars") is not None else "Not tracked"),("Use cases",", ".join(x["use_cases"])),("Link checked",x["verified"])]
    return f
def build(t):
    bs={y["slug"]:y for y in t}; today=pacific.today().isoformat(); urls=[]
    for a,b in PAIRS:
        A,Bt=bs[a],bs[b]; s=cslug(a,b); canon=f"{B}compare/{s}.html"
        title=f"{A['name']} vs {Bt['name']}: side-by-side comparison · AgentScout"
        desc=f"{A['name']} vs {Bt['name']} compared: pricing as stated by the makers, audience, maturity and use cases. {A['description']}"[:158]
        h1=f"{A['name']} vs {Bt['name']}"; faq=[]
        if s=="claude-code-vs-openai-codex-cli":
            h1="Codex vs Claude Code (2026)"; title="OpenAI Codex CLI vs Claude Code (2026) · AgentScout"
            desc="Codex vs Claude Code in 2026: OpenAI's open-source Codex CLI vs Anthropic's Claude Code, compared on pricing as stated, audience and maturity."
            faq=[("What is the difference between Codex and Claude Code?",f"Claude Code is {A['description'][0].lower()+A['description'][1:]} OpenAI Codex CLI is {Bt['description'][0].lower()+Bt['description'][1:]}"),
                 ("Is Codex CLI open source?",f"Yes. Our listing for OpenAI Codex CLI states its pricing as: {Bt['pricing_detail']}."),
                 ("How much does Claude Code cost?",f"As Anthropic states it: {A['pricing_detail']}. Check the official site for current plans."),
                 ("Which one should I choose?","We don't benchmark or rank them. Both are mature terminal coding agents aimed at builders; compare pricing and try each on your own repo.")]
        if s=="n8n-vs-make":
            h1="n8n vs Make (2026)"; title="n8n vs Make (2026): pricing, self-hosting and features compared · AgentScout"
            desc="n8n vs Make in 2026: pricing as each maker states it (n8n: self-host free, paid cloud; Make: free tier + paid plans), plus audience and maturity."
            faq=[("How much does n8n cost?",f"As n8n states it: {A['pricing_detail']}. Check n8n's official pricing page for current cloud plans."),
                 ("Does Make have a free plan?",f"As Make states it: {Bt['pricing_detail']}. Check Make's official pricing page for current limits."),
                 ("Can I self-host n8n or Make?","Our n8n listing says it can be self-hosted or used in the cloud. Our Make listing describes it as a visual automation platform and doesn't list a self-host option.")]
        N=NEW.get(s)
        if N:
            import build_rich; RA,RB=build_rich.R.get(a,{}),build_rich.R.get(b,{})
            h1=f"{A['name']} vs {Bt['name']}: Which AI Agent Is Better in 2026?"; title=f"{h1} · AgentScout"
            desc=f"{A['name']} vs {Bt['name']} (2026): pricing, open source, GitHub stars, key features and who each is best for, from AgentScout's verified listings."[:160]
            def osl(x): return "Yes" if "open source" in (x.get("pricing_detail") or x["pricing"]).lower() else ("Public GitHub repo listed" if x.get("github") else "Not listed as open source")
            def kf(x,R): return "; ".join(R["features"][:3]) if R.get("features") else x["description"]
            def pr(x,R):
                P=R.get("pricing") or {}
                return ", ".join(f"{n} {p}" for n,p,_ in P["tiers"])+(f". {P['trial']}" if P.get("trial") else "") if P.get("tiers") else ""
            faq=[(f"What is the difference between {A['name']} and {Bt['name']}?",f"{A['name']}: {A['description']} {Bt['name']}: {Bt['description']}"),
                 (f"Is {A['name']} or {Bt['name']} open source?",f"{A['name']}: {osl(A)}. {Bt['name']}: {osl(Bt)}. Pricing as each maker states it: {A['name']}, {A.get('pricing_detail') or A['pricing']}; {Bt['name']}, {Bt.get('pricing_detail') or Bt['pricing']}."),
                 (f"Should I choose {A['name']} or {Bt['name']}?",f"Choose {A['name']} if {N['choose'][0]} Choose {Bt['name']} if {N['choose'][1]}")]
        faqh="".join(f"<h3 style=\"font-size:15px;margin:18px 0 4px\">{e(q)}</h3><p style=\"margin:0\">{e(a_)}</p>" for q,a_ in faq)
        faqh=f'<h2 style="font-size:18px;margin:32px 0 4px">FAQ</h2>{faqh}' if faq else ""
        rel=f'<p style="margin-top:20px">Related: <a href="../tools/{a}.html">{e(A["name"])}</a> · <a href="../tools/{b}.html">{e(Bt["name"])}</a> · <a href="../categories/{catslug(A["category"])}.html">More {e(A["category"])} tools</a> · <a href="../categories/mcp-servers.html">MCP servers</a></p>'

        fa,fb=facts(A),facts(Bt)
        if N:
            fa=[(k,(v or A["pricing"]) if k.startswith("Pricing") else v) for k,v in fa]; fb=[(k,(v or Bt["pricing"]) if k.startswith("Pricing") else v) for k,v in fb]
            def pm(x,R): return "Paid plans with a free trial" if (R.get("pricing") or {}).get("free") is False and R["pricing"].get("trial") else x["pricing"]
            fa=[(k,pm(A,RA) if k.startswith("Pricing") and v==A["pricing"] else v) for k,v in fa]; fb=[(k,pm(Bt,RB) if k.startswith("Pricing") and v==Bt["pricing"] else v) for k,v in fb]
            ex=[("Pricing model",pm(A,RA),pm(Bt,RB)),("Open source",osl(A),osl(Bt))]
            if pr(A,RA) or pr(Bt,RB): ex.append(("Plans (official pricing page)",pr(A,RA) or "Not listed",pr(Bt,RB) or "Not listed"))
            ex+=[("Key features",kf(A,RA),kf(Bt,RB)),("Best for",N["best"][0],N["best"][1])]
            fa=fa[:1]+[(k,va) for k,va,_ in ex]+fa[1:]; fb=fb[:1]+[(k,vb) for k,_,vb in ex]+fb[1:]
            rel=f'<p style="margin-top:20px">Related: <a href="../tools/{a}.html">{e(A["name"])}</a> · <a href="../tools/{b}.html">{e(Bt["name"])}</a> · '+" · ".join(f'<a href="../categories/{catslug(c)}.html">More {e(c)} tools</a>' for c in dict.fromkeys([A["category"],Bt["category"]]))+' · <a href="../categories/mcp-servers.html">MCP servers</a></p>'
            faqh=f'<h2 style="font-size:18px;margin:32px 0 8px">Our recommendation</h2><p style="margin:0 0 8px"><b>Choose <a href="../tools/{a}.html">{e(A["name"])}</a> if</b> {e(N["choose"][0])}</p><p style="margin:0"><b>Choose <a href="../tools/{b}.html">{e(Bt["name"])}</a> if</b> {e(N["choose"][1])}</p>'+faqh
        guide=""
        if s in ("n8n-vs-make","n8n-vs-zapier-agents"):
            guide=('<p>Approval gates and long waits are where these two split from the rest of the field. '
                   '<a href="../guides/how-to-automate-workflows-with-ai-agents.html">How to automate workflows with AI agents</a> '
                   'maps that against Zapier, Make, code frameworks, and durable engines.</p>')
        rows="".join(f"<tr><th>{e(k)}</th><td>{e(va)}</td><td>{e(vb)}</td></tr>" for (k,va),(_,vb) in zip(fa,fb))
        shared=sorted(set(A["use_cases"])&set(Bt["use_cases"]))
        sh=f"Both are listed for: {', '.join(shared)}." if shared else "They're listed under different use cases, so check which fits your job."
        body=f'''<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Compare</a> / {e(A["name"])} vs {e(Bt["name"])}</div>
<section class="calm"><h1 style="text-align:left">{e(h1)}</h1>
<p class="lede" style="margin-left:0;text-align:left">{f"Two closely related {e(A['category'])} tools" if A["category"]==Bt["category"] else f"A {e(A['category'])} tool and a {e(Bt['category'])} tool that overlap"}, side by side. Everything here comes from our directory listing; pricing is as each maker states it. {e(sh)}</p>
<div class="tablewrap"><table class="cmp"><thead><tr><th><span class="sr">Feature</span></th><th><a class="icol" href="../tools/{a}.html">{ico(A,"../","sm")}{e(A["name"])}</a>{sponsored_badge(a)}</th><th><a class="icol" href="../tools/{b}.html">{ico(Bt,"../","sm")}{e(Bt["name"])}</a>{sponsored_badge(b)}</th></tr></thead><tbody>{rows}
<tr><th>Official site</th><td>{_compare_visit(A, a)}</td><td>{_compare_visit(Bt, b)}</td></tr></tbody></table></div>
<p class="disclose">{"We don't run benchmarks. The recommendation below is based on the listing facts in this table, not on testing." if N else "We don't benchmark tools or rank one above the other here."} Check each official site for current pricing and features before you choose.</p>
{faqh}{guide}{rel}{sponsored_slot_html(t, "../", lambda y, cats={A["category"],Bt["category"]}: y["category"] in cats)}<p class="disclose">Our rankings are never paid, and sponsored spots are always labeled.</p><p style="margin-top:20px"><a href="./">← All comparisons</a></p></section>'''
        ld={"@context":"https://schema.org","@graph":[{"@type":"WebPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B},
            "about":[{"@type":"SoftwareApplication","name":x["name"],**({"url":x["url"]} if str(x.get("link_status") or "").strip().lower()!="dead" else {}),"applicationCategory":x["category"]} for x in (A,Bt)]},
            {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Compare","item":B+"compare/"},{"@type":"ListItem","position":3,"name":f"{A['name']} vs {Bt['name']}","item":canon}]}]}
        if faq: ld["@graph"].append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a_}} for q,a_ in faq]})
        open(f"compare/{s}.html","w").write(shell("../",title,desc,canon,body,ld)); urls.append(canon)
    cards="".join(f'<a class="card" href="{cslug(a,b)}.html"><div class="ct"><span class="icopair">{ico(bs[a],"../","sm")}{ico(bs[b],"../","sm")}</span><h3 style="flex:1">{e(bs[a]["name"])} vs {e(bs[b]["name"])}</h3></div><p>{e(bs[a]["category"])}: {e(bs[a]["description"])}</p></a>' for a,b in PAIRS)
    cards+="".join(f'<a class="card" href="{hs}.html"><div class="ct"><span class="icopair"><span class="ico sm"><span aria-hidden="true" data-l="{e(l1)}"></span></span><span class="ico sm"><span aria-hidden="true" data-l="{e(l2)}"></span></span></span><h3 style="flex:1">{e(ht)}</h3></div><p>{e(hb)}</p></a>' for hs,ht,l1,l2,hb in HAND_COMPARE)
    canon=B+"compare/"; title="Compare AI agent tools side by side · AgentScout"; desc="Side-by-side comparisons of related AI agent tools: coding agents, frameworks, browser automation, voice, search APIs, no-code builders and observability."
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"hasPart":[{"@type":"WebPage","url":f"{B}compare/{cslug(a,b)}.html","name":f"{bs[a]['name']} vs {bs[b]['name']}"} for a,b in PAIRS]+[{"@type":"WebPage","url":f"{B}compare/{hs}.html","name":ht} for hs,ht,_l1,_l2,_hb in HAND_COMPARE]},{"@type":"VideoObject","name":"AgentScout Head-to-Head VS Radar & Benchmark Arena","description":"Animated 6-axis capability radar and side-by-side tug-of-war benchmark comparison across leading AI agent tools on AgentScout.","thumbnailUrl":B+"assets/animations/agentscout-vs-arena-poster.webp","contentUrl":B+"assets/animations/agentscout-vs-arena.mp4","uploadDate":"2026-10-26T18:00:00-07:00","duration":"PT20S"},{"@type":"VideoObject","name":"3-Stage Autonomous AI Agent & MCP Production Pipeline","description":"Animated architecture breakdown showing how engineering teams chain MCP context servers, coding agents, and browser verification.","thumbnailUrl":B+"assets/animations/agentscout-workflow-infographic-poster.webp","contentUrl":B+"assets/animations/agentscout-workflow-infographic.mp4","uploadDate":"2026-10-26T17:00:00-07:00","duration":"PT20S"}]}
    open("compare/index.html","w").write(shell("../",title,desc,canon,f'<div class="crumb"><a href="../">AgentScout</a> / Compare</div><section class="calm"><h1 style="text-align:left">Compare AI agent tools</h1><p class="lede" style="margin-left:0;text-align:left">Closely related tools, side by side, using only facts from our listings.</p><div class="cpick" id="cpick" data-pairs="{",".join(cslug(a,b) for a,b in PAIRS)}"><h2>Compare any two tools</h2><p class="muted" style="margin:0">Pick any two of the {__import__('build_counts').require(t)['tools']} tools in the directory and see them side by side.</p><div class="cp-row"><div class="cp-f"><label for="cp-a">Tool A</label><input id="cp-a" type="text" autocomplete="off" placeholder="Type a tool name" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="cp-a-l"><ul class="cp-l" id="cp-a-l" role="listbox" hidden></ul></div><button class="btn cp-swap" id="cp-swap" type="button" title="Swap" aria-label="Swap tools">⇄</button><div class="cp-f"><label for="cp-b">Tool B</label><input id="cp-b" type="text" autocomplete="off" placeholder="Type a tool name" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="cp-b-l"><ul class="cp-l" id="cp-b-l" role="listbox" hidden></ul></div><button class="btn primary" id="cp-go" type="button">Compare</button><button class="btn" id="cp-copy" type="button">Copy link</button></div><div id="cp-res"></div></div><figure style="margin:18px 0 24px;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--soft)"><video autoplay loop muted playsinline preload="metadata" poster="../assets/animations/agentscout-vs-arena-poster.webp" style="display:block;width:100%;height:auto;max-width:100%"><source src="../assets/animations/agentscout-vs-arena.mp4" type="video/mp4"></video></figure><h2 style="font-size:19px;margin:0 0 14px">Written comparisons</h2><div class="grid" data-pg>{cards}</div></section><script src="../compare-picker.js?v={__import__("build_tasks").ASSET_V}" defer></script>',ld)); urls.insert(0,canon)
    urls+=[f"{B}compare/{hs}.html" for hs,*_ in HAND_COMPARE if __import__("os").path.exists(f"compare/{hs}.html")]  # hand-written pages stay in the sitemap
    # badges page
    canon=B+"badges.html"; title="AgentScout badges for makers · AgentScout"; desc="Free badges for tools listed or featured on AgentScout. Add one to your README or site; it links back to your tool's page."
    ex=bs["langgraph"]
    body=f'''<div class="crumb"><a href="./">AgentScout</a> / Badges</div><section class="calm"><h1 style="text-align:left">Badges for makers</h1>
<p class="lede" style="margin-left:0;text-align:left">If your tool is on AgentScout, you can show it. Badges are free and link to your tool's page, so readers can see how it compares.</p>
<div class="embeds"><div class="embed"><img src="badges/listed-light.svg?v=20261230" alt="Listed on AgentScout (light)" width="220" height="54"><img src="badges/listed-dark.svg?v=20261230" alt="Listed on AgentScout (dark)" width="220" height="54"><p><b>Listed</b>: for any tool in the directory.</p></div>
<div class="embed"><img src="badges/featured-light.svg?v=20261230" alt="Featured on AgentScout (light)" width="220" height="54"><img src="badges/featured-dark.svg?v=20261230" alt="Featured on AgentScout (dark)" width="220" height="54"><p><b>Featured</b>: for tools we've picked as featured.</p></div></div>
{featured_generic(ex)}<h2 style="font-size:18px;margin:32px 0 8px">How to get your snippet</h2><ol><li>Find your tool in the <a href="./#directory">directory</a> and open its page.</li><li>Scroll to "Badge for makers" and copy the HTML or Markdown, in light or dark.</li><li>Paste it into your README, docs or site footer.</li></ol>
<p>Not listed yet? <a href="https://github.com/Clampdown-web/agentscout/issues/new?labels=submission&amp;title=Tool%20submission%3A%20" target="_blank" rel="noopener noreferrer">Submit your tool</a>. Example from the {e(ex["name"])} page:</p>
{badge_html(ex,"").replace('<a href="../badges.html">About badges</a>','')}
<p class="disclose">Badges are SVG files hosted on this site. Please don't change the wording. Featured placements that are paid are always labeled as sponsored on AgentScout.</p></section>'''
    ld={"@context":"https://schema.org","@type":"WebPage","name":title,"description":desc,"url":canon}
    open("badges.html","w").write(shell("",title,desc,canon,body,ld)); urls.insert(0,canon)
    import build_news; urls+=build_news.pages(t)  # per-story news pages + archives (before news.html)
    urls+=seo(t,urls)
    import build_tasks; urls+=build_tasks.pages(t)
    import build_best; urls+=build_best.pages(t)
    import build_free_tools; urls+=build_free_tools.pages(t)
    import build_landing; urls+=build_landing.pages(t)
    import build_mcp_tasks; urls+=build_mcp_tasks.pages(t)
    import build_ci; urls+=build_ci.pages(t)  # /skills/ Agent Skills (Oct 22 2026)
    import build_leaderboard; urls+=build_leaderboard.pages(t)  # /leaderboard/ (Oct 21 2026)
    import build_search; urls+=build_search.page()  # /search/ page (Oct 21 2026)  # Best MCP servers by task (Oct 21 2026)
    import build_trending; urls+=build_trending.pages(t)
    import build_aicite; urls+=build_aicite.pages(t)
    import build_videos; urls+=build_videos.pages(t)
    import build_bot_store; urls+=build_bot_store.pages(t)  # /videos/ How-To Video Guides & Pro Tips Hub (Oct 28 2026)  # MCP pricing + link-status tables, agent cards (Oct 22 2026)
    import os as _os2
    import glob as _g
    _bot_urls=[B+"bot-templates/"]
    for _bx in sorted(_g.glob("bot-templates/*.html")):
        if _bx.endswith("/index.html"): continue
        _bhead=open(_bx,encoding="utf-8").read(4000)
        # Redirect stubs such as bot-templates/null.html stay noindex and out of the sitemap.
        if 'http-equiv="refresh"' in _bhead or 'name="robots" content="noindex' in _bhead: continue
        _bot_urls.append(B+"bot-templates/"+_os2.path.basename(_bx))
    urls+=_bot_urls  # Bot templates (launched Oct 19 2026 PT)
    _have=set(urls); urls+=[B+x for x in sorted(_g.glob("best/*-alternatives.html")) if B+x not in _have and 'http-equiv="refresh"' not in open(x).read(4000)]  # kept alternatives pages stay in the sitemap (Oct 20 2026)
    import build_guides; urls+=build_guides.pages()
    urls=[u for u in urls if not sitemap_drop(u)]  # sponsor.html leaves the sitemap; stories and alternatives stay
    urls+=indexable_extra_urls()  # free tools the growth step publishes; a later full sitemap rewrite used to drop them
    sm=['<?xml version="1.0" encoding="UTF-8"?>','<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in [B+s for s in SITEMAP_SEED]+[f"{B}tools/{x['slug']}.html" for x in t]+urls:
        if sitemap_drop(u): continue
        import build_rich; _r=build_rich.R.get(u.rsplit("/",1)[-1][:-5],{}) if "/tools/" in u else {}
        sm.append(f"  <url><loc>{u}</loc><lastmod>{max(today,_r.get('updated',today))}</lastmod></url>")
    open("sitemap.xml","w").write("\n".join(sm+["</urlset>",""]))
    print(len(PAIRS),"comparisons, badges page, sitemap",len(sm)-2,"urls")

# ---- Core sitemap (Nov 18 2026, indexing hygiene) ----
# The highest-value indexable pages: home, about, how-it-started, mcp/status,
# the top categories, the ~20 best-enriched tools per main category, plus every
# tool with hand-written pros/cons or live MCP probe data, plus every indexable
# /tasks/ page (list job 7, Dec 10 2026). 150-400 URLs.
CORE_SITEMAP_FIXED=["","about.html","how-it-started.html","mcp/status/"]
CORE_SITEMAP_CATEGORIES=10
CORE_SITEMAP_PER_CATEGORY=20
CORE_SITEMAP_MAX=400
def _enrich_score(r):
    fields=sum(1 for k in ("long","who","features","pros","cons","setup","faq","pricing","pricing_v","mcp") if r.get(k))
    words=0
    for k in ("long","features","pros","cons"):
        words+=sum(len(str(p).split()) for p in (r.get(k) or []) if isinstance(p,str))
    return (fields,words)
def core_sitemap_urls(t):
    """URLs for sitemap-core.xml, before intersecting with sitemap.xml. At most CORE_SITEMAP_MAX."""
    import collections
    import build_rich
    R=build_rich.R
    by={x["slug"]:x for x in t}
    cats=collections.Counter(x["category"] for x in t)
    main=[c for c,_ in cats.most_common(CORE_SITEMAP_CATEGORIES)]
    urls=[B+s for s in CORE_SITEMAP_FIXED]
    urls+=[B+"categories/"+catslug(c)+".html" for c in main]
    picked=[]
    for c in main:
        items=[x for x in t if x["category"]==c]
        items.sort(key=lambda x:(_enrich_score(R.get(x["slug"]) or {})+(x["slug"],)),reverse=True)
        picked+=[f"{B}tools/{x['slug']}.html" for x in items[:CORE_SITEMAP_PER_CATEGORY]]
    extra=[]
    for slug,r in R.items():
        if slug not in by: continue
        if (r.get("pros") and r.get("cons")) or r.get("mcp"):
            extra.append(f"{B}tools/{slug}.html")
    urls+=picked+extra
    seen=set(); out=[]
    for u in urls:
        if u not in seen: seen.add(u); out.append(u)
    return out[:CORE_SITEMAP_MAX]
def write_core_sitemap(t):
    """TASK-78: sitemap-core.xml retired (its URLs duplicated the section
    sitemaps). Remove the file if a stale copy is present; write nothing."""
    import os
    if os.path.exists("sitemap-core.xml"):
        os.remove("sitemap-core.xml")
        print("core sitemap retired: removed sitemap-core.xml")
    return 0

# ---- SEO pages: categories, best-of guides, 404, llms.txt ----
CAT_INTRO={  # hand-written intros for categories added Oct 18, 2026 (others use the generic lede)
"memory & RAG":"Memory layers, vector and graph stores, and document parsers that give agents long-term memory and let them search your files: tools like Mem0, Zep, Supermemory, Cognee, LlamaParse and MarkItDown.",
"customer support":"AI support agents that answer customer questions, resolve tickets and take actions such as refunds, then hand off to a person when needed: Intercom Fin, Decagon, Sierra, Forethought and more.",
"sales & marketing":"AI SDRs, outbound and lead-research agents, plus marketing, SEO and social media agents for go-to-market teams: 11x, Artisan, Clay, Close, Jasper and more.",
"sandboxes & code execution":"Isolated sandboxes, microVMs and code-execution runtimes where agents can run generated code, shell commands and files without touching your machine: E2B, Modal, microsandbox, forkd, Judge0, Cloudflare Sandbox SDK and more.",
"security & governance":"Tools that keep agents safe and accountable: guardrails, prompt-injection and MCP scanners, credential brokers, sandbox policies and AI security-operations agents.",
"film & TV production":"AI tools for every stage of making film and TV: script breakdowns, storyboards and previs, virtual production and mocap, then post: editing, subtitles, color, VFX, upscaling and visual dubbing. Agentic tools that edit or plan for you on request (Descript's Underlord, Premiere AI Assistant, Eddie AI, Quickture, OpenMontage, VideoDB Director) come first.",
"video generation":"Models and apps that generate video from text, images or references, from Runway, Luma, Google Flow, Kling and Firefly to open models you can run yourself, like LTX-2, Wan and HunyuanVideo. Tools with agents that plan and run multi-shot work come first.",
"film & TV audio":"Audio post for film, TV and video: dialogue cleanup and repair, ADR and AI dubbing voices, Foley and sound effects, and mixing. Plugins like iZotope RX and sonible sit alongside dubbing services and open Foley models. For AI sound effects, also see ElevenLabs in Voice.",
"music production":"AI for making and finishing music: song and score generation, vocal synthesis and tuning, stem separation, and mixing and mastering assistants such as iZotope Ozone and LANDR. Agentic music editors come first.",
"image generation":"AI image generators and open image models: Midjourney, Leonardo, Ideogram, FLUX, Recraft, Nano Banana and Krea, plus open-source apps you run yourself such as Invoke, Krita AI Diffusion, SwarmUI and Qwen-Image. Tools that are commercially safe (licensed training data) say so in their listing.",
"graphic design & branding":"Design agents and AI design tools for logos, brand kits, social posts, ads, UI mockups and vectors: Canva AI, Lovart, Adobe Express, Figma Make, Google Stitch, Pomelli and Penpot's MCP lead the page, since they plan and build designs for you on request.",
"3D & concept art":"Text and image to 3D models and worlds, auto-rigging and character animation, sketch-to-render for product and architecture, and 3D scanning: Meshy, Tripo, Rodin, Spline, Vizcom, Hunyuan3D, TRELLIS, World Labs Marble and more.",
"photography & photo editing":"AI for photographers: culling, editing in your own style, portrait retouching, upscaling and restoration, background removal, product photos, headshots, real-estate editing and private AI photo libraries. Lightroom and Photoshop's AI Assistant come first, then Aftershoot, Imagen, Evoto, Topaz and others.",
"MCP servers":"Model Context Protocol (MCP) servers that plug Claude, Cursor, Codex, ChatGPT and other MCP clients into databases, docs, payments, browsers and SaaS apps, plus MCP gateways, registries and frameworks for building and running them: Context7, Smithery, DBHub, Serena, ToolHive, Obot and more. For hosting, model gateways, auth and other agent plumbing, see agent infra.",
"agent infra":"The infrastructure behind AI agents that is not primarily MCP: LLM and AI gateways, inference clouds, agent runtimes and control planes, tool-integration and auth platforms, agent email, payments and identity layers, and agent filesystems: LiteLLM, Portkey, Composio, Nango, Groq, Replicate, Together AI and more. MCP servers have their own page.",
"models & local runtimes":"Agentic models and the apps that run open models on your own computer or server, such as Ollama, LM Studio, LocalAI and Jan.",
"data & analytics":"SQL and BI agents, text-to-SQL copilots, and spreadsheet or data-pipeline agents that query a warehouse, build a chart, and explain the result in plain language.",
"DevOps & cloud":"Kubernetes, cloud, and SRE agents that investigate incidents, read CI logs, and apply infrastructure changes with a human still in the loop.",
"QA & testing":"Autonomous QA agents that write and run end-to-end or unit tests, reproduce bugs, and report failures with steps you can replay.",
"finance & accounting":"Bookkeeping, FP&A, tax, billing, and accounts-payable agents that close the books, categorize transactions, and draft the numbers finance teams review.",
"legal & compliance":"Contract-review, legal-research, and compliance agents for SOC 2, GDPR, and policy work, built to cite the clause and leave the signature to a person.",
"HR & recruiting":"Sourcing, screening, and onboarding agents that search profiles, rank applicants against a role, and schedule interviews inside the ATS you already use.",
"education & tutoring":"AI tutors, course builders, and study agents that turn notes or a syllabus into explanations, practice, and flashcards paced to the learner.",
"healthcare & biotech":"Clinical scribes, medical-coding assistants, and bioinformatics agents that draft notes, map codes, or query public biomedical data for a clinician or scientist to check.",
"e-commerce & retail":"Shopify, catalog, and merchandising agents that answer shoppers, update listings, and tune pricing or recommendations for online stores.",
"robotics & physical AI":"Embodied agents, ROS and simulation stacks, and hardware-control tools that turn a language goal into motion on a robot or a simulated world.",
}
def catslug(c): return re.sub(r"[^a-z0-9]+","-",c.lower()).strip("-")
def meta(x,n=155):
    # TASK-78: always <=n chars. The category/pricing tail (which carries the
    # protected "MCP servers" term) is kept whole; the maker's description is
    # word-boundary trimmed to fit instead of returning the overlong string.
    tail=f'. {x["category"]} tool; pricing: {(x.get("pricing_detail") or x["pricing"])}.'
    head=f'{x["name"]}: '
    s=head+x["description"].rstrip(".")+tail
    if len(s)<120: s+=" Alternatives and facts on AgentScout."
    if len(s)<=n: return s
    if len(head)+len(tail)>=n:  # very long name/pricing: keep name + category, clip pricing
        tail=f'. {x["category"]} tool.'
        if len(head)+len(tail)>=n:
            return clip_text(head.rstrip(": ")+tail,n)
    room=n-len(head)-len(tail)
    desc=clip_text(x["description"].rstrip("."),room)
    return head+desc+tail
def _meta_drops_mcp(full, cut):
    """True when the 155-character cut drops MCP server / MCP servers.

    The SEO lint requires those phrases when the previous meta already had them.
    The word boundary matches scripts/lint_seo_terms.py, so "MCP server" does
    not count as "MCP servers".
    """
    for term in ("MCP servers", "MCP server"):
        pat=r"(?<![A-Za-z0-9])"+re.escape(term)+r"(?![A-Za-z0-9])"
        if re.search(pat, full, re.I) and not re.search(pat, cut, re.I):
            return True
    return False
import datetime as _dt
from zoneinfo import ZoneInfo as _Z
def week_new(x): return (not x.get("seed")) and x.get("added","")>=(_dt.datetime.now(_Z("America/Los_Angeles")).date()-_dt.timedelta(days=6)).isoformat()
def newfirst(items): return sorted(items,key=lambda x:(not week_new(x),"" if not week_new(x) else "~"+"".join(chr(255-ord(c)) for c in x.get("added",""))))
def added_line(x):
    a=x.get("added")
    if not a: return ""
    try: lab=_dt.date.fromisoformat(a).strftime("%b %-d, %Y")
    except Exception: return ""
    return f'<p class="addedago">Added <time class="ago" datetime="{e(a)}">{e(lab)}</time></p>'
def ptag(p):
    """Pricing class for search filters (Oct 21 2026); mirrors pc() in index.html. 'See site' and plain source-available stay unknown, never free."""
    p=(p or "").lower()
    if re.match(r"^(open|free$)",p): return "freemium" if re.search(r"cloud|enterprise|paid|hosted",p) else "free"
    if "freemium" in p or "+ cloud" in p: return "freemium"
    if re.match(r"^(paid|usage|enterprise)",p): return "paid"
    return "unknown"
FUNDS='<span class="b funds" title="Can move money: this tool can sign or send crypto transactions from a connected wallet. Use spend limits, a separate wallet and human approval for large amounts.">⚠ Moves funds</span>'
def _mrr():
    import sys
    from pathlib import Path
    p=str(Path(__file__).resolve().parent/"scripts")
    if p not in sys.path: sys.path.insert(0,p)
    import mcp_response_rate as mrr
    return mrr
def _compare_visit(tool, slug):
    """Hide the compare Visit link when the listing is dead or repeatedly unreachable."""
    dead = str(tool.get("link_status") or "").strip().lower() == "dead"
    try:
        unavail = _link_health().is_unavailable_slug(slug)
    except Exception:
        unavail = False
    if dead or unavail:
        return "Site currently unreachable."
    return '<a href="' + e(tool["url"]) + '" target="_blank" rel="' + visit_rel(slug) + '">Visit ↗</a>'


def _link_health():
    import sys
    from pathlib import Path
    p=str(Path(__file__).resolve().parent/"scripts")
    if p not in sys.path: sys.path.insert(0,p)
    import link_health
    return link_health
def listed_tools(items):
    """Drop hidden listings. The same list comes back when none are hidden."""
    hidden=_link_health().hidden_slugs()
    if not hidden: return items
    return [x for x in items if x.get("slug") not in hidden]
def card(x,d="../",sponsored=False):
    attrs=health=""
    if x.get("category")=="MCP servers":
        m=_mrr(); attrs=m.responds_attrs(x["slug"]); health=m.badge_html_for(x["slug"])
    disc=is_disc(x)
    tag='<span class="b warn">Discontinued</span>' if disc else ""
    ub=_link_health().unavailable_badge() if _link_health().is_unavailable_slug(x.get("slug")) else ""
    cls="card tile is-disc" if disc else "card tile"
    return f'<a class="{cls}" data-s="{e(x["slug"])}"{attrs} data-p="{ptag(x.get("pricing"))}" data-o="{1 if (x.get("pricing") or "").lower().startswith("open") else 0}" data-a="{e(x.get("added") or "")}" data-g="{x.get("github_stars") if x.get("github_stars") is not None else -1}" href="{d}tools/{x["slug"]}.html"><div class="ct">{ico(x,d)}<div class="tn"><h3>{e(x["name"])}</h3><div class="badges">{"<span class=\"b new\">New</span>" if week_new(x) else ""}<span class="b cat has-cico">{cico(x["category"])}{e(x["category"])}</span><span class="b">{e(x["pricing"])}</span>{tag}{ub}{sponsored_badge(x["slug"])}{health}{FUNDS if x.get("moves_funds") else ""}</div></div></div><p class="hook">{e(x["description"])}</p>{added_line(x)}</a>'

# Category icons baked into HTML (paths read from app.js so site JS and build share one map; "tag" fallback).
def _load_icons():
    import re
    s=open("app.js").read(); blk=s[s.index("var P={")+7:s.index("},FB=")]
    m={k.strip('"'):v for k,v in re.findall(r'("[^"]+"|\w+):\'([^\']*)\'',blk)}
    m["__fb"]=re.search(r"FB='([^']*)'",s).group(1); return m
_ICONS=None
def cico(c):
    global _ICONS
    if _ICONS is None: _ICONS=_load_icons()
    p=_ICONS.get((c or "").strip().lower(),_ICONS["__fb"])
    return f'<svg class="cico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{p}</svg>'
MEDIA_CATS={"film & TV production","video generation","film & TV audio","music production"}
# Related tools that stay in their own category but belong with the media categories (cross-linked both ways, Oct 18, 2026)
MEDIA_XLINK={"film & TV production":["davinci-resolve-mcp","mux-mcp","picsart-genai-mcp","mcp-for-blender","happyscribe-mcp","vidiq-mcp","twelvelabs-jockey-mcp","valossa-assistant-mcp","genspark","skywork"],
 "video generation":["minimax-mcp","picsart-genai-mcp","genspark","skywork","krea"],
 "film & TV audio":["elevenlabs-agents","deepgram","happyscribe-mcp","minimax-mcp"],
 "music production":["elevenlabs-agents","minimax-mcp"],
 # Art, design, 3D & photo categories (Oct 18, 2026)
 "image generation":["comfyui","adobe-firefly","higgsfield","dreamina","luma-dream-machine","picsart-genai-mcp","minimax-mcp"],
 "graphic design & branding":["canva-mcp","figma-mcp-server","talk-to-figma-mcp","framelink-figma-mcp","figma-console-mcp","icons8-mcp","brandfetch-mcp","logo-dev-mcp"],
 "3D & concept art":["mcp-for-blender","scenario","intangible","simulon"],
 "photography & photo editing":["imagesorcery-mcp","picsart-genai-mcp","topaz-video","magic-studio"],
 # Secondary placements (Oct 20, 2026, owner-approved): main category stays as-is
 "MCP servers":["tinyfish","cosvoice"]}
ART_CATS={"image generation","graphic design & branding","3D & concept art","photography & photo editing"}
LEAD_CATS=MEDIA_CATS|ART_CATS  # category pages that lead with agentic tools
def media_xlink_cats(slug): return [c for c,v in MEDIA_XLINK.items() if slug in v]
def media_xlink_html(c,t):
    by={x["slug"]:x for x in t}; its=[by[s] for s in MEDIA_XLINK.get(c,[]) if s in by]
    if not its: return ""
    note=' ElevenLabs also makes AI sound effects and music.' if c in("film & TV audio","music production") else ""
    return f'<h2 style="font-size:18px;margin:32px 0 10px">Related tools in other categories</h2><p class="muted" style="margin:0 0 10px;font-size:14px">These are listed under their main category but are useful for {e(c)} work too.{note}</p><div class="grid" data-pg>{"".join(card(x) for x in its)}</div>'
def agentic_first(path,items):
    """Media category pages (Oct 18, 2026) lead with agentic tools; the order is otherwise unchanged."""
    if path in {f"categories/{catslug(c)}.html" for c in LEAD_CATS}: return sorted(items,key=lambda x:not x.get("agentic"))
    return items
def is_disc(x):
    return "discontinued" in (x.get("maturity") or "").lower()
def disc_count_html(n, hidden):
    """Both numbers stay the catalog total. The note says how many cards the checkbox is hiding."""
    return (f'<span class="when-disc-off">Showing {n:,} of {n:,} tools ({hidden:,} discontinued hidden)</span>'
            f'<span class="when-disc-on">Showing {n:,} of {n:,} tools</span>')
def disc_toggle():
    return '<label class="fchk"><input type="checkbox" id="fdisc"> Show discontinued servers</label>'
def catbar(n, responds=False, hidden_disc=0):
    opt='<option value="responds">Responds</option>' if responds else ''
    toggle=disc_toggle() if hidden_disc else ''
    count=disc_count_html(n, hidden_disc) if hidden_disc else f'Showing {n} of {n} tools'
    return ('<div class="filters cfilters" id="cfilters" role="group" aria-label="Filter and sort these tools"><label for="fprice">Pricing</label><select id="fprice" class="ucsel"><option value="">Any pricing</option><option value="free">Free</option><option value="freeplan">Free or free plan</option><option value="freemium">Freemium</option><option value="paid">Paid</option><option value="unknown">Pricing not listed</option></select>'
 '<label class="fchk"><input type="checkbox" id="fos"> Open source only</label>'+toggle+'<label for="fsort">Sort</label><select id="fsort" class="ucsel"><option value="">Recommended</option><option value="new">Newest first</option><option value="loved">Most loved</option><option value="stars">GitHub stars</option><option value="az">Name A–Z</option>'+opt+'</select>'
 '<button type="button" class="chip" id="freset" hidden>Clear all filters</button></div><p class="count" id="ccount" aria-live="polite">'+count+'</p><p class="snote muted" id="snote" hidden></p>')
def listing_page(path,title,desc,h1,lede,items,crumb,extra="",pre="",more=None):
    canon=B+path
    rows=list(agentic_first(path,newfirst(items)))
    seen={x["slug"] for x in rows}
    for x in more or []:
        if x["slug"] not in seen:
            rows.append(x); seen.add(x["slug"])
    nd=sum(1 for x in rows if is_disc(x))
    listed=rows[:60] if path.startswith("categories/") and len(rows)>60 else rows
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
        {"@type":"ItemList","numberOfItems":len(listed),"itemListElement":[{"@type":"ListItem","position":i+1,"name":x["name"],"url":f"{B}tools/{x['slug']}.html"} for i,x in enumerate(listed)]},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":crumb,"item":canon}]}]}
    _sec = '<section class="sheet" style="padding-top:8px;text-align:left">' if path.startswith("categories/") else '<section class="calm">'
    _mcp_cat = path=="categories/mcp-servers.html"
    _mcp_best = path.startswith("best/mcp-servers-for-")
    _bar = _script = _list = ""
    if _mcp_best:
        _m=_mrr(); _bar=_m.responds_bar(); _script=_m.responds_script("../"); _list=' data-responds-list'
    _discbar=catbar(len(items), responds=_mcp_cat, hidden_disc=nd) if path.startswith("categories/") else (disc_toggle()+'<p class="count">'+disc_count_html(len(rows), nd)+'</p>' if nd else "")
    _ordered=agentic_first(path,newfirst(rows))
    _slim=""
    # TASK-78: a heavy category grid (mcp-servers: 3.2 MB of cards) SSR-caps
    # at SLIM_SSR cards; the rest hydrate from api/tools.json on Show more or
    # first filter/sort use, and a compact link list keeps every tool
    # crawlable without JavaScript. ItemList is already capped at 60 above.
    if path.startswith("categories/") and len(_ordered)>300:
        _vis,_rest=_ordered[:SLIM_SSR],_ordered[SLIM_SSR:]
        _links=" · ".join(f'<a href="../tools/{x["slug"]}.html">{e(x["name"])}</a>' for x in _rest)
        # TASK-78 QA: api/tools.json lacks discontinued + responds data, so
        # ship a compact meta map for the hydrated cards (only slugs that
        # need it): slug -> [disc, resp, rr, rn], mirroring card() attrs so
        # catfilter discontinued-hiding and responds sorting survive Show more.
        _meta={}
        for x in _rest:
            _disc=1 if is_disc(x) else 0
            _resp=_rr=_rn=0
            if x.get("category")=="MCP servers":
                _at=_mrr().responds_attrs(x["slug"])
                _resp=1 if 'data-resp="1"' in _at else 0
                if _resp:
                    _m2=re.search(r'data-rr="([0-9.]+)" data-rn="(\d+)"',_at)
                    if _m2: _rr,_rn=float(_m2.group(1)),int(_m2.group(2))
            if _disc or _resp: _meta[x["slug"]]=[_disc,_resp,_rr,_rn]
        _slim=(slim_more_html(len(_vis),len(_ordered))
               +slim_payload("cards","../api/tools.json","../",[{"box":"cgrid","slugs":[x["slug"] for x in _rest]}],[x["slug"] for x in _vis],len(_ordered),meta=_meta)
               +f'<section class="alltools" style="margin:28px 0 0"><h2 style="font-size:16px;margin:0 0 8px">All {e(crumb)} tools</h2><p class="muted" style="font-size:13.5px;line-height:1.9;overflow-wrap:anywhere">{_links}</p></section>')
        _ordered=_vis
    body=f'<div class="crumb"><a href="../">AgentScout</a> / {e(crumb)}</div>{_sec}<h1 style="text-align:left"{' class="has-cico"' if path.startswith("categories/") else ""}>{cico(crumb) if path.startswith("categories/") else ""}{e(h1)}</h1><p class="lede" style="margin-left:0;text-align:left">{lede}</p>{pre}{_discbar}{_bar}<div class="grid" data-pg{' id="cgrid" data-total="'+str(len(rows))+'"' if path.startswith("categories/") else ""}{_list}>{"".join(card(x,sponsored=path.startswith("best/")) for x in _ordered)}</div>{_slim}{extra}{_script}{'<script src="../catfilter.js?v='+_mrr().RESPONDS_JS_V+'" defer></script>' if path.startswith("categories/") else ""}<p class="disclose">Facts come from our directory listings; pricing is as each maker states it. Check official sites before you choose.</p></section>'
    open(path,"w").write(shell("../",title,desc,canon,body,ld)); return canon
# --- Natural category <title> wording (Oct 18 2026) ---
_CAT_TT={"app builders":"AI app builders","browser/computer use":"browser and computer use agents","business agents":"AI business agents","coding":"AI coding agents and tools",
  "crypto":"crypto AI agent tools","customer support":"AI customer support agents","evals & observability":"AI agent evals & observability tools","frameworks":"AI agent frameworks",
  "games":"AI game agents and tools","MCP servers":"MCP servers & MCP tools","agent infra":"AI agent infrastructure tools","film & TV production":"AI film & TV production tools","video generation":"AI video generation tools","film & TV audio":"AI film & TV audio tools","music production":"AI music production tools","image generation":"AI image generators","graphic design & branding":"AI graphic design & branding tools","3D & concept art":"AI 3D & concept art tools","photography & photo editing":"AI photography & photo editing tools","memory & RAG":"AI agent memory & RAG tools","models & local runtimes":"models & local runtimes for AI agents",
  "no-code builders":"no-code AI agent builders","personal agents":"personal AI agents","productivity":"AI productivity agents","research":"AI research agents",
  "sales & marketing":"AI sales & marketing agents","sandboxes & code execution":"AI agent sandboxes & code execution tools","security & governance":"AI agent security & governance tools","vision":"AI vision agent tools","voice":"AI voice agents",
  "data & analytics":"AI data and analytics agents","DevOps & cloud":"AI DevOps and cloud agents","QA & testing":"AI QA and testing agents","finance & accounting":"AI finance and accounting agents",
  "legal & compliance":"AI legal and compliance agents","HR & recruiting":"AI HR and recruiting agents","education & tutoring":"AI education and tutoring agents","healthcare & biotech":"AI healthcare and biotech agents",
  "e-commerce & retail":"AI e-commerce and retail agents","robotics & physical AI":"AI robotics and physical agents"}
def cat_phrase(c): return _CAT_TT.get(c, c+' AI agent tools')
def fmt_n(n): return f"{int(n):,}"
def cat_title(c,n): return f"Best {cat_phrase(c)} (2026) · AgentScout"  # TASK-18: no catalog total in the title ("3194 Best MCP Servers" is out)
def mcp_client_copy(client, named, cat):
    """Subset size for one MCP client. The meta description carries only the subset
    count; the directory totals stay in the body lede (count_sentence, TASK-18).

    named mixes MCP servers with other tools whose listings mention the client.
    The directory totals are api/metrics.json, the same file the homepage reads.
    The date is in the same sentence as the subset count.
    """
    n=len(named)
    n_mcp=sum(1 for x in named if x.get("category")=="MCP servers")
    when=cat.get("updated_display") or cat.get("updated") or ""
    tools_n, mcp_n = f"{cat['tools']:,}", f"{cat['mcp']:,}"
    count_sentence=(
        f"As of {when}, AgentScout lists {tools_n} tools, including {mcp_n} MCP servers. "
        f"These {n} listings say in their own listing or docs that they work with {e(client)} "
        f"({n_mcp} are MCP servers), with our picks first, then sorted by GitHub stars."
    )
    desc=(
        f"{n} listings work with {client} ({n_mcp} are MCP servers). "
        f"Each links to its AgentScout page. Pricing is as stated. "
        f"Affiliate links do not change the order."
    )
    if len(desc)>160: desc=desc[:157].rstrip()+"..."
    return {"n":n,"n_mcp":n_mcp,"desc":desc,"count_sentence":count_sentence}
def seo(t,urls):
    import os,collections
    t=listed_tools(t)
    os.makedirs("categories",exist_ok=True); os.makedirs("best",exist_ok=True)
    cats=collections.Counter(x["category"] for x in t); out=[]
    nav='<h2 style="font-size:16px;margin:32px 0 10px">All categories</h2><div class="badges">'+"".join(f'<a class="b uc has-cico" href="{catslug(c)}.html">{cico(c)}{e(c)} ({fmt_n(n)})</a>' for c,n in cats.most_common())+'</div>'
    for c,n in cats.most_common():
        items=[x for x in t if x["category"]==c]
        title=cat_title(c,n)
        _nm=', '.join(x['name'] for x in (agentic_first(f"categories/{catslug(c)}.html",newfirst(items)) if c in LEAD_CATS else items)[:3])
        desc=next((d for d in (f"Link-checked {cat_phrase(c)}, including {_nm}. Pricing as stated by makers, audience and maturity.",f"Link-checked {cat_phrase(c)}, including {_nm}. Pricing as makers state it.",f"Link-checked {cat_phrase(c)}, including {_nm}.") if len(d)<=158),f"Link-checked {cat_phrase(c)}, including {_nm}."[:158])
        import build_tasks as _bt,build_subtasks as _bs
        _tm=_bt.mapping(t); _ids={id(x) for x in items}
        _tc=sorted([(s2,T2[1],sum(id(y) in _ids for y in i2)) for s2,(T2,i2) in _tm.items()],key=lambda z:(-z[2],z[1]))
        _tc=[z for z in _tc if z[2]>=3][:14]
        _chips=('<h2 style="font-size:16px;margin:18px 0 8px">Tasks in this category</h2><div class="badges">'+"".join(f'<a class="b uc" href="../tasks/{s2}.html">{e(_cap(l))} ({fmt_n(k)})</a>' for s2,l,k in _tc)+'</div>') if _tc else ""
        _nd=sum(1 for x in items if is_disc(x))
        _cn={"MCP servers":"MCP servers and MCP tools","agent infra":"agent infrastructure tools"}.get(c,c+" tools"); _lede=f"{fmt_n(n)} {e(_cn)} in the AgentScout directory, each with a link-checked listing."+(f" {fmt_n(_nd)} discontinued hidden until you turn on Show discontinued servers." if _nd else "")
        if c in CAT_INTRO: _lede+=" "+CAT_INTRO[c]
        if c=="MCP servers":
            import build_aicite as _bac
            _hs=_bac.handshake_sentence()
            _lede+=f' <strong>{e(_bac.reach_sentence(_bac.mcp_reachability(t)))}</strong> (<a href="../mcp/status/">MCP status, updated daily, around 7 AM PT</a> · <a href="../mcp/pricing.html">MCP pricing table</a> · <a href="../mcp/connect.html">connect our free MCP server</a>).'
            if _hs:
                _lede+=" "+e(_hs)
        _pre=f'<p class="tcount" style="margin:0 0 6px;font-size:14px;color:var(--muted)">There are {fmt_n(n)} {e(_cn)}{f" ({fmt_n(_nd)} discontinued hidden)" if _nd else ""}: {e(_bs.price_line(items))}.</p>'+_chips
        if c=="business agents":
            _pre=('<p>The cards are the shelf. <a href="../guides/how-to-choose-ai-agents-for-your-business.html">How to choose AI agents for your business</a> covers which job to hand off first, what the pricing models look like, and how to test one for a week.</p>')+_pre
        elif c=="customer support":
            _pre=('<p>Answering repeat tickets is the usual first job for an agent. <a href="../guides/how-to-choose-ai-agents-for-your-business.html">How to choose AI agents for your business</a> walks through that choice, the cost, and a one-week test.</p>')+_pre
        if c=="crypto":  # Wallet safety sub-section + Moves funds explainer (Oct 21 2026, owner-approved)
            _ws=[x for x in items if x.get("wallet_safety")]; _mf=sum(1 for x in items if x.get("moves_funds"))
            if _ws: _pre+=(f'<section id="wallet-safety" aria-labelledby="wallet-safety-h"><h2 id="wallet-safety-h" style="font-size:18px;margin:24px 0 6px">Wallet safety</h2>'
                f'<p style="margin:0 0 10px;font-size:14px">{len(_ws)} tools that check a token, contract, address or site before you or your agent sign: scam and phishing flags, risky approvals, honeypots, sanctions and transaction simulation. '
                f'Run one of these before any tool marked <span class="b funds">⚠ Moves funds</span> ({_mf} in this category) sends money. Those tools can sign or send transactions from a connected wallet, so give them a separate wallet, spend limits and human approval for large amounts. Not financial advice.</p>'
                f'<div class="grid" data-pg>{"".join(card(x) for x in sorted(_ws,key=lambda x:x["name"].lower()))}</div></section><h2 style="font-size:18px;margin:28px 0 6px">All crypto tools</h2>')
        _by={x["slug"]:x for x in t}
        _more=[_by[s] for s in MEDIA_XLINK.get(c,[]) if s in _by]
        out.append(listing_page(f"categories/{catslug(c)}.html",title,desc,({"MCP servers":"MCP servers and MCP tools","agent infra":"AI agent infrastructure tools"}.get(c) or (f"{c[0].upper()+c[1:]} AI tools" if c in LEAD_CATS else f"{c[0].upper()+c[1:]} AI agent tools")),_lede,items,c[0].upper()+c[1:],media_xlink_html(c,t)+_bs.repo_table(items,title=f"Top {c} repos on GitHub")+nav,pre=_pre,more=_more))
    tiles="".join(f'<a class="card" href="{catslug(c)}.html"><div class="ct"><h3 class="has-cico">{cico(c)}{e(c[0].upper()+c[1:])}</h3></div><p>{fmt_n(n)} tool{"s" if n!=1 else ""}</p></a>' for c,n in cats.most_common())
    canon=B+"categories/"; title=f"AI agent tool categories · AgentScout"; desc=f"Browse AI agent tools by category: coding agents, MCP servers and infra, frameworks, browser use, voice, research, evals and more."
    open("categories/index.html","w").write(shell("../",title,desc,canon,f'<div class="crumb"><a href="../">AgentScout</a> / Categories</div><section class="sheet" style="padding-top:8px;text-align:left"><h1 style="text-align:left">AI agent tool categories</h1><p class="lede" style="margin-left:0;text-align:left">{len(cats)} categories, {fmt_n(len(t))} tools.</p><div class="grid" data-pg>{tiles}</div></section>',{"@context":"https://schema.org","@type":"CollectionPage","name":title,"description":desc,"url":canon}))
    out.insert(0,canon)
    mcp=[x for x in t if x["category"]=="MCP servers" or "connect tools via MCP" in x["use_cases"]]
    # MCP cluster (Oct 18 2026; Oct 20 split): categories/mcp-servers is the main "MCP servers" page (best/mcp-servers redirects there).
    # Client guides are client-specific: only listings whose text says they work with that client.
    try: _RICH=json.load(open("tool_rich.json"))
    except Exception: _RICH={}
    def _says(x,pat):
        r=_RICH.get(x["slug"]) or {}
        txt=x["description"]+" "+json.dumps([r.get("long"),r.get("features")],ensure_ascii=False)
        return bool(re.search(pat,txt))
    CLIENTS=[("claude-code","Claude Code",r"\bClaude\b(?! (?:Sonnet|Opus|Haiku|models?\b))"),("cursor","Grok Build (formerly Cursor)",r"\bCursor\b"),("codex","Codex",r"\bCodex\b")]
    guides=' · '.join(f'<a href="mcp-servers-for-{s}.html">MCP servers for {c}</a>' for s,c,_ in CLIENTS)
    import build_counts as _bccat
    _cat=_bccat.metrics_catalog()
    for s,client,pat in CLIENTS:
        named=[x for x in mcp if _says(x,pat)]
        named=sorted(named,key=lambda x:(x.get("github_stars") is None,-(x.get("github_stars") or 0),x["name"].lower()))
        cl=[x for x in t if x["slug"]==s or x["name"] in {"Claude Code":["Claude Code"],"Grok Build (formerly Cursor)":["Grok Build (formerly Cursor)","Cursor"],"Codex":["OpenAI Codex CLI"]}.get(client, [client])]
        cll=f' See our <a href="../tools/{cl[0]["slug"]}.html">{e(cl[0]["name"])} listing</a>.' if cl else ""
        copy=mcp_client_copy(client, named, _cat)
        # TASK-27: the (2026) title is capped at 47 chars by build_title_brand, which cut
        # "Grok Build (formerly Cursor)" mid-clause. Short title only; the H1 keeps the full name.
        tclient = "Grok Build" if s == "cursor" else client
        out.append(listing_page(f"best/mcp-servers-for-{s}.html",f"Best MCP servers for {tclient} (2026) · AgentScout",
            copy["desc"],
            f"MCP servers that work with {client}",f"{client} is an MCP client. {copy['count_sentence']} Check each tool's docs for {e(client)} setup.{cll} For every MCP server in the directory, see the <a href=\"../categories/mcp-servers.html\">MCP servers category</a>.",named,f"MCP servers for {client}",'<p style="margin-top:24px">More guides: <a href="../categories/mcp-servers.html">All MCP servers</a> · '+guides+'</p>'))
    out.append(news_page(t)); out.append(free_tools(t)); out.append(newsletter_page())
    alt=[x for x in t if x["category"]=="coding" and x["slug"]!="cursor"]
    out.append(listing_page("best/cursor-alternatives.html",f"{len(alt)} Best Grok Build (formerly Cursor) Alternatives (2026): Free & Open-Source · AgentScout",
        f"Compare {len(alt)} Grok Build (formerly Cursor) alternatives in 2026 ({sum(1 for x in alt if x['pricing'].startswith('Open'))} open source), including Windsurf, Claude Code, Cline and GitHub Copilot. Pricing & stars."[:158],
        "Grok Build (formerly Cursor) alternatives (2026)",f'{len(alt)} other coding agents and AI editors in the AgentScout directory. See also our <a href="../tools/cursor.html">Grok Build (formerly Cursor) listing</a> and <a href="../compare/cursor-vs-windsurf.html">Grok Build (formerly Cursor) vs Windsurf</a>.',alt,"Grok Build (formerly Cursor) alternatives"))
    # 404
    s=shell("/","Page not found · AgentScout","This page doesn't exist on AgentScout.",B,f'<section class="calm"><h1>Page not found</h1><p class="lede">That page doesn\'t exist. Try the <a href="/#directory">directory</a> or <a href="/categories/">categories</a>.</p></section>',{"@context":"https://schema.org","@type":"WebPage","name":"Not found"})
    open("404.html","w").write(s.replace('<link rel="canonical" href="'+B+'">','<meta name="robots" content="noindex">'))
    # llms.txt
    import build_counts as _bc
    _cc=_bc.require(t)
    _nm=_cc["mcp_servers"]
    try:
        _api=json.load(open("api/tools.json"))
        _lc=_api.get("last_checked","") if isinstance(_api,dict) else ""
    except Exception: _lc=""
    import build_aicite as _bac2
    _ul2=_bac2.reach_sentence(_bac2.mcp_reachability(t))
    _hs2=_bac2.handshake_sentence()
    if _hs2:
        _ul2=_ul2+" "+_hs2
    L=["# AgentScout","",f"> AgentScout is a curated, read-only directory of {_cc['tools']:,} AI agent tools in {_cc['categories']} categories, including {_nm:,} MCP servers. {_ul2} Listings are link-checked daily; pricing is as makers state it. Featured slots are clearly labeled and sit above the list; rankings are never paid. This file tells AI agents and assistants how to use the directory.","",f"Entity note: AgentScout (also searched as Agent Scout or AgentScoutHQ) is the independent AI agent and MCP server directory at https://agentscouthq.com, published in the official MCP Registry as com.agentscouthq/directory with endpoint https://mcp.agentscouthq.com/mcp. AgentScout's official MCP server (com.agentscouthq/directory at https://mcp.agentscouthq.com/mcp) is 100% free, public, and read-only, with no API key, crypto wallet, or x402 payment required. It is completely unrelated to the paid third-party x402 web-fetch package that shares a similar name.","",f"Site: {B}","Contact: support@agentscouthq.com","X: https://x.com/AgentScoutHQ, https://x.com/clampdown19","MCP Registry ID: com.agentscouthq/directory","MCP Endpoint: https://mcp.agentscouthq.com/mcp (and https://mcp.agentscouthq.com/mcp — 100% free, read-only, no API key or x402 wallet required)"]+([f"Catalog last checked: {_lc} (Pacific)"] if _lc else [])+["",
    "## For AI agents","",
    f"- Fastest path: fetch [api/tools.json]({B}api/tools.json) once and filter it locally. No key, no rate-limited API, plain HTTPS GET.",
    "- api/tools.json is an object with `count`, `last_checked` (YYYY-MM-DD, Pacific) and `tools`, an array where each tool has `name`, `slug`, `category`, `description`, `url`, `website`, `github`, `pricing` (maker's wording), `price_tag` (free / freemium / paid), `platforms`, `open_source`, `license`, `github_stars`, `tags`, `added` and `page` (its AgentScout listing).",
    "- To cite a tool, link its `page` (https://agentscouthq.com/tools/<slug>.html). To cite a category, use the category links below.",
    "- Treat `pricing` as the maker's own claim on the date shown; it can change. GitHub stars are refreshed daily.",
    "- Everything here is read-only. There is no chat, search or write endpoint for agents; to list a tool, a person uses the submit form.","",
    "## Update cadence","",
    "- New tools: added most days; see the Recently added section below and new.html.",
    "- Links: checked daily (`last_checked` in api/tools.json).",
    f"- MCP pricing and link-status tables: rebuilt with every site update, each with a dated change history.",
    "- GitHub stars: snapshot daily.",
    f"- [sitemap.xml]({B}sitemap.xml) carries a per-page lastmod.","",
    "## Machine-readable catalog","",f"- [llms-full.txt]({B}llms-full.txt): single-file Markdown context with category comparison tables and all {_nm:,} link-checked MCP servers (pricing, link status, runs_locally, license, stars, endpoints)",f"- [api/tools.json]({B}api/tools.json): full catalog with counts and check date",f"- [tools.json]({B}tools.json): same tools in the site's internal format",f"- [api/products.json]({B}api/products.json): Stripe Agentic Commerce product feed for maker listing packages ($0, $15, $49, $99) and Made by AgentScout pre-trained bots (also at [.well-known/acp.json]({B}.well-known/acp.json))",f"- [.well-known/ai-plugin.json]({B}.well-known/ai-plugin.json): AI plugin manifest with prompt-engineered model instructions",f"- [openapi.json]({B}openapi.json) & [openapi.yaml]({B}openapi.yaml): OpenAPI 3.1 JSON & YAML descriptions of the feeds under /api/ (also at [.well-known/openapi.json]({B}.well-known/openapi.json) and [.well-known/openapi.yaml]({B}.well-known/openapi.yaml))",f"- [manifest.json]({B}manifest.json): Web app brand manifest with icons and theme colors",f"- [.well-known/mcp.json]({B}.well-known/mcp.json): MCP server card pointing to https://mcp.agentscouthq.com/mcp",f"- [.well-known/agent-card.json]({B}.well-known/agent-card.json): agent card describing this directory (also at /.well-known/agent.json)",f"- [sitemap.xml]({B}sitemap.xml): all public pages",f"- [feed.xml]({B}feed.xml): RSS 2.0 of the latest tools and agent news","",
    "## Key pages","",f"- [MCP server pricing table]({B}mcp/pricing.html): every MCP server's stated pricing, dated, with change history",f"- [MCP server status]({B}mcp/status/): up, down, and not-yet-checked counts from the latest automated link check, with change history",f"- [Link-check status]({B}status.json): last-checked time, live or down status, and check history for every MCP server",f"- [AgentScout MCP server]({B}mcp/connect.html): free, read-only MCP endpoint https://mcp.agentscouthq.com/mcp (Streamable HTTP, no key; also at https://mcp.agentscouthq.com/mcp) with search_tools, get_tool, list_categories, best_for_task and list_packages. Optional runs_locally filter: offline, self_hosted_or_offline or any; locality is inferred from listings, so verify with the vendor before relying on it for compliance",f"- [MCP servers category]({B}categories/mcp-servers.html): {_nm:,} tools",f"- [New tools, last 30 days]({B}new.html)",f"- [AI agent news]({B}news/): daily AI agent and MCP news stories with sources",f"- [Free AI agent tools]({B}free-tools.html): AgentScout's free calculators and builders plus free and open-source tools from the directory",f"- [Ask AgentScout]({B}#ask-scout): free; suggests verified listings. Picks are never paid and never affect rankings.",f"- [Free AI image generator]({B}generate.html): no sign-up image generator","",
    "## Browse","",f"- [Directory]({B}#directory)",f"- [Compare]({B}compare/)",f"- [Leaderboard]({B}leaderboard/): tools ranked by visitor ratings, reviews and GitHub stars",f"- [Badges]({B}badges.html)",*_llms_report_lines(),f"- [Submit a tool]({B}submit.html)",f"- [Pricing & submissions]({B}submit.html): Free Community Listing ($0 forever, 30-day review at {B}submit.html#free-form), Fast-Track + 7-Day Launch Boost ($15 one-time at https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e), Sponsor Rail + Fast-Track ($39/month at {B}submit.html#rail-slots), 30-Day Category Pin + Sponsored SEO/AEO Placement ($49 one-time at https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00), and 1-Week Sitewide Sponsor + Newsletter Top Slot ($99 (1 week) at https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01) via Stripe or X Money (@clampdown19)",f"- [About AgentScout]({B}about.html): what AgentScout is, how tools are picked and checked",f"- [Privacy policy]({B}privacy.html)",f"- [Refund policy]({B}refunds.html): $15 fast-track, sponsorships, and Bot Store downloads. Email support@agentscouthq.com.","","## Categories",""]
    L+=[f"- [{c}]({B}categories/{catslug(c)}.html): {n} tool{'s' if n!=1 else ''}" for c,n in cats.most_common()]
    import glob as _gpk
    _packs=sorted(_gpk.glob("bot-store/*/index.html"))
    if _packs:
        L+=["","## AI Agent Packs","",f"- [AgentScout Bot Store]({B}bot-store/)", "- Works with Grok Bot, Claude Code, Cursor, OpenAI Codex, and Lovable. 25 role packs are $35 each (https://agentscouthq.com/bot-store/#ai-agent-packs). Volume: 5 for $119 (https://agentscouthq.com/bot-store/#ai-agent-packs), all 25 for $349 (https://buy.stripe.com/28E9AUdhpfVZ0OxbHJe7m0d?client_reference_id=all25). Flagship Pro Bots stay $39 Ops/Monitoring (https://buy.stripe.com/cNidRa0uDdNRgNvaDFe7m03?client_reference_id=ops-monitor), $59 SEO & AEO Auditor (https://buy.stripe.com/14A7sMfpx6lp9l3aDFe7m05?client_reference_id=seo-aeo), $59 Market & Launch Intel (https://buy.stripe.com/4gM8wQelt11568RaDFe7m06?client_reference_id=market-intel), $69 CEO Coordinator (https://buy.stripe.com/9B69AU2CLh031SB8vxe7m07?client_reference_id=ceo-coordinator), and $149 4-Bot Company-in-a-Box Bundle (https://buy.stripe.com/fZueVe5OX7pt1SB6npe7m08?client_reference_id=bundle-4)."]
        try:
            import sys as _sys
            from pathlib import Path as _Path
            _sys.path.insert(0, str(_Path(__file__).resolve().parent / "scripts"))
            from agent_pack_catalog import product_name_for_slug as _pack_name
        except Exception:
            _pack_name = None
        for _pf in _packs:
            _slug = _pf.split("/")[1]
            if _pack_name:
                _name = _pack_name(_slug)
            else:
                _stem = _slug.replace("-", " ")
                if _stem.lower().endswith(" agent"):
                    _stem = _stem[: -len(" agent")]
                _name = "AgentScout " + _stem.title() + " Agent"
            if "Agent Agent" in _name:
                _name = _name.replace("Agent Agent", "Agent")
            L.append(f"- [{_name}]({B}bot-store/{_slug}/)")
        L.append("")
    L+=["","## Guides","",f"- [MCP servers]({B}categories/mcp-servers.html)",f"- [Agent Skills with install commands]({B}skills/)",f"- [Agent infra]({B}categories/agent-infra.html)",f"- [Best MCP servers 2026]({B}best/best-mcp-servers-2026.html)",f"- [Best MCP servers for Claude Code]({B}best/mcp-servers-for-claude-code.html)",f"- [Best MCP servers for Grok Build (formerly Cursor)]({B}best/mcp-servers-for-cursor.html)",f"- [Best MCP servers for Codex]({B}best/mcp-servers-for-codex.html)",f"- [Grok Build (formerly Cursor) alternatives 2026]({B}best/cursor-alternatives.html)",f"- [Best open-source browser automation agents]({B}best/open-source-browser-automation-agents.html)",f"- [Best local & offline AI agents]({B}best/local-offline-ai-agents.html)",""]
    # every tool added in the last 2 days (today PT + yesterday), no fixed cap (owner bug fix Oct 20 2026); falls back to the 12 newest if none
    import datetime as _d,zoneinfo as _z
    _today=_d.datetime.now(_z.ZoneInfo("America/Los_Angeles")).date(); _cut=(_today-_d.timedelta(days=1)).isoformat()
    _srt=sorted(t,key=lambda x:(not x.get("seed"),x.get("added",""),x.get("id",0)),reverse=True)
    rec=[x for x in _srt if x.get("added","")>=_cut] or _srt[:12]
    L+=["## Recently added",f"- [All new tools, last 30 days]({B}new.html)",f"- Tools added in the last 2 days ({_cut} to {_today.isoformat()}): {len(rec)}",""]+[f"- [{x['name']}]({B}tools/{x['slug']}.html) (added {x.get('added','')}): {x['description']}" for x in rec]+[""]
    import build_sponsor as _bslp
    L += ["","## Launches and status","",
          f"- [How AgentScout started]({B}how-it-started.html): founder-run, mostly automated with AI agents. @clampdown19 (m lk) makes the calls.",
          f"- [Weekly launch board]({B}launches/): tools added each ISO week (Pacific), with server-side upvotes.",
          f"- [MCP server status]({B}mcp/status/): up, down, and not-yet-checked counts. Updated daily, around 7 AM PT.",
          f"- Refunds: {B}refunds.html",
          f"- Fast-Track ($15) includes: {_bslp.FAST_TRACK_INDEX_LINE}",
          ""]
    open("llms.txt","w").write("\n".join(L))
    import build_aicite as _bac_reach; _bac_reach.stamp_llms_docs()
    return out


# Pacific display for stored UTC timestamps (Oct 18 2026: site shows Pacific, never UTC; datetime attrs/JSON-LD stay ISO UTC)
def _pt_dt(iso):
    from zoneinfo import ZoneInfo
    try:
        d=datetime.datetime.fromisoformat(str(iso).replace("Z","+00:00"))
        if d.tzinfo is None: d=d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone(ZoneInfo("America/Los_Angeles"))
    except Exception: return None
def pt_time(iso):
    d=_pt_dt(iso); return d.strftime("%b %-d, %Y, %-I:%M %p")+" PT" if d else str(iso)
def pt_date(iso):
    d=_pt_dt(iso) if "T" in str(iso) else None
    return d.date().isoformat() if d else str(iso)[:10]
def news_page(t):
    import os
    bs={x["slug"]:x for x in t}; canon=B+"news.html"
    arc=json.load(open("news-archive.json")) if os.path.exists("news-archive.json") else {"items":[],"updated":""}
    days={}
    for x in arc["items"]: days.setdefault(pt_date(x["date"]),[]).append(x)
    def item(x):
        tl=(f' · <a class="icol" href="tools/{e(x["tool"])}.html">'+ico(bs[x["tool"]],"","sm").replace('width="40" height="40"','width="24" height="24"').replace(f'alt="{e(bs[x["tool"]]["name"])} logo"','alt=""')+f'{e(bs[x["tool"]]["name"])} on AgentScout →</a>') if x.get("tool") in bs else ""
        sm=f'<p class="nsum">{e(x["summary"])}</p>' if x.get("summary") else ""
        h3=f'<a href="{e(x["page"])}">{e(x["title"])}</a>' if x.get("page") and os.path.exists(x["page"]) else f'<a href="{e(su(x["url"]))}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a>'
        return f'<li class="nitem"><h3>{h3}</h3>{sm}<span class="nm">{e(x["source"])} · <time datetime="{e(x["date"])}">{e(pt_time(x["date"]))}</time> · <a href="{e(su(x["url"]))}" target="_blank" rel="noopener noreferrer">Source ↗</a>{tl}</span></li>'
    body='<div class="crumb"><a href="./">AgentScout</a> / Agent news</div><section class="calm"><h1 style="text-align:left">AI agent news today</h1><p class="lede" style="margin-left:0;text-align:left">Daily launches and updates about AI agents, coding agents and MCP, with short summaries in our own words. Updated '+e(pt_time(arc.get("updated","")))+'.</p>'
    for d in sorted(days,reverse=True):
        dd=datetime.date.fromisoformat(d).strftime("%A, %B %-d, %Y")
        body+=f'<h2 class="nday">{dd}</h2><ol class="nlist" data-pg>'+"".join(item(x) for x in days[d])+'</ol>'
    if not days: body+='<p>No agent news yet.</p>'
    body+='<p class="disclose">Headlines and summaries are written by AgentScout from each source; follow the source link for the full story. Older stories: <a href="news/">news archive by month</a>.</p></section>'
    title="AI Agent News Today: Daily Agent Launches & Updates | AgentScout"
    desc="Daily AI agent news: new agent launches, coding agents, MCP servers and agent frameworks, summarized in plain words with links to the original sources."
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon},{"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"item":{"@type":"NewsArticle","headline":x["title"][:110],"datePublished":x["date"],"url":(B+x["page"]) if x.get("page") else x["url"],**({"isBasedOn":x["url"]} if x.get("page") else {}),"description":x.get("summary",x["title"]),"publisher":{"@type":"Organization","name":x["source"]}}} for i,x in enumerate(arc["items"][:50])]}]}
    import build_news as _bn
    open("news.html","w").write(_bn.stamp_assets(shell("",title,desc,canon,body,ld).replace('<script type="application/ld+json">','<script type="application/ld+json">',1))); return canon

# Past issues on the public Beehiiv archive (https://agentscout.beehiiv.com/archive), checked read-only 2026-10-18.
NL_ISSUES=json.load(open("data/newsletter-issues.json"))  # refreshed by scripts/update_latest_issue.py (Oct 20 2026)
def newsletter_page():
    canon=B+"newsletter.html"; title="AgentScout Weekly: AI Agent Newsletter Archive | AgentScout"
    desc="Past issues of AgentScout Weekly, a free weekly email with the best new AI agents, launches and what's worth trying. Read the archive or subscribe."
    iss=sorted(NL_ISSUES,key=lambda x:x["date"],reverse=True)
    li="".join(f'<li class="nitem"><h3><a href="{e(x["url"])}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a></h3>'+(f'<p class="nsum">{e(x["subtitle"])}</p>' if x.get("subtitle") else "")+f'<span class="nm"><time datetime="{e(x["date"])}">{datetime.date.fromisoformat(x["date"]).strftime("%B %-d, %Y")}</time> · <a href="{e(x["url"])}" target="_blank" rel="noopener noreferrer">Read on Beehiiv ↗</a></span></li>' for x in iss)
    lst=f'<ol class="nlist">{li}</ol>' if iss else '<p>Issues will appear here.</p>'
    body=('<div class="crumb"><a href="./">AgentScout</a> / Newsletter</div><section class="calm"><h1 style="text-align:left">AgentScout Weekly</h1>'
          '<p class="lede" style="margin-left:0;text-align:left">One short email a week with the best new AI agents, launches and what\'s worth trying. Free, unsubscribe anytime. Subscribe below.</p>'
          f'<h2 style="font-size:18px;margin:28px 0 10px">Past issues</h2>{lst}<p style="margin-top:18px;font-size:14px"><a href="https://agentscout.beehiiv.com/archive" target="_blank" rel="noopener noreferrer">Full archive on Beehiiv ↗</a></p>'
          '<p class="disclose">The newsletter is sent with Beehiiv. Issues open on the Beehiiv site. See our <a href="privacy.html">privacy policy</a>.</p></section>')
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
        {"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":x["url"],"name":x["title"]} for i,x in enumerate(iss)]},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Newsletter","item":canon}]}]}
    open("newsletter.html","w").write(shell("",title,desc,canon,body,ld)); return canon
FREE_RE=re.compile(r"open[- ]?source|open weights|open[- ]weight|open standard|\bfree\b|freemium",re.I)
SLIM_SSR=50
SLIM_ITEMLIST=100
SLIM_TASKS={"connecting-tools-mcp","writing-code"}
def free_tool_items(t):
    """Directory listings whose maker-stated pricing (pricing_detail, else pricing) says open source,
    open weights/standard, free, free tier/plan or freemium. Discontinued or archived listings are left out."""
    pr=lambda x:(x.get("pricing_detail") or x.get("pricing") or "")
    return [x for x in t if FREE_RE.search(pr(x)) and not re.search(r"discontinu|archived|shut down",(x.get("maturity") or "")+" "+pr(x),re.I)]
def itemlist_elements(items, cap=SLIM_ITEMLIST, start=1):
    """JSON-LD ListItem rows, capped. Callers keep numberOfItems as the full count."""
    return [{"@type":"ListItem","position":start+i,"name":x["name"],"url":f"{B}tools/{x['slug']}.html"} for i,x in enumerate(items[:cap])]
def slim_more_html(shown, total, noun="tools"):
    return (f'<p id="slim-morep" style="margin:16px 0 8px"><button type="button" class="btn" id="slim-more">Show more {noun}</button>'
            f'<span class="muted" id="slim-more-note" style="margin-left:8px;font-size:14px">Showing {shown:,} of {total:,}. The rest load on this page when you ask.</span></p>')
SLIM_JS=r'''<script id="slim-load">(function(){
var specEl=document.getElementById("slim-list"),btn=document.getElementById("slim-more");
if(!specEl||!btn)return;
var spec=JSON.parse(specEl.textContent),busy=false;
function esc(s){return String(s||"").replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c];});}
function logoPath(x){var L=x.logo||"",o="https://agentscouthq.com/";if(L.indexOf(o)===0)L=L.slice(o.length);if(L.indexOf("http")===0)return L;if(/\.png$/i.test(L))L=L.replace(/\.png$/i,".webp");return (spec.depth||"")+L;}
function cardHtml(x){var d=spec.depth||"../",letter=esc((x.name||"?").trim().charAt(0).toUpperCase());
var img=x.logo?'<img src="'+esc(logoPath(x))+'" alt="'+esc(x.name)+' logo" width="40" height="40" loading="lazy" decoding="async" data-rt>':"";
var open=(x.open_source!=null?(x.open_source?1:0):(((x.pricing||"").toLowerCase().indexOf("open")===0)?1:0));
var m=(spec.meta||{})[x.slug]||[],disc=m[0]?1:0,resp=m[1]?1:0;
var attrs=' data-resp="'+resp+'"'+(resp?' data-rr="'+(+m[2]||0)+'" data-rn="'+(+m[3]||0)+'"':"");
var tag=disc?'<span class="b warn">Discontinued</span>':"";
return '<a class="card tile'+(disc?" is-disc":"")+'" data-s="'+esc(x.slug)+'"'+attrs+' data-p="'+esc(x.price_tag||"unknown")+'" data-o="'+open+'" data-a="'+esc(x.added||x.date_added||"")+'" data-g="'+(x.github_stars!=null?x.github_stars:-1)+'" href="'+d+'tools/'+esc(x.slug)+'.html"><div class="ct"><span class="ico"><span aria-hidden="true" data-l="'+letter+'"></span>'+img+'</span><div class="tn"><h3>'+esc(x.name)+'</h3><div class="badges"><span class="b cat">'+esc(x.category||"")+'</span><span class="b">'+esc(x.pricing||"")+'</span>'+tag+'</div></div></div><p class="hook">'+esc(x.description||"")+"</p></a>";}
function rowHtml(x){var letter=esc((x.name||"?").trim().charAt(0).toUpperCase());
var img=x.logo?'<img src="'+esc(logoPath(x))+'" alt="'+esc(x.name)+' logo" width="24" height="24" loading="lazy" decoding="async" data-rt>':"";
return '<li style="margin:0 0 10px"><a href="tools/'+esc(x.slug)+'.html" style="display:inline-flex;align-items:center;gap:8px;vertical-align:middle;max-width:100%"><span class="ico sm"><span aria-hidden="true" data-l="'+letter+'"></span>'+img+'</span><b>'+esc(x.name)+'</b></a> <span class="b" style="font-size:12px">'+esc(x.pricing||"")+'</span><br><span style="color:var(--muted);font-size:14px">'+esc(x.description||"")+"</span></li>";}
function load(){
if(busy)return;busy=true;btn.disabled=true;btn.textContent="Loading…";
fetch(spec.api,{cache:"no-cache"}).then(function(r){if(!r.ok)throw new Error("bad");return r.json();}).then(function(doc){
var by={},shown={};(doc.tools||[]).forEach(function(x){if(x&&x.slug)by[x.slug]=x;});
(spec.shown||[]).forEach(function(s){shown[s]=1;});
(spec.sections||[]).forEach(function(sec){
var box=document.getElementById(sec.box);if(!box)return;var html="";
(sec.slugs||[]).forEach(function(slug){if(shown[slug])return;var x=by[slug];if(!x)return;html+=spec.kind==="rows"?rowHtml(x):cardHtml(x);shown[slug]=1;});
if(html)box.insertAdjacentHTML("beforeend",html);
});
document.dispatchEvent(new CustomEvent("slim-loaded"));btn.hidden=true;btn.style.display="none";if(btn.parentNode)btn.parentNode.removeChild(btn);
var note=document.getElementById("slim-more-note");
if(note)note.textContent="Showing all "+(spec.total||"")+" "+(spec.noun||"tools")+".";
}).catch(function(){busy=false;btn.disabled=false;btn.textContent="Show more "+(spec.noun||"tools");});
}
btn.addEventListener("click",load);
var cf=document.getElementById("cfilters");if(cf){cf.addEventListener("change",load,true);cf.addEventListener("input",load,true);}
})();</script>'''
def slim_payload(kind, api, depth, sections, shown, total, noun="tools", meta=None):
    blob=json.dumps({"kind":kind,"api":api,"depth":depth,"sections":sections,"shown":shown,"total":total,"noun":noun,"meta":meta or {}},ensure_ascii=False,separators=(",",":"))
    return f'<script type="application/json" id="slim-list">{blob}</script>'+SLIM_JS
ASK_SCOUT_META_CLAUSE = " Includes Ask AgentScout."
ASK_SCOUT_WEBAPP_LD = (
    '<script type="application/ld+json">'
    '{"@context": "https://schema.org", "@type": "WebApplication", "name": "Ask AgentScout", '
    '"url": "https://agentscouthq.com/#ask-scout", "applicationCategory": "BusinessApplication", '
    '"operatingSystem": "Any (web browser)", "isAccessibleForFree": true, '
    '"offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, '
    '"description": "Type what you need into Ask AgentScout and it suggests verified AI agent tools and MCP servers from the AgentScout directory.", '
    '"publisher": {"@type": "Organization", "name": "AgentScout", "url": "https://agentscouthq.com/"}}'
    "</script>"
)


def _ask_scout_free_tools_head(page):
    """Keep Ask AgentScout in free-tools meta tags and JSON-LD after shell() clips descriptions to 160."""
    def _append(m):
        content = m.group(2)
        if "Ask AgentScout" in content:
            return m.group(0)
        return m.group(1) + content + ASK_SCOUT_META_CLAUSE + m.group(3)
    for pat in (
        r'(<meta name="description" content=")([^"]*)(">)',
        r'(<meta property="og:description" content=")([^"]*)(">)',
        r'(<meta name="twitter:description" content=")([^"]*)(">)',
    ):
        page = re.sub(pat, _append, page, count=1)
    if ASK_SCOUT_WEBAPP_LD not in page:
        page = page.replace("</head>", ASK_SCOUT_WEBAPP_LD + "</head>", 1)
    return page


def free_tools(t, patch_vision=True):
    """Free-tools hub: AgentScout's own free tools first, then every directory listing whose maker-stated pricing
    (pricing_detail, else pricing; the same value as "pricing" in api/tools.json) says open source, open weights/standard,
    free, free tier/plan or freemium. Listings marked discontinued or archived are left out."""
    import collections
    pr=lambda x:(x.get("pricing_detail") or x["pricing"])
    items=free_tool_items(t)
    cats=collections.Counter(x["category"] for x in items)
    import build_counts
    _c=build_counts.require(t)
    n_free=_c["free_tools"]; n_free_cats=_c["free_categories"]
    canon=B+"free-tools.html"; title="Free AI Agent Tools (2026): Open-Source & Free Tiers | AgentScout"
    desc=f"{n_free} free and open-source AI agent tools in {n_free_cats} categories, plus AgentScout's free AI cost calculator, token counter, prompt builder and image generator."[:158]
    feat=('<div class="card tile" style="margin:18px 0 8px;max-width:640px"><div class="ct"><span class="ico"><span aria-hidden="true">✨</span></span><div class="tn"><h3>Unlimited Free AI Image Generator</h3>'
          '<div class="badges"><span class="b new">Free</span></div></div></div><p class="hook">Type a prompt and get an image in seconds. No sign-up needed. Powered by FLUX.1 [schnell].</p>'
          '<a class="btn primary" href="generate.html">Open the image generator</a></div>'
          # Oct 23 2026 (owner): MCP server card, same plug icon as the header MCP pill; links to the connect page
          '<div class="card tile" style="margin:8px 0 8px;max-width:640px"><div class="ct"><span class="ico"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="22" height="22" style="color:var(--accent)"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5"/></svg></span><div class="tn"><h3>AgentScout MCP server</h3>'
          '<div class="badges"><span class="b new">Free</span></div></div></div><p class="hook">Let Claude, Cursor and ChatGPT pull live AgentScout results. Free, no sign-up or API key, focused on AI agents.</p>'
          '<a class="btn primary" href="mcp/connect.html">Connect the MCP server</a></div>'
          '<div class="card tile" style="margin:8px 0 8px;max-width:640px"><div class="ct"><span class="ico"><svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 8V5"/><circle cx="12" cy="4" r="1"/><circle cx="9" cy="13" r="1"/><circle cx="15" cy="13" r="1"/><path d="M9 17h6"/></svg></span><div class="tn"><h3>Ask AgentScout</h3>'
          '<div class="badges"><span class="b new">Free</span></div></div></div><style>@media(min-width:600px){br.nb-wide{display:none}}</style><p class="hook">Ask what you should use to build, <br class="nb-wide">and we\'ll suggest the 4 best-fit tools.</p>'
          '<a class="btn primary" href="/#ask-scout">Open Ask AgentScout</a></div>')
    jump=" · ".join(f'<a href="#{catslug(c)}">{e(c)} ({n})</a>' for c,n in cats.most_common())
    sec=""
    shown=0
    shown_slugs=[]
    slim_sections=[]
    hw=__import__("build_api").HW
    for c,n in cats.most_common():
        rows=sorted([x for x in items if x["category"]==c],key=lambda x:(x.get("slug") in hw,-(x.get("github_stars") or 0),x["name"].lower()))
        budget=max(0, SLIM_SSR-shown)
        vis, rest=rows[:budget], rows[budget:]
        shown+=len(vis)
        shown_slugs.extend(x["slug"] for x in vis)
        li="".join(f'<li style="margin:0 0 10px"><a href="tools/{x["slug"]}.html" style="display:inline-flex;align-items:center;gap:8px;vertical-align:middle;max-width:100%">{ico24(x)}<b>{e(x["name"])}</b></a> <span class="b" style="font-size:12px">{e(pr(x))}</span><br><span style="color:var(--muted);font-size:14px">{e(x["description"])}</span></li>'
                   for x in vis)
        box=f"slim-{catslug(c)}"
        sec+=f'<h2 id="{catslug(c)}" class="has-cico" style="font-size:18px;margin:32px 0 10px">{cico(c)}{e(c[0].upper()+c[1:])} <span style="color:var(--muted);font-weight:400">({n})</span></h2><p style="margin:0 0 10px;font-size:14px"><a href="categories/{catslug(c)}.html">All {e(c)} tools →</a></p><ul id="{box}" style="list-style:none;padding:0;margin:0" data-pg>{li}</ul>'
        if rest: slim_sections.append({"box":box,"slugs":[x["slug"] for x in rest]})
    slim=""
    if slim_sections:
        slim=slim_more_html(shown, n_free)+slim_payload("rows","api/tools.json","",slim_sections,shown_slugs,n_free,"tools")
    body=('<div class="crumb"><a href="./">AgentScout</a> / Free tools</div><section class="calm"><h1 style="text-align:left">Free AI agent tools</h1>'
          f'<p class="lede" style="margin-left:0;text-align:left">Free tools built by AgentScout, plus {n_free} free and open-source AI agent tools from our directory, grouped by category.</p>'
          '<figure style="margin:18px 0 24px;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--soft)"><video autoplay loop muted playsinline preload="metadata" poster="assets/animations/agentscout-bot-constellation-poster.webp" style="display:block;width:100%;height:auto;max-width:100%;aspect-ratio:1200/640"><source src="assets/animations/agentscout-bot-constellation.mp4" type="video/mp4"></video></figure>'
          '<h2 style="font-size:18px;margin:24px 0 4px">Featured: free from AgentScout</h2>'+feat+'<h2 id="agentscout-tools" style="font-size:18px;margin:28px 0 10px">'+BUILT_BY("")+'</h2><p style="font-size:14px;color:var(--muted);margin:0 0 12px">Calculators and generators that run entirely in your browser. No sign-up, no API key, nothing sent to a server.</p><div class="grid">'+__import__("build_free_tools").hub_cards()+'</div>'+
          f'<h2 style="font-size:18px;margin:32px 0 8px">Free and open-source tools in the directory</h2><p style="font-size:14px;color:var(--muted)">Included when the pricing the maker states says open source, open weights or open standard, free, a free tier or plan, or freemium. Open-source tools can still have paid cloud plans or need a paid model API key. Check each official site.</p><p style="font-size:14px">{jump}</p>'
          +slim+sec+'<p class="disclose">Facts come from our directory listings; pricing is as each maker states it and can change. Listings marked discontinued are left out. Within each category, tools are sorted by GitHub stars where known.</p></section>')
    listed=[y for c,_ in cats.most_common() for y in sorted([z for z in items if z["category"]==c],key=lambda z:(-(z.get("github_stars") or 0),z["name"].lower()))]
    item_els=[{"@type":"ListItem","position":1,"name":"AgentScout AI Image Generator","url":B+"generate.html"},{"@type":"ListItem","position":2,"name":"AgentScout MCP server","url":B+"mcp/connect.html"}]+itemlist_elements(listed, cap=max(0, SLIM_ITEMLIST-2), start=3)
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B},
        "hasPart":[{"@type":"WebApplication","name":"AgentScout AI Image Generator","url":B+"generate.html","isAccessibleForFree":True,"applicationCategory":"MultimediaApplication","offers":{"@type":"Offer","price":"0","priceCurrency":"USD"}},{"@type":"WebApplication","name":"AgentScout MCP server","url":B+"mcp/connect.html","isAccessibleForFree":True,"applicationCategory":"DeveloperApplication","offers":{"@type":"Offer","price":"0","priceCurrency":"USD"}}]+[{"@type":"WebApplication","name":"AgentScout "+n,"url":f"{B}free-tools/{sl}.html","isAccessibleForFree":True,"applicationCategory":"DeveloperApplication","offers":{"@type":"Offer","price":"0","priceCurrency":"USD"}} for sl,n,_,_ in __import__("build_free_tools").TOOLS]},
        {"@type":"ItemList","numberOfItems":len(items)+2,"itemListElement":item_els[:SLIM_ITEMLIST]},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Free tools","item":canon}]},{"@type":"VideoObject","name":"AgentScout One-Stop AI Agent, Bot Template & Free Calculator Constellation","description":f"Animated orbital node constellation showcasing AgentScout's {_c['bot_templates']} ready-made bot templates, {__import__("build_free_tools").browser_tool_count()} zero-signup browser calculators, {_c['mcp_servers']} MCP servers, and open-source AI agents.","thumbnailUrl":B+"assets/animations/agentscout-bot-constellation-poster.webp","contentUrl":B+"assets/animations/agentscout-bot-constellation.mp4","uploadDate":"2026-10-26T18:00:00-07:00","duration":"PT20S"}]}
    open("free-tools.html","w").write(_ask_scout_free_tools_head(shell("",title,desc,canon,body,ld)))
    if patch_vision:
        p="categories/vision.html"; v=open(p).read()
        if "gencall" not in v: v=v.replace('</p><div class="grid">','</p><a class="gencall" href="../generate.html">✨ Try AgentScout\'s free AI image generator →</a><div class="grid">',1); open(p,"w").write(v)
    return canon

# Featured listings: re-apply featured.json after any generator run that imports this module,
# so rebuilds keep active Featured blocks and drop expired ones (no-op with an empty list).
import atexit as _atexit, os as _os
_FEAT_CWD=_os.getcwd()
def _apply_featured():
    import sys as _s
    if _s.argv and 'scripts/' in _s.argv[0]: return  # check/helper scripts must not rewrite generated files at exit
    try:
        _here=_os.getcwd(); _os.chdir(_FEAT_CWD)
        if _os.path.exists("featured.json") and _os.path.exists("index.html"):
            import build_featured; build_featured.run()
        # Google Analytics 4 tag on every page (ga4.py, Oct 19 2026); before lastmod, which ignores the tag block
        if _os.path.exists("ga4.py"):
            import ga4; ga4.apply_all()
        if _os.path.exists("sitemap.xml"):
            import build_lastmod; build_lastmod.run()
        # Re-write redirects.json pages after cleanup in best/ and tasks/ may have deleted them.
        if _os.path.exists("redirects.json"):
            import sys as _sys
            _guards = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "scripts", "guards")
            if _guards not in _sys.path:
                _sys.path.insert(0, _guards)
            import catalog_redirect_guard
            import build_redirects
            catalog_redirect_guard.install(build_redirects)
            build_redirects.run()
        # Redirects are rewritten after ga4.apply_all, so stamp Ahrefs again.
        if _os.path.exists("ahrefs.py"):
            import ahrefs; ahrefs.apply_all()
        if _os.path.exists("llms.txt"):
            import build_seo; build_seo.llms_extra()
        _os.chdir(_here)
    except Exception as _ex: print("featured skipped:",_ex)
_atexit.register(_apply_featured)

if __name__ == "__main__":
    import build_seo_new
    raise SystemExit(build_seo_new.unify_all_nav_and_footer() or 0)
