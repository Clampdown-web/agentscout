"""Daily GitHub snapshot for listed tools (public repo page + release pages, ~1 req/s).
Writes data/stars/YYYY-MM-DD.json ({slug: stars}) and data/github.json ({slug: {repo, stars, release_tag, release_date, release_url,
releases:[[tag,date,url]..3], pushed, archived, fetched}}). Previous values are kept when a fetch fails.
Latest release is the newest GitHub release that is not a pre-release and not a draft: /releases/latest, or
the releases list filtered with `not prerelease and not draft`. The public Atom feed is not used for releases
because it includes pre-releases and sorts by last update.
Usage (from repo root): python3 github_snapshot.py [--limit N] [--workers 8] [--force] [--max-minutes 40]
Resumes by default (repos fetched today are reused); about 10-15 min for ~1,000 repos with 8 workers."""
import json,re,os,sys,time,urllib.request,urllib.error,datetime,html,threading
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
UA={"User-Agent":"AgentScout-snapshot/1.0 (+https://agentscouthq.com)"}
API_ACCEPT={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"}
_PRE=re.compile(r">\s*Pre-release\s*<",re.I)
_DRAFT=re.compile(r">\s*Draft\s*<",re.I)
_DATE=re.compile(r"\d{4}-\d{2}-\d{2}")
def github_token():
    return (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
def api_headers():
    h=dict(API_ACCEPT)
    tok=github_token()
    if tok: h["Authorization"]="Bearer "+tok
    return h
def get(u,tries=3,headers=None,retry_auth=True):
    hdrs=dict(UA)
    if headers: hdrs.update(headers)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers=hdrs),timeout=25) as r: return r.read().decode("utf-8","replace")
        except urllib.error.HTTPError as ex:
            if ex.code==404: return None
            if ex.code in (429,403):
                if not retry_auth: return None
                time.sleep(60*(i+1)); continue
            time.sleep(5)
        except Exception: time.sleep(5)
    return None
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None
def redirect_location(u,tries=3):
    opener=urllib.request.build_opener(_NoRedirect)
    for i in range(tries):
        try:
            with opener.open(urllib.request.Request(u,headers=UA),timeout=25) as r:
                return r.geturl()
        except urllib.error.HTTPError as ex:
            if ex.code==404: return None
            loc=ex.headers.get("Location") if ex.headers else None
            if ex.code in (301,302,303,307,308) and loc: return loc
            if ex.code in (429,403): time.sleep(60*(i+1)); continue
            time.sleep(5)
        except Exception: time.sleep(5)
    return None
def entries(atom,n=3):
    out=[]
    for m in re.finditer(r"<entry>(.*?)</entry>",atom or "",re.S):
        b=m.group(1); t=re.search(r"<title>(.*?)</title>",b,re.S); d=re.search(r"<updated>(.*?)</updated>",b); l=re.search(r'<link[^>]*href="([^"]+)"',b)
        if t and d: out.append([html.unescape(t.group(1)).strip()[:80],d.group(1)[:10],l.group(1) if l else ""])
        if len(out)>=n: break
    return out
def release_row(title,date,url):
    title=html.unescape(re.sub(r"<[^>]+>","",str(title or ""))).strip()[:80]
    date=str(date or "")[:10]
    url=str(url or "").strip()
    if title and _DATE.fullmatch(date): return [title,date,url]
    return None
def is_stable_api_release(rel):
    return isinstance(rel,dict) and not rel.get("prerelease") and not rel.get("draft")
def row_from_api_release(rel):
    if not is_stable_api_release(rel): return None
    return release_row(rel.get("name") or rel.get("tag_name"),rel.get("published_at") or rel.get("created_at") or rel.get("updated_at"),rel.get("html_url"))
def rows_from_api_releases(releases,n=3):
    out=[]
    if not isinstance(releases,list): return out
    for rel in releases:
        row=row_from_api_release(rel)
        if row: out.append(row)
        if len(out)>=n: break
    return out
def rows_from_releases_html(page,n=3):
    out=[]
    if not page: return out
    for part in re.split(r'<section id="release-',page)[1:]:
        block=part.split("</section>",1)[0]
        if _PRE.search(block) or _DRAFT.search(block): continue
        title_m=re.search(r'<h2 class="sr-only"[^>]*>(.*?)</h2>',block,re.S)
        href_m=re.search(r'href="(/[^"]+/releases/tag/[^"]+)"',block)
        time_m=re.search(r'<relative-time[^>]*\bdatetime="([^"]+)"',block)
        title=title_m.group(1) if title_m else ""
        if not title:
            a=re.search(r'href="/[^"]+/releases/tag/[^"]+"[^>]*>(.*?)</a>',block,re.S)
            title=a.group(1) if a else ""
        href=href_m.group(1) if href_m else ""
        url=("https://github.com"+href) if href.startswith("/") else href
        row=release_row(title,time_m.group(1) if time_m else "",url)
        if row: out.append(row)
        if len(out)>=n: break
    return out
def prefer_latest(rows,latest_row,n=3):
    rows=list(rows or [])
    if latest_row:
        rows=[latest_row]+[r for r in rows if r[2]!=latest_row[2]]
    return rows[:n]
def tag_from_release_url(url):
    m=re.search(r"/releases/tag/([^/?#]+)",url or "")
    return m.group(1) if m else ""
def apply_releases(g,rows):
    g["releases"]=rows
    if rows: g["release_tag"],g["release_date"],g["release_url"]=rows[0]
    else:
        for k in ("release_tag","release_date","release_url"): g.pop(k,None)
def _api_json(url):
    raw=get(url,headers=api_headers(),retry_auth=False)
    if raw is None: return None
    try: return json.loads(raw)
    except Exception: return None
def fetch_api_releases(repo,n=3):
    listed=_api_json(f"https://api.github.com/repos/{repo}/releases?per_page=30")
    if not isinstance(listed,list): return None
    rows=rows_from_api_releases(listed,n=n)
    latest=_api_json(f"https://api.github.com/repos/{repo}/releases/latest")
    latest_row=row_from_api_release(latest) if isinstance(latest,dict) else None
    if latest is None and not rows: return []
    return prefer_latest(rows,latest_row,n)
def fetch_html_releases(repo,n=3):
    page=get(f"https://github.com/{repo}/releases")
    if page is None: return None
    rows=rows_from_releases_html(page,n=max(n,10))
    latest_url=redirect_location(f"https://github.com/{repo}/releases/latest")
    latest_row=None
    tag=tag_from_release_url(latest_url)
    if tag:
        for row in rows:
            if tag_from_release_url(row[2])==tag:
                latest_row=row; break
    elif latest_url is None and not rows:
        return []
    return prefer_latest(rows,latest_row,n)
def fetch_stable_releases(repo,n=3):
    if github_token():
        rows=fetch_api_releases(repo,n)
        if rows is not None: return rows
    return fetch_html_releases(repo,n)
def _atomic(path,obj,**kw):
    # write to a temp file then rename, so a killed run never leaves a half-written JSON
    tmp=path+".tmp"
    with open(tmp,"w") as f: json.dump(obj,f,**kw)
    os.replace(tmp,path)
def save(G,snap,today):
    _atomic("data/github.json",dict(sorted(G.items())),indent=1,ensure_ascii=False)
    if snap:
        p=f"data/stars/{today}.json"
        try: old=json.load(open(p)) if os.path.exists(p) else {}
        except Exception: old={}
        old.update(snap); _atomic(p,dict(sorted(old.items())),indent=0)
def main():
    lim=int(sys.argv[sys.argv.index("--limit")+1]) if "--limit" in sys.argv else 10**9
    t=json.load(open("tools.json")); today=datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    os.makedirs("data/stars",exist_ok=True)
    G=json.load(open("data/github.json")) if os.path.exists("data/github.json") else {}
    snap={}; ok=fail=0
    repos=[(x["slug"],m.group(1).rstrip("/")) for x in t for m in [re.search(r"github\.com/([^/\s]+/[^/\s#?]+)",x.get("github") or "")] if m][:lim]
    W=int(sys.argv[sys.argv.index("--workers")+1]) if "--workers" in sys.argv else 8
    lock=threading.Lock(); todo=[]; cnt=[0]
    # time budget: stop starting new repos after --max-minutes (default 40) and save, so the routine always ends cleanly;
    # rerunning resumes where it stopped
    budget=float(sys.argv[sys.argv.index("--max-minutes")+1]) if "--max-minutes" in sys.argv else 40.0
    t0=time.time(); skipped=[0]
    for slug,repo in repos:
        repo=re.sub(r"\.git$","",repo); g=G.get(slug,{}); g["repo"]=repo; G[slug]=g
        # always resume: repos already fetched today are reused, so a killed run can just be restarted
        if "--force" not in sys.argv and g.get("fetched")==today and "stars" in g: snap[slug]=g["stars"]; continue
        todo.append((slug,repo))
    print(f"{len(repos)} repos, {len(repos)-len(todo)} already fetched today, {len(todo)} to fetch, {W} workers",flush=True)
    def one(item):
        nonlocal ok,fail
        slug,repo=item
        if time.time()-t0>budget*60:
            with lock: skipped[0]+=1
            return
        g=dict(G[slug])
        page=get(f"https://github.com/{repo}"); time.sleep(1)
        m=re.search(r'"stargazerCount":(\d+)',page or ""); got=None
        if m:
            g["stars"]=got=int(m.group(1))
            a=re.search(r'"isArchived":(true|false)',page); g["archived"]=bool(a and a.group(1)=="true")
        rel=fetch_stable_releases(repo); time.sleep(1)
        if rel is not None: apply_releases(g,rel)
        c=entries(get(f"https://github.com/{repo}/commits.atom"),1); time.sleep(1)
        if c: g["pushed"]=c[0][1]
        with lock:
            if got is not None: g["fetched"]=today; snap[slug]=got; ok+=1
            else: fail+=1
            G[slug]=g; cnt[0]+=1
            if cnt[0]%50==0: save(G,snap,today); print(f"progress {cnt[0]}/{len(todo)}",flush=True)
    with ThreadPoolExecutor(W) as ex: list(ex.map(one,todo))
    save(G,snap,today)
    if skipped[0]: print(f"TIME BUDGET reached: {skipped[0]} repos not fetched; rerun to resume",flush=True)
    print(f"github snapshot {today}: {ok} repos with stars, {fail} failed, {skipped[0]} skipped, {sum(1 for v in G.values() if v.get('release_tag'))} with releases")
if __name__=="__main__": main()
