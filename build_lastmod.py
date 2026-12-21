"""Accurate per-URL <lastmod> in sitemap.xml (Oct 18 2026).
Dec 2 2026 (SEO recovery step 1): a date moves only for a real content change. Bookkeeping fields on a listing (copy_source,
copy_reviewed) never count, page chrome (nav, footer, scripts, head) is not hashed, and date stamps inside a page (link-check
dates, "Updated" lines) are stripped before hashing, so a link check or a sitewide menu edit cannot re-date thousands of pages.
tool_dates() gives the same per-tool dates to build_fresh (visible "Updated" line and JSON-LD dateModified). Runs at exit of every generator that imports build_extras (after featured).
Each URL's file is hashed with volatile bits stripped (asset ?v= strings, ISO timestamps, "Links checked" dates). The stored date only
moves when the hash changes. First sighting is seeded from the file's last git commit date (PT), else today. State: data/lastmod.json."""
import re,os,json,hashlib,subprocess,datetime
from zoneinfo import ZoneInfo
B="https://agentscouthq.com/"
def _today(): return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
def _file(u):
    p=u[len(B):] or "index.html"
    if p.endswith("/"): p+="index.html"
    return p
_V=[(re.compile(r"\?v=\d+"),""),(re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?(\.\d+)?Z?"),""),
    (re.compile(r"Links checked [A-Z][a-z]{2} \d{1,2}, \d{4}"),""),(re.compile(r'"dateModified": ?"[^"]*"'),""),
    (re.compile(r'<section id="nlblock".*?</section>',re.S),""),
    (re.compile(r'<!-- ga4 -->.*?<!-- /ga4 -->',re.S),""),(re.compile(r' https://\*\.google-analytics\.com https://\*\.analytics\.google\.com https://www\.googletagmanager\.com| https://www\.googletagmanager\.com'),""),(re.compile(r' https://votes\.agentscouthq\.com'),""),(re.compile(r'<script src="https://analytics\.ahrefs\.com/analytics\.js" data-key="2gidVjTCm6uEqYs8/OXvyg" async></script>'),""),(re.compile(r' https://analytics\.ahrefs\.com'),"")]  # GA4 + Ahrefs tags and CSP hosts are page chrome  # sitewide signup box is page chrome, not content (Oct 18 2026)
_V+=[(re.compile(r'<span id="pfm".*?</span></span>|<span id="pfm"[^>]*></span>'),""),(re.compile(r' data-pagefind-body| data-pagefind-weight="10"'),""),(re.compile(r'<a data-navsearch [^>]*>[^<]*</a>'),"")]  # site-search markers are not content (Oct 21 2026)
_V+=[(re.compile(r'<p class="updated">.*?</p>',re.S),""),
     (re.compile(r"\b20\d\d-\d\d-\d\d\b"),""),
     (re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, 20\d\d\b"),"")]  # date stamps are not content (Dec 2 2026)
def _body(s):
    """The page's own content: <main> only (nav, footer, head and scripts are page chrome). Pages without <main> hash whole."""
    a=s.find("<main"); b=s.rfind("</main>")
    return s[a:b] if 0<=a<b else s
def _hash_text(s):
    s=_body(s)
    for r,v in _V: s=r.sub(v,s)
    return hashlib.sha1(s.encode()).hexdigest()[:16]
def _hash(p):
    return _hash_text(open(p,encoding="utf-8",errors="replace").read())
def _gitdate(p):
    try:
        d=subprocess.run(["git","log","-1","--format=%cI","--",p],capture_output=True,text=True,timeout=20).stdout.strip()
        return datetime.datetime.fromisoformat(d).astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat() if d else None
    except Exception: return None
_TL=re.compile(r'tools/([a-z0-9][a-z0-9-]*)\.html')
# copy_source / copy_reviewed record where listing copy came from; they are never rendered (Dec 2 2026: adding them to 6,123
# listings on Nov 29 re-dated every tool page and most list pages to Nov 30).
TOOL_VOLATILE={"verified","github_stars","stars","stars_checked","new","featured","last_checked","link_ok","status_code","copy_source","copy_reviewed"}
def _facts_floor():
    """Day the verified-facts block's wording last changed. A link-check stamp inside the block is not a new day.
    Empty when the file is absent, so listings without the block are unchanged."""
    path = "data/verified_facts_dates.json"
    if not os.path.exists(path):
        return {}
    try:
        doc = json.load(open(path))
    except Exception:
        return {}
    if not isinstance(doc, dict):
        return {}
    return {k: v for k, v in doc.items() if isinstance(k, str) and isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)}
def _tooldates(st,today):
    """Real per-tool content dates (Oct 22 2026, SEO audit): a tool's date moves only when its tools.json record or rich data changes.
    First sighting is seeded from the tool's own dates (rich 'updated', else 'added'), else its page's git date.
    A verified-facts block is page content the listing hash does not see, so its recorded day can move the date later without a tools.json edit."""
    try: t=json.load(open("tools.json"))
    except Exception: return {}
    try: R=json.load(open("tool_rich.json"))
    except Exception: R={}
    if isinstance(R,list): R={r.get("slug"):r for r in R if isinstance(r,dict)}
    V=TOOL_VOLATILE  # daily-refreshed fields and bookkeeping flags are not content changes
    floor=_facts_floor()
    TS=st.setdefault("__tools__",{}); out={}
    for x in t:
        sl=x.get("slug"); 
        if not sl: continue
        r=R.get(sl) if isinstance(R,dict) else None
        rec={k:v for k,v in x.items() if k not in V}
        h=hashlib.sha1(json.dumps([rec,r],sort_keys=True,default=str).encode()).hexdigest()[:16]
        old=TS.get(sl)
        if not old:
            seed=max([d for d in ((r or {}).get("updated") if isinstance(r,dict) else None,x.get("added")) if isinstance(d,str) and re.match(r"\d{4}-\d{2}-\d{2}$",d) and d<=today] or [""]) or _gitdate(f"tools/{sl}.html") or today
            TS[sl]=[h,seed]
        elif old[0]!=h: TS[sl]=[h,today]
        out[sl]=TS[sl][1]
        lift=floor.get(sl)
        if lift and lift<=today and lift>out[sl]:
            TS[sl]=[TS[sl][0], lift]
            out[sl]=lift
    st["__tools__"]={k:v for k,v in TS.items() if k in out}
    return out
def tool_dates():
    """slug -> real content date (YYYY-MM-DD, Pacific) for every listing. Read-only: state is not written.
    Used by build_fresh for the visible "Updated" line and JSON-LD dateModified, so they match sitemap lastmod."""
    import copy
    st=json.load(open("data/lastmod.json")) if os.path.exists("data/lastmod.json") else {}
    if st.get("__v__")!=2: st={"__v__":2}
    return _tooldates(copy.deepcopy(st),_today())
def run():
    if not os.path.exists("sitemap.xml"): return
    os.makedirs("data",exist_ok=True)
    st=json.load(open("data/lastmod.json")) if os.path.exists("data/lastmod.json") else {}
    if st.get("__v__")!=2: st={"__v__":2}  # v2 (Oct 22 2026): reseed once from real dates instead of the old blanket build dates
    import build_extras as _X
    entries=_X.sitemap_read_union()  # (loc, lastmod) across the split; pre-split this is sitemap.xml itself
    today=_today(); ch=0
    T=_tooldates(st,today)
    new={}
    def real_date(u,old):
        nonlocal ch
        p=_file(u)
        if not os.path.exists(p): return old
        if u.startswith(B+"tools/") and p[6:-5] in T: return T[p[6:-5]]
        body=open(p,encoding="utf-8",errors="replace").read()
        sl=sorted(set(_TL.findall(body))&set(T))
        if len(sl)>=3:  # list pages: date of the newest change among the tools they list, or of the list itself changing
            h=hashlib.sha1(" ".join(sl).encode()).hexdigest()[:16]; oldst=st.get(u)
            if not oldst or oldst[0]!="L"+h: st[u]=["L"+h,(today if oldst else (_gitdate(p) or today))]; ch+=bool(oldst)
            d=max([st[u][1]]+[T[s] for s in sl]); d=min(d,today)
            return d
        h=_hash(p); oldst=st.get(u)
        if not oldst: st[u]=[h,_gitdate(p) or today]
        elif oldst[0]!=h: st[u]=[h,today]; ch+=1
        return st[u][1]
    for u,lm in entries:
        new[u]=real_date(u,lm) if lm is not None else None
    changed=_X.sitemap_write_lastmod({u:d for u,d in new.items() if d is not None})
    if os.path.exists("sitemap-core.xml"):  # Dec 2 2026: the core sitemap carries the same real lastmod as sitemap.xml, not the build date
        core=open("sitemap-core.xml").read()
        core2=re.sub(r"<loc>([^<]+)</loc><lastmod>[^<]*</lastmod>",lambda m:f"<loc>{m.group(1)}</loc><lastmod>{new.get(m.group(1)) or m.group(0).split('<lastmod>')[1].split('<')[0]}</lastmod>",core)
        if core2!=core: open("sitemap-core.xml","w").write(core2)
    live=set(new)
    st={k:v for k,v in st.items() if k in live or k.startswith("__")}
    json.dump(dict(sorted(st.items())),open("data/lastmod.json","w"),indent=0)
    ds=[d for d in new.values() if d]
    print(f"lastmod: {len(live)} urls, {ch} changed today, {len(set(ds))} distinct dates, {sum(d==today for d in ds)} dated today")
    try:
        import build_fresh; print("redated from sitemap:",build_fresh.redate_from_sitemap(),"pages")
    except Exception as ex: print("redate skipped:",ex)
if __name__=="__main__": run()
