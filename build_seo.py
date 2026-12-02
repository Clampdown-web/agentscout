"""Technical SEO pass for the recently added page groups (tool pages, best-of, /s/, /for/, free tools, categories, homepage).
Idempotent post-processing, run at the end of build_site.py:
- shortens <title>/og:title over the cap (tool pages 65, other groups 60). Tool pages keep ' · AgentScout' when any branded candidate fits, trying shorter name forms before an unbranded title. Other groups still drop the brand, then the year.
- adds twitter:title / twitter:description / twitter:image mirrored from the Open Graph tags when missing,
- adds BreadcrumbList + ItemList JSON-LD to the best/, s/, for/ and categories/ hubs."""
import glob,re,json,html
B="https://agentscouthq.com/"
def _groups():
    return (sorted(glob.glob("tools/*.html"))+sorted(glob.glob("best/*.html"))+sorted(glob.glob("s/*.html"))+sorted(glob.glob("for/*.html"))+sorted(glob.glob("mcp/*.html"))
        +["free-tools.html"]+sorted(f for f in glob.glob("free-tools/*.html") if not f.endswith("index.html"))+sorted(glob.glob("categories/*.html"))+sorted(glob.glob("tasks/*.html"))+sorted(glob.glob("compare/*.html"))+sorted(glob.glob("guides/*.html"))+sorted(glob.glob("news/**/*.html",recursive=True))+["index.html"])
def _attr(s,pat):
    m=re.search(pat,s); return m.group(1) if m else None
def _settitle(s,new):
    v=html.escape(new,quote=True)
    s=re.sub(r"<title>.*?</title>",f"<title>{v}</title>",s,1,flags=re.S)
    s=re.sub(r'(<meta property="og:title" content=")[^"]*(")',lambda m:m.group(1)+v+m.group(2),s,1)
    s=re.sub(r'(<meta name="twitter:title" content=")[^"]*(")',lambda m:m.group(1)+v+m.group(2),s,1)
    return s
MAXT=65  # tool pages; Google shows about 60. Guide and category titles use 60 (see shorten).
BRAND=" · AgentScout"
def _generic(t):
    """Brand first, then the year, then both; keeps the meaning of the title."""
    a=re.sub(r" · AgentScout$| \| AgentScout$","",t); b=t.replace(" (2026)",""); c=a.replace(" (2026)","")
    return [a,b,c]
def _keeps_brand(t):
    return t.endswith(BRAND) or t.endswith(" | AgentScout")
def _name_forms(n):
    """Full listing name, then shorter forms (no parenthetical, then the part before a subtitle)."""
    forms=[]
    def add(x):
        x=re.sub(r"\s+"," ",str(x or "")).strip(" -–—:;")
        if x and x not in forms: forms.append(x)
    add(n)
    add(re.sub(r"\s*\([^)]*\)","",n))
    for sep in (" — "," – "," - ",": "):
        if sep in n: add(n.split(sep,1)[0])
    return forms
def _tool_cands(t,n):
    """Branded candidates first (shorter name forms included), then unbranded fallbacks."""
    branded=[]; plain=[]
    def add(cand, keep):
        cand=re.sub(r"\s+"," ",str(cand or "")).strip()
        if keep and cand.endswith(" | AgentScout"): cand=cand[:-len(" | AgentScout")].rstrip()+BRAND
        if not cand or cand==t: return
        bucket=branded if keep else plain
        if cand not in bucket: bucket.append(cand)
    for cand in _generic(t):
        add(cand, _keeps_brand(cand))
    if n:
        for name in _name_forms(n):
            for suf in (": pricing and alternatives",": alternatives",""):
                add(name+suf+BRAND, True)
        for name in _name_forms(n):
            for suf in (": pricing and alternatives",": alternatives"):
                add(name+suf, False)
    return branded, plain
def shorten(f,s,names,c):
    t=_attr(s,r"<title>(.*?)</title>"); 
    if not t: return s
    t=html.unescape(t.strip())
    limit=60 if not f.startswith("tools/") else MAXT
    if len(t)<=limit: return s
    cands=[]
    if f.startswith("tools/"):
        n=names.get(f[6:-5]) if f.endswith(".html") else None
        branded, plain=_tool_cands(t,n)
        # Never drop ' · AgentScout' when a branded candidate still fits the cap.
        for cand in branded:
            if len(cand)<=limit: c["title_shortened"]+=1; return _settitle(s,cand)
        cands=plain
    elif f.startswith("tasks/"):
        x=re.sub(r" \(\d+ tools\)","",t); cands=_generic(t)+[x]+_generic(x)
    elif f.startswith("best/") and f.endswith("-alternatives.html"):
        x=re.sub(r" ?: \d+ similar tools","",t); cands=_generic(t)+[x]+_generic(x)
    elif f.startswith("compare/"):
        x=re.sub(r": Which [^?]*\?"," compared (2026)",t); cands=_generic(t)+[x]+_generic(x)
    else:
        cands=_generic(t)
    for cand in cands:
        if cand!=t and len(cand)<=limit: c["title_shortened"]+=1; return _settitle(s,cand)
    if f.startswith("news/"):  # headline is the meaning: keep it whole, just drop the brand suffix
        a=_generic(t)[0]
        if a!=t: c["title_shortened"]+=1; s=_settitle(s,a); t=a
        if len(t)>MAXT:  # search-result <title> only: cut at a clause break, else at a word with "…"; the H1 and og:title keep the full headline
            cut=[t[:i].rstrip(" :,;-–") for sep in (" (",", ",": "," — "," – "," so "," as "," without "," after "," for ") for i in [m.start() for m in re.finditer(re.escape(sep),t)]]
            cut=[x for x in cut if 45<=len(x)<=MAXT]
            if cut: short=max(cut,key=len)
            else:
                w=t[:MAXT-1].rsplit(" ",1)[0].rstrip(" :,;-–").split(" ")
                while len(w)>4 and w[-1].lower() in ("a","an","the","at","to","and","of","for","with","in","on","into","by","or","your"): w.pop()
                short=" ".join(w).rstrip(" :,;-–")+"…"
            c["title_shortened"]+=1
            return re.sub(r"<title>.*?</title>",f"<title>{html.escape(short,quote=True)}</title>",s,1,flags=re.S)
    c["title_still_long"]+=1
    return s
def twitter(s,c):
    if 'name="twitter:card"' not in s: return s
    add=""
    for tw,og in (("title","og:title"),("description","og:description"),("image","og:image")):
        if f'name="twitter:{tw}"' in s: continue
        v=_attr(s,rf'<meta property="{og}" content="([^"]*)"')
        if v is None and tw=="description": v=_attr(s,r'<meta name="description" content="([^"]*)"')
        if v is None: continue
        add+=f'<meta name="twitter:{tw}" content="{v}">'; c["twitter_"+tw]+=1
    if add: s=s.replace('<meta name="twitter:card"',add+'<meta name="twitter:card"',1)
    return s
HUBS={"best/index.html":("Best-of lists","best/"),"s/index.html":("Popular lists","s/"),"for/index.html":("AI agents by role","for/"),"categories/index.html":("Categories","categories/")}
def hubld(f,s,c):
    s=re.sub(r"<!--xl:ldhub-->.*?<!--/xl:ldhub-->","",s,flags=re.S)
    name,path=HUBS[f]; d=path
    links=[];seen=set()
    main=s.split("<main",1)[-1].split('<section id="nlblock"')[0]
    for h,txt in re.findall(r'<a [^>]*href="([a-z0-9-]+\.html)"[^>]*>(.*?)</a>',main,re.S):
        if h=="index.html" or h in seen: continue
        import os
        if not os.path.exists(d+h): continue
        nm=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",txt))).strip()
        if not nm: continue
        seen.add(h); links.append((B+d+h,nm))
    ld=[{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":name,"item":B+path}]}]
    if links: ld.append({"@context":"https://schema.org","@type":"ItemList","name":name,"numberOfItems":len(links),"itemListElement":[{"@type":"ListItem","position":i+1,"url":u,"name":n} for i,(u,n) in enumerate(links)]})
    blk="<!--xl:ldhub-->"+"".join('<script type="application/ld+json">'+json.dumps(x,ensure_ascii=False).replace("</","<\\/")+"</script>" for x in ld)+"<!--/xl:ldhub-->"
    c["hub_ld"]+=1; c["hub_items"]+=len(links)
    return s.replace("</head>",blk+"</head>",1)
def run(t):
    import collections; c=collections.Counter(); names={x["slug"]:x["name"] for x in t}
    for f in _groups():
        s0=s=open(f).read()
        s=shorten(f,s,names,c); s=twitter(s,c)
        if f in HUBS: s=hubld(f,s,c)
        if s!=s0: open(f,"w").write(s)
    # twitter:* mirror for the other indexable pages (top-level pages and bot templates); titles left as-is (Oct 20 2026 SEO pass)
    g=set(_groups())
    for f in sorted(glob.glob("*.html"))+sorted(glob.glob("bot-templates/*.html"))+sorted(glob.glob("leaderboard/*.html"))+[]:  # leaderboard + search added Oct 21 2026 7 PM pass
        if f in g or not __import__("os").path.exists(f): continue
        s0=s=open(f).read(); s=twitter(s,c)
        if s!=s0: open(f,"w").write(s)
    llms_extra(c)
    print("seo pass:",dict(c))
    missing=_tool_titles_missing_brand()
    if missing:
        print(f"tool titles missing AgentScout: {len(missing)}")
        for line in missing[:30]: print(" ",line)
        raise SystemExit(1)
    import build_lovable; build_lovable.run()
def _tool_titles_missing_brand():
    """Every tools/*.html <title> must contain AgentScout. Other sections are not checked here."""
    bad=[]
    for f in sorted(glob.glob("tools/*.html")):
        m=re.search(r"<title>(.*?)</title>", open(f, errors="ignore").read(), re.S)
        title=html.unescape(re.sub(r"\s+"," ", m.group(1))).strip() if m else ""
        if "AgentScout" not in title: bad.append(f"{f}: {title or '(no title)'}")
    return bad
def _h1(f):
    s=open(f,errors="ignore").read()
    if 'name="robots" content="noindex' in s: return None
    m=re.search(r"<h1[^>]*>(.*?)</h1>",s,re.S)
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",m.group(1)))).strip() if m else None
def _bt_sec():
    """Bot templates hub + every template detail page, and the leaderboard badges and site search pages (Oct 21 2026 7 PM pass)."""
    import os
    out=[]
    if os.path.exists("videos/index.html"): out.append(f"- [How-To Video Guides & Pro Tips Hub: 8 playable 30 fps walkthroughs with copyable MCP & CLI snippets]({B}videos/)")
    pkgs = '$39 Operations / Monitoring Bot, $59 SEO & AEO Growth Auditor Bot, $59 Market & Launch Intel Bot, $69 CEO Coordinator Bot, $149 Full 4-Bot "Company-in-a-Box" Team Bundle'
    if os.path.exists("bot-store/index.html"):
        out.append(f"- [Made by AgentScout Pro Bots & 4-Bot Bundle ({pkgs})]({B}bot-store/)")
    if os.path.exists("bot-templates/index.html"):
        out.append(f"- [Made by AgentScout Pro Bots & 4-Bot Bundle on bot templates ({pkgs})]({B}bot-templates/#made-by-agentscout)")
    if os.path.exists("bot-templates/index.html") and _h1("bot-templates/index.html"): out.append(f"- [AI bot templates, plugins and skills: ready-made Grok Bot, Claude, Codex and Cursor templates]({B}bot-templates/)")
    for f in sorted(glob.glob("bot-store/*/index.html")):
        h=_h1(f)
        if h: out.append(f"- [{h}]({B}{f})")
    for f in sorted(glob.glob("bot-templates/*.html")):
        if f.endswith("index.html"): continue
        h=_h1(f)
        if h: out.append(f"- [{h}]({B}{f})")
    for f,u,lbl in (("leaderboard/badges.html",B+"leaderboard/badges.html",None),):
        if os.path.exists(f) and (lbl or _h1(f)): out.append(f"- [{lbl or _h1(f)}]({u})")
    return ["## AI bot templates and more",""]+out+[""] if out else []
def llms_extra(c=None):
    """llms.txt sections for every indexable best-of, alternatives, search, role, task and free-tool page (idempotent, between markers)."""
    import os
    if not os.path.exists("llms.txt"): return
    L=open("llms.txt").read(); L=re.sub(r"\n?<!-- pages:start -->.*?<!-- pages:end -->\n?","\n",L,flags=re.S).rstrip()+"\n"
    def sec(name,files,strip=""):
        out=[]
        for f in files:
            if f.endswith("index.html"): continue
            # Already listed in the curated guides above this marker.
            if f == "best/best-mcp-servers-2026.html" and f"{B}{f}" in L:
                continue
            h=_h1(f)
            if h: out.append(f"- [{h.replace(strip,'').strip()}]({B}{f})")
        return [f"## {name}",""]+out+[""] if out else []
    best=sorted(glob.glob("best/*.html")); alt=[f for f in best if f.endswith("-alternatives.html")]
    S=["<!-- pages:start -->",""]+sec("How-to guides",sorted(glob.glob("guides/*.html")))+sec("Best-of lists",[f for f in best if f not in alt]," (2026)")+sec("Alternatives pages",alt," (2026)")+sec("Popular lists",sorted(glob.glob("s/*.html"))," (2026)")+sec("AI agents by role",sorted(glob.glob("for/*.html"))," (2026)")+sec("AI agents by task",sorted(glob.glob("tasks/*.html")))+sec("Free tools",sorted(glob.glob("free-tools/*.html")))+_bt_sec()+["<!-- pages:end -->"]
    open("llms.txt","w").write(L+"\n"+"\n".join(S)+"\n")
    if c is not None: c["llms_pages"]=sum(1 for z in S if z.startswith("- ["))
