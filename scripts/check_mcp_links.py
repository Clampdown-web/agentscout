"""MCP link check (Oct 22 2026): requests each due MCP server's listed link (and GitHub repo when set) and writes
data/mcp_link_status.json. Read by build_aicite.py for /mcp/link-status.html. Run before a build; network only here.

The population is every MCP server in tools.json, including catalog_only. A catalog-only
server with no row yet is unverified and is not part of the live percentage.

A bot status of 403, 406, 429, or 5xx (including Cloudflare 520/523), or a timeout, is retried
once with a browser GET before it can count as down. An http URL that still returns 5xx is
retried once as https. A GitHub 404 is a github_404 note, not a down row, when the site URL is OK.

Cadence (Dec 9 2026, docs/link-health.md): --tiered is the default. Tools added in the last
30 days and tools that are already failing are checked every day. The rest are split into
7 stable slices so each is checked once a week. --all forces a full pass. --dry-run prints
the plan and does not open the network. The separate MCP handshake job is not this script.
"""
import json,os,sys,socket,ipaddress,urllib.parse,datetime as d,zoneinfo as z,urllib.request,urllib.error,concurrent.futures as cf
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UA={"User-Agent":"Mozilla/5.0 (compatible; AgentScoutLinkCheck/1.0; +https://agentscouthq.com/about.html)"}
FAKE=ipaddress.ip_network("198.18.0.0/15")
def _fakeip():
    # Sandboxed networks with a fake-IP DNS proxy resolve every host into 198.18.0.0/15; the proxy, not this script,
    # then picks the real destination. Detected by a known public host resolving there; only that range is then allowed.
    try: return all(ipaddress.ip_address(i[4][0]) in FAKE for i in socket.getaddrinfo("example.com",None))
    except Exception: return False
FAKEIP=_fakeip()
def public(u, resolve=None):
    """True only if every address the host resolves to is global (not private, shared, or reserved)."""
    try:
        p=urllib.parse.urlsplit(u); h=p.hostname
        if p.scheme not in("http","https") or not h: return False
        addrs=set(resolve(h) if resolve else {i[4][0] for i in socket.getaddrinfo(h,None)})
        if not addrs: return False
        for a in addrs:
            ip=ipaddress.ip_address(str(a).split("%")[0])
            if FAKEIP and ip in FAKE: continue
            # is_global is false for 100.64.0.0/10. is_multicast stays explicit: 224/4 is global on this interpreter.
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified or not ip.is_global: return False
        return True
    except Exception: return False
class Guard(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,hdrs,newurl):
        if not public(newurl): raise urllib.error.URLError("redirect to non-public address skipped")
        return super().redirect_request(req,fp,code,msg,hdrs,newurl)
OPEN=urllib.request.build_opener(Guard).open
BUA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
def _tls(ex):
    import ssl
    return isinstance(ex,ssl.SSLError) or isinstance(getattr(ex,"reason",None),ssl.SSLError) or "SSL" in str(ex) or "CERTIFICATE" in str(ex).upper()
def _pass(c):
    """Same single-link OK rule as ok_code: 200-399, 405, or 401/403/429."""
    return isinstance(c,int) and ((200<=c<400) or c==405 or c in (401,403,429))
def _hard(c):
    """Bot HTTP statuses that get one browser GET before the row can be marked down."""
    return isinstance(c,int) and (c in (403,406,429) or 500<=c<=599)
def _get(op,u,headers,timeout):
    try:
        r=op(urllib.request.Request(u,headers=headers,method="GET"),timeout=timeout); return r.status
    except urllib.error.HTTPError as ex: return ex.code
    except Exception: return 0
def dns_state(host):
    """ok, nxdomain, or error. NXDOMAIN is a dead signal. A timeout stays an error."""
    if not host: return "error"
    try:
        socket.getaddrinfo(host, None)
        return "ok"
    except socket.gaierror as ex:
        msg=str(ex).lower()
        nx={-2, -5, getattr(socket, "EAI_NONAME", -2), getattr(socket, "EAI_NODATA", -5)}
        if ex.errno in nx or "name or service not known" in msg or "nodename nor servname" in msg or "no address associated" in msg:
            return "nxdomain"
        return "error"
    except Exception:
        return "error"
PARK_HOSTS=("sedo.com","sedoparking.com","dan.com","afternic.com","hugedomains.com","parkingcrew.net","above.com","bodis.com")
PARK_PHRASES=("this domain is for sale","buy this domain","this domain may be for sale","domain is for sale","hugedomains","sedoparking")
def looks_parked(url, body):
    """Parking-provider host or a for-sale phrase in the first part of the page."""
    host=(urllib.parse.urlsplit(url or "").hostname or "").lower()
    if host.startswith("www."): host=host[4:]
    if any(host==p or host.endswith("."+p) for p in PARK_HOSTS): return True
    text=(body or "")[:12000].lower()
    if any(p in text for p in PARK_PHRASES): return True
    if "godaddy" in text and ("parking" in text or "for sale" in text or "is parked" in text): return True
    if "afternic" in text and "for sale" in text: return True
    if "is parked" in text and ("domain" in text or "godaddy" in text): return True
    if "domain registration has expired" in text: return True
    if "parked domain" in text and ("expired" in text or "renew" in text): return True
    return False
def _probe_result(u, opener=None):
    """(code, meta). meta.dns is set when the host is not a public address. meta.tls marks a TLS failure stored as 403."""
    meta={"dns":None,"tls":False}
    if not public(u):
        host=urllib.parse.urlsplit(u or "").hostname
        meta["dns"]=dns_state(host) if host else "error"
        return 0, meta  # skipped: non-public or unresolvable host
    op=opener or OPEN
    err=None
    code=None
    for m in ("HEAD","GET"):
        try:
            r=op(urllib.request.Request(u,headers=UA,method=m),timeout=20); code=r.status; break
        except urllib.error.HTTPError as ex:
            if m=="GET" or ex.code not in (403,405,406,400,404,429,501): code=ex.code; break  # 406: some hosts reject HEAD only (WordRadar, Nov 9 2026)
        except Exception as ex: err=ex
    if code is not None and _hard(code):
        b=_get(op,u,BUA,25)
        return (b if _pass(b) else code), meta
    if code is not None: return code, meta
    if err is None: return 0, meta
    try:
        r=op(urllib.request.Request(u,headers=BUA,method="GET"),timeout=25); return (r.status if r.status>=400 else 403), meta
    except urllib.error.HTTPError as ex: return (ex.code if ex.code not in (200,) else 403), meta
    except Exception as ex2:
        if _tls(err) or _tls(ex2):
            meta["tls"]=True
            return 403, meta
        return 0, meta
def probe(u, opener=None):
    """HTTP status; 0 = no response. A TLS failure, timeout or reset for our bot UA that a browser UA gets past
    (or a box-only TLS failure) is reported as 403 = "Reachable, blocks automated checks", not "Not responding".
    403, 406, 429, and 5xx (Cloudflare 520/523 included) get one browser GET first; a passing browser status is kept."""
    return _probe_result(u, opener)[0]
def _snippet(u, opener=None, limit=12000):
    """First bytes of a GET, for the parking-page check. Empty when the read fails."""
    op=opener or OPEN
    try:
        r=op(urllib.request.Request(u,headers=UA,method="GET"),timeout=20)
        data=r.read(limit)
        final=r.geturl() if hasattr(r,"geturl") else u
    except urllib.error.HTTPError as ex:
        try: data=ex.read(limit)
        except Exception: data=b""
        final=u
    except Exception:
        return "", u
    if isinstance(data, bytes): data=data.decode("utf-8","replace")
    return str(data or ""), final or u
def check_link(u, opener=None):
    """Probe u. An http URL that still returns 5xx is retried once as https."""
    code=probe(u, opener)
    if isinstance(u,str) and u.startswith("http://") and isinstance(code,int) and 500<=code<=599:
        https="https://"+u[len("http://"):]
        if https!=u and public(https):
            c2=probe(https, opener)
            if _pass(c2): return c2,"https works"
    return code,None
def inspect_link(u, opener=None):
    """check_link plus DNS, TLS, and parked-page signals. Does not change check_link's call pattern."""
    code, meta=_probe_result(u, opener)
    note=None
    used=u
    if isinstance(u,str) and u.startswith("http://") and isinstance(code,int) and 500<=code<=599:
        https="https://"+u[len("http://"):]
        if https!=u and public(https):
            c2, meta2=_probe_result(https, opener)
            if _pass(c2):
                code, note, meta, used=c2, "https works", meta2, https
    parked=False
    if isinstance(code,int) and 200<=code<400:
        body, final=_snippet(used, opener)
        parked=looks_parked(final or used, body)
    return {"code":code,"note":note,"dns":meta.get("dns"),"parked":parked,"tls":bool(meta.get("tls"))}
def numeric_codes(row):
    return {k:c for k,c in (row or {}).items() if isinstance(c,int)}
def ok_code(c,v):
    """Unchanged live rule: 200-399 or 405, and 401/403/429 when GitHub is OK or it is the only code."""
    return (200<=c<400) or c==405 or (c in (401,403,429) and (200<=v.get("github",0)<400 or len(v)==1))
def is_down(row):
    notes=[p.strip() for p in str((row or {}).get("note") or "").split(";")]
    if "parked" in notes or "nxdomain" in notes: return True
    nums=numeric_codes(row)
    return not all(ok_code(c,nums) for c in nums.values())
def link_row(url_code, github_code=None, note=None):
    """Stored row. A GitHub 404 is a note when the site URL passes, not a failing code."""
    notes=[]
    if note:
        for part in str(note).split("; "):
            if part and part not in notes: notes.append(part)
    row={"url":url_code}
    if github_code is not None:
        if github_code==404 and _pass(url_code):
            if "github_404" not in notes: notes.append("github_404")
        else:
            row["github"]=github_code
    if notes: row["note"]="; ".join(notes)
    return row
def mcp_targets(tools):
    """Every MCP server, including catalog_only. The daily run does not skip the bulk import."""
    return [x for x in tools if x.get("category")=="MCP servers"]
def _write(doc):
    open("data/mcp_link_status.json","w").write(json.dumps(doc,indent=1))
def _status_row(parts):
    """Stored mcp_link_status row from inspect_link dicts."""
    url=parts.get("url")
    gh=parts.get("github")
    if url is None and gh is not None:
        row={"github":gh["code"]}
        notes=[n for n in (gh.get("note"), "parked" if gh.get("parked") else None, "nxdomain" if gh.get("dns")=="nxdomain" else None, "tls" if gh.get("tls") else None) if n]
        if notes: row["note"]="; ".join(notes)
        return row
    notes=[n for n in (
        url.get("note") if url else None,
        "parked" if url and url.get("parked") else None,
        "nxdomain" if url and url.get("dns")=="nxdomain" else None,
        "tls" if url and url.get("tls") else None,
        gh.get("note") if gh else None,
    ) if n]
    return link_row(url["code"], gh["code"] if gh else None, "; ".join(notes) if notes else None)
def write_status_doc(prev, out, stamp, full=False):
    """Write data/mcp_link_status.json after any run. `checked` is always the time of the newest run
    (it used to move only on --all, so tiered mornings left the page on the last full pass, Dec 9).
    `checked_by_slug` is when each row was probed. `full_pass` is the last time every row was replaced.
    A row with no checked_by_slug entry was last probed at full_pass."""
    prev=prev if isinstance(prev,dict) else {}
    old_full=prev.get("full_pass") or prev.get("checked") or stamp
    if full:
        doc={"checked":stamp,"full_pass":stamp,"tz":"America/Los_Angeles","includes_catalog_only":True,
             "results":dict(sorted(out.items())),"checked_by_slug":{k:stamp for k in sorted(out)}}
    else:
        doc={"checked":stamp,"full_pass":old_full,"tz":prev.get("tz") or "America/Los_Angeles","includes_catalog_only":True}
        res=dict(prev.get("results") or {})
        by=dict(prev.get("checked_by_slug") or {})
        for slug,row in out.items():
            res[slug]=row; by[slug]=stamp
        doc["results"]=dict(sorted(res.items()))
        doc["checked_by_slug"]=dict(sorted(by.items()))
    _write(doc)
    return doc
def main(argv=None):
    from collections import Counter
    import link_health as lh
    argv=list(sys.argv[1:] if argv is None else argv)
    opts=lh.parse_args(argv)
    tools=json.load(open("tools.json"))
    pop=lh.population(tools, "mcp")
    if opts.missing:
        # Servers published after this morning's check have no row yet. Probe just those, so a new listing
        # never sits on "not yet checked" until tomorrow. Run after the publish step.
        try: have=set((json.load(open("data/mcp_link_status.json")).get("results") or {}))
        except Exception: have=set()
        opts.only=sorted({x["slug"] for x in pop if lh.links_of(x)}-have)
        if not opts.only:
            print("--missing: every MCP server already has a row; nothing to probe")
            return 0
        print("--missing: probing "+", ".join(opts.only))
    if opts.only:
        want=set(opts.only)
        pop=[x for x in pop if x["slug"] in want]
        missing=want-{x["slug"] for x in pop}
        if missing: raise SystemExit("unknown slug: "+", ".join(sorted(missing)))
    health=lh.load()
    today=lh.pt_today()
    if opts.only:
        chosen=[(x,"slug") for x in pop if lh.links_of(x)]
    else:
        chosen=lh.select(pop, health, today, "all" if opts.mode=="all" else "tiered")
    print(lh.format_header(today))
    print(lh.format_plan("mcp", mcp_targets(tools), chosen, today))
    if opts.dry:
        print("dry-run: no network, no files written")
        return 0
    jobs={}
    for x,_tier in chosen:
        for key,url in lh.links_of(x).items():
            jobs[(x["slug"],key)]=url
    raw={}
    with cf.ThreadPoolExecutor(24) as ex:
        fs={ex.submit(inspect_link,u):k for k,u in jobs.items()}
        for f in cf.as_completed(fs): raw.setdefault(fs[f][0],{})[fs[f][1]]=f.result()
    out={slug:_status_row(parts) for slug,parts in raw.items()}
    archived=lh.archived_slugs()
    obs={}
    for slug,parts in raw.items():
        found=lh.observation(parts, archived, slug)
        if found: obs[slug]=found
    queue=lh.load_queue()
    tiers=Counter(tier for _x,tier in chosen if tier in ("new","failing","weekly"))
    by={x["slug"]:x for x,_tier in chosen}
    results=lh.apply_observations(health, obs, by, today, "mcp", tiers, queue, update_last_run=not opts.only)
    full=opts.mode=="all" and not opts.only
    stamp=d.datetime.now(z.ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %H:%M")
    try: prev=json.load(open("data/mcp_link_status.json"))
    except Exception: prev={}
    write_status_doc(prev, out, stamp, full)
    lh.save(health)
    lh.save_queue(queue)
    bad=sum(1 for v in out.values() if is_down(v))
    print(
        f"checked {len(jobs)} links for {len(out)} MCP servers; {bad} broken links; "
        f"ok {results.get('ok',0)}, temporary {results.get('temporary',0)}, dead {results.get('dead',0)}"
    )
    return 0
if __name__=="__main__": main()
