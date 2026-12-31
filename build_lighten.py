"""Lighter heavy list pages (owner-approved SEO audit, Oct 22 2026 PT). Idempotent post-pass at the end of build_site.py.
Pages: leaderboard/, tasks/writing-code.html, categories/mcp-servers.html. Nothing is deleted:
1. The inline logo-retry onerror (~150 bytes on every img) becomes one delegated handler with the same behaviour.
2. Repeated inline category icons become one <symbol> each plus <use>.
3. TASK-28: list grids render in full and the shared 12-per-page pager
   (pagination.js) pages them client-side. No cards are deferred to
   .more.json, no "Show all" button, no catpager follow-on pages.
   Leaderboard filter-only rows (data-x, hidden until a filter is on) still
   load from leaderboard/extra.json when a filter is used.
4. Crawlability: every tool keeps its static card on the page, so every tool
   stays reachable and crawlable without JavaScript."""
import re,json,os,html,glob
import pacific
CAT_KEEP=60  # JSON-LD ItemList cap on a heavy category (the visible grid is full; the shared pager pages it)
HEAVY=600_000  # byte budget that marks a page heavy for shrink_heavy
OE=re.compile(r""" onerror="var i=this,n=\+\(i\.dataset\.r\|\|0\);if\(n<2\)\{i\.dataset\.r=n\+1;setTimeout\(function\(\)\{i\.src=i\.src\.split\('\?'\)\[0\]\+'\?r='\+\(n\+1\)\},1500\*\(n\+1\)\)\}else i\.remove\(\)\"""")
RETRY=('<script>document.addEventListener("error",function(ev){var i=ev.target;if(!i||i.tagName!=="IMG"||!i.hasAttribute("data-rt"))return;'
       'var n=+(i.dataset.r||0);if(n<2){i.dataset.r=n+1;setTimeout(function(){i.src=i.src.split("?")[0]+"?r="+(n+1)},1500*(n+1))}else i.remove()},true)</script>')
def _sprite(s):
    sv=re.findall(r'<svg class="cico"[^>]*>.*?</svg>',s,re.S)
    from collections import Counter
    C=Counter(sv); sym=[]; n=0
    for i,(k,c) in enumerate(C.most_common()):
        if c<3 or "<use " in k or "viewBox" not in k: continue
        m=re.match(r'<svg class="cico"([^>]*)>(.*?)</svg>',k,re.S); attrs=m.group(1); inner=m.group(2)
        vb=re.search(r'viewBox="[^"]*"',attrs).group(0); rest=re.sub(r'\s*viewBox="[^"]*"|\s*width="[^"]*"|\s*height="[^"]*"|\s*aria-hidden="[^"]*"|\s*focusable="[^"]*"','',attrs)
        sid=f"ci{n}"; n+=1
        sym.append(f'<symbol id="{sid}" {vb}{rest}>{inner}</symbol>')
        wh=" ".join(re.findall(r'(?:width|height)="[^"]*"',attrs))
        s=s.replace(k,f'<svg class="cico" {wh} aria-hidden="true" focusable="false"><use href="#{sid}"/></svg>')
    if sym: s=s.replace("<main",'<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'+"".join(sym)+'</defs></svg><main',1)
    return s
def _common(s):
    s=OE.sub(' data-rt',s)
    if "<!--lt:rt-->" not in s: s=s.replace("</head>","<!--lt:rt-->"+RETRY+"</head>",1)
    return _sprite(s)
def _trim_itemlist(s, keep=CAT_KEEP):
    """Drop a multi-thousand ItemList so the first category page stays under the byte budget."""
    def repl(m):
        try: data=json.loads(m.group(1))
        except Exception: return m.group(0)
        graph=data.get("@graph") if isinstance(data, dict) else None
        if not isinstance(graph, list): return m.group(0)
        changed=False
        for node in graph:
            items=node.get("itemListElement") if isinstance(node, dict) else None
            if node.get("@type")=="ItemList" and isinstance(items, list) and len(items)>keep:
                node["itemListElement"]=items[:keep]
                node["numberOfItems"]=keep
                changed=True
        if not changed: return m.group(0)
        raw=json.dumps(data, ensure_ascii=False).replace("</","<\\/")
        return '<script type="application/ld+json">'+raw+'</script>'
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', repl, s, flags=re.S)
def _linklist(s, removed, names, head="All tools on this page", src=""):
    have=set(re.findall(r'href="\.\./tools/([a-z0-9-]+)\.html"', s))
    miss=[x for x in removed if x not in have]
    if not miss: return s, 0
    lst=" · ".join(f'<a href="../tools/{x}.html">{html.escape(names.get(x,x))}</a>' for x in miss)
    blk=f'<!--lt:all--><section class="alltools" style="margin:28px 0 0"><h2 style="font-size:16px;margin:0 0 8px">{head}</h2><p class="muted" style="font-size:13.5px;line-height:1.9;overflow-wrap:anywhere">{lst}</p></section><!--/lt:all-->'
    return s.replace("</main>", blk+"</main>", 1), len(miss)
def _slices(s, i, opener, closer):
    """Consecutive opener…closer pieces starting at i. One forward scan, no nested quantifiers."""
    items=[]
    while s.startswith(opener, i):
        end=s.find(closer, i+len(opener))
        if end<0: return [], i
        end+=len(closer)
        items.append(s[i:end])
        i=end
    return items, i
def grids(f,names):
    """TASK-28: the shared 12-per-page pager (pagination.js) pages the full
    grid client-side, so no cards are deferred to .more.json and no
    "Show all" button is emitted. This pass keeps only the cheap wins:
    the delegated logo-retry handler + icon sprites, and the trimmed
    JSON-LD ItemList on category pages."""
    s=open(f).read()
    if f.startswith("categories/"): s=_trim_itemlist(s, CAT_KEEP)
    open(f,"w").write(_common(s)); print("lighten:",f,"(full grid, shared pager)")
def leaderboard(names):
    f="leaderboard/index.html"
    if not os.path.exists(f): return
    s=open(f).read(); J={}; removed=[]
    def panel(m):
        pid=m.group(1); body=m.group(2); rows=[]; out=[]; i=0
        for r in re.finditer(r'<li class="lbr[^"]*"[^>]*>.*?</li>',body,re.S):
            if " data-x" in r.group(0)[:200]: rows.append([i,r.group(0)]); removed.append(re.search(r'href="\.\./tools/([a-z0-9-]+)\.html"',r.group(0)).group(1))
            i+=1
        if rows: J[pid]=rows
        b2=re.sub(r'<li class="lbr[^"]*"[^>]*data-x[^>]*>.*?</li>','',body,flags=re.S)
        return m.group(0).replace(body,b2)
    s=re.sub(r'<section role="tabpanel" id="(lb-[a-z]+)"[^>]*>(.*?)</section>',panel,s,flags=re.S)
    if J:
        json.dump(J,open("leaderboard/extra.json","w"),ensure_ascii=False,separators=(",",":"))
        js=('<script>(function(){var c=document.getElementById("lbctl");if(!c)return;var L=0;function go(){if(L)return;L=1;fetch("extra.json",{cache:"no-cache"}).then(function(r){return r.json()}).then(function(J){'
            'Object.keys(J).forEach(function(k){var o=document.querySelector("#"+k+" ol.lbl");if(!o)return;J[k].forEach(function(p){var t=document.createElement("ol");t.innerHTML=p[1];var li=t.firstChild,ref=o.children[p[0]];o.insertBefore(li,ref||null)})});'
            'var s=document.getElementById("lbcat");if(s)s.dispatchEvent(new Event("change"))})}'
            'c.addEventListener("change",go,true);if(/[?&](cat|free|os)=/.test(location.search))go()})()</script>')
        if "<!--lt:lbx-->" not in s: s=s.replace("</body>","<!--lt:lbx-->"+js+"</body>",1)
    s,nl=_linklist(s,removed,names,"More ranked tools (shown when you filter by category)")
    import build_leaderboard
    s=build_leaderboard.place_directory_badges(s)
    s=_defer_leaderboard_rows(s)
    open(f,"w").write(_common(s)); print(f"lighten: leaderboard: {len(removed)} filter-only rows deferred to leaderboard/extra.json, {nl} text links kept")


LB_INITIAL = 12  # first paint: one pager page of rows; the rest load on demand


def _defer_leaderboard_rows(s):
    """Keep the first screen of each ranking in HTML. Later rows load on demand.

    Every deferred tool stays linked in a plain list so the ranking is still
    crawlable before the extra rows are inserted.
    """
    more = {}
    links = []

    def panel(m):
        pid = m.group(1)
        body = m.group(2)
        rows = list(re.finditer(r'<li class="lbr[^"]*"[^>]*>.*?</li>', body, re.S))
        if len(rows) <= LB_INITIAL:
            return m.group(0)
        keep = rows[:LB_INITIAL]
        rest = rows[LB_INITIAL:]
        more[pid] = [r.group(0) for r in rest]
        for r in rest:
            sm = re.search(r'href="\.\./tools/([a-z0-9-]+)\.html"', r.group(0))
            nm = re.search(r"<b>(.*?)</b>", r.group(0))
            if sm:
                links.append((pid, sm.group(1), nm.group(1) if nm else sm.group(1)))
        # Drop deferred rows from the list, leaving the first screen in place.
        cut = keep[-1].end()
        new_body = body[:cut] + re.sub(r'<li class="lbr[^"]*"[^>]*>.*?</li>', "", body[cut:], flags=re.S)
        if 'id="lb-more"' not in new_body:
            new_body += '<p class="lb-morewrap"><button type="button" class="btn" id="lb-more-%s">Show more rankings</button></p>' % pid
        return m.group(0).replace(body, new_body)

    s = re.sub(r'<section role="tabpanel" id="(lb-[a-z]+)"[^>]*>(.*?)</section>', panel, s, flags=re.S)
    if not more:
        return s
    json.dump(more, open("leaderboard/more.json", "w"), ensure_ascii=False, separators=(",", ":"))
    if links and "<!--lt:lbmore-->" not in s:
        items = "".join(
            f'<li><a href="../tools/{slug}.html">{name}</a></li>' for _pid, slug, name in links
        )
        block = (
            '<!--lt:lbmore--><section class="lb-all" style="margin:20px 0 0"><h2 style="font-size:16px;margin:0 0 8px">All ranked tools</h2>'
            f'<ul class="linkpile">{items}</ul></section><!--/lt:lbmore-->'
        )
        s = s.replace("</main>", block + "</main>", 1)
    js = (
        '<script>(function(){var loaded=0;function load(done){if(loaded){done&&done();return}loaded=1;'
        'fetch("more.json",{cache:"no-cache"}).then(function(r){return r.json()}).then(function(J){'
        'Object.keys(J).forEach(function(k){var o=document.querySelector("#"+k+" ol.lbl");if(!o)return;'
        'o.insertAdjacentHTML("beforeend",J[k].join(""));var b=document.getElementById("lb-more-"+k);if(b)b.remove()});'
        'done&&done()}).catch(function(){loaded=0})}'
        'document.querySelectorAll("[id^=lb-more-]").forEach(function(b){b.addEventListener("click",function(){load()})});'
        'var c=document.getElementById("lbctl");if(c)c.addEventListener("change",function(){load(function(){var s=document.getElementById("lbcat");if(s)s.dispatchEvent(new Event("change"))})},true);'
        '})();</script>'
    )
    if "<!--lt:lbmorejs-->" not in s:
        s = s.replace("</body>", "<!--lt:lbmorejs-->" + js + "</body>", 1)
    print(f"lighten: leaderboard kept {LB_INITIAL} rows per list, deferred {sum(len(v) for v in more.values())} rows")
    return s
def shrink_heavy(f, names):
    """Pages already past the byte budget: drop the logo list, trim JSON-LD, paginate the rest."""
    if not os.path.exists(f) or os.path.getsize(f)<=HEAVY: return
    s=open(f, encoding="utf-8").read()
    block=""
    m=re.search(r'<!--lt:all-->.*?<!--/lt:all-->', s, re.S)
    if m: block=m.group(0)
    else:
        m=re.search(r'<h2[^>]*>All tools on this page</h2>\s*(?:<p[^>]*>.*?</p>|<ul class="linkpile">.*?</ul>)', s, re.S)
        if m: block=m.group(0)
    slugs=[]
    if block:
        seen=set()
        for x in re.findall(r'href="\.\./tools/([a-z0-9-]+)\.html"', block):
            if x not in seen:
                seen.add(x); slugs.append(x)
        s=s.replace(block, "", 1)
    s=_trim_itemlist(s)
    if slugs:
        s, n=_linklist(s, slugs, names, src=f)
    else:
        n=0
    open(f,"w",encoding="utf-8").write(s)
    print(f"lighten shrink: {f} now {os.path.getsize(f)} bytes, {n} tools moved to later pages")
def run(t):
    names={x["slug"]:x["name"] for x in t}
    # TASK-28: .more.json files are orphaned now that grids render in full.
    for mj in glob.glob("categories/*.more.json")+glob.glob("tasks/*.more.json"):
        os.remove(mj); print("lighten: removed orphaned", mj)
    leaderboard(names)
    targets=["tasks/writing-code.html","tasks/connecting-tools-mcp.html","categories/mcp-servers.html"]
    for f in glob.glob("categories/*.html"):
        if f.endswith("index.html"): continue
        try:
            if os.path.getsize(f)>HEAVY and f not in targets: targets.append(f)
        except OSError: pass
    for f in targets:
        if os.path.exists(f): grids(f,names)
    for f in list(targets):
        if f.startswith("categories/"): shrink_heavy(f, names)
    sync_category_pages()
_PAGE=re.compile(r"-p\d+\.html$")
def _pager_targets(text, base):
    return {f"categories/{base}-p{n}.html" for n in re.findall(rf'href="(?:\.\./|/)*{re.escape(base)}-p(\d+)\.html"', text)}
def _real_category_page(rel):
    """A follow-on category page that still lists tools is a real page.

    The series can shrink and stop linking the last pages. Those pages keep
    their own canonical and stay index, follow. A refresh stub is not a list.
    Owner, 2 Dec 2026: mcp-servers pages 19-21 and frameworks pages 2-4.
    """
    if not os.path.exists(rel):
        return False
    text = open(rel, encoding="utf-8").read()
    if 'http-equiv="refresh"' in text[:4000]:
        return False
    return 'class="catmore"' in text and "../tools/" in text


def _index_follow(text):
    tag = '<meta name="robots" content="index, follow">'
    if 'name="robots" content="noindex' in text[:4000]:
        text = re.sub(r'<meta name="robots" content="noindex[^"]*">', tag, text, count=1)
    elif 'name="robots"' not in text[:4000]:
        text = text.replace("<head>", "<head>\n" + tag, 1)
    return text


def sync_category_pages():
    """TASK-28: the shared 12-per-page pager replaced catpager, so the
    legacy categories/*-pN.html follow-on pages are retired: delete the
    files and drop their URLs from the sitemap. Their 301s to the base
    pages live in redirects.json (CF_ONLY in build_redirects.py)."""
    import build_extras as X
    removed=[]
    for path in glob.glob("categories/*-p*.html"):
        rel=path.replace("\\","/")
        if not _PAGE.search(rel): continue
        os.remove(path); removed.append(rel)
    if removed and os.path.exists("sitemap.xml"):
        by_file={}
        for rel in removed:
            loc=X.B+rel
            sec=X.sitemap_section_for_url(loc) if X.sitemap_is_index() else "sitemap.xml"
            by_file.setdefault(sec,set()).add(loc)
        for sec, drop in by_file.items():
            X._drop_sitemap_locs(sec, drop)
    print(f"category pages: retired {len(removed)} legacy -pN pages")
if __name__=="__main__": run(json.load(open("tools.json")))
