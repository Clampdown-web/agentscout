"""Optional rich SEO content for tool pages, from tool_rich.json (keyed by slug). Tools without an entry are unchanged."""
import json,html,os,re
import quality_picks
e=lambda s:html.escape(str(s or ""))
R=json.load(open("tool_rich.json")) if os.path.exists("tool_rich.json") else {}
def _merge_quality_extras():
    """Pros, cons, setup and refreshed copy from data/quality_tool_extras.json (kept across rebuilds)."""
    p="data/quality_tool_extras.json"
    if not os.path.exists(p): return
    extra=json.load(open(p))
    for slug,add in extra.items():
        base=R.get(slug)
        if not base:
            R[slug]=dict(add); continue
        for k,v in add.items():
            if k=="faq" and base.get("faq") and v:
                have={q[0] for q in base["faq"] if isinstance(q,(list,tuple)) and q}
                base["faq"]=list(base["faq"])+[q for q in v if q and q[0] not in have]
            elif k=="sources" and base.get("sources") and v:
                base["sources"]=list(dict.fromkeys(list(base["sources"])+list(v)))
            else:
                base[k]=v
_merge_quality_extras()
H2='<h2 style="font-size:16px;margin-bottom:10px">'
# Tool-page FAQ "What are alternatives to X?" uses the same list as the page's alternatives section (build_related.pick,
# set by build_site as REL), Oct 19, 2026 PT. Fewer than 3 related tools: fall back to the old category list.
REL={}; FALLBACK=[]
def _dedupe(faq):
    """One answer per question (first wins), so the visible FAQ and FAQPage JSON-LD never repeat a question."""
    seen=set(); return [(q,a) for q,a in faq if not (q in seen or seen.add(q))]
def schema_text(s):
    """Plain text for JSON-LD. README markup in a listing must not land in the script as tags.

    Broken README tags often omit the closing >, so a normal tag strip leaves them.
    """
    text=str(s or "")
    text=re.sub(r"<[^>]*>"," ",text)
    text=re.sub(r"</?[A-Za-z][^<\n]{0,160}"," ",text)
    return re.sub(r"\s+"," ",text).strip()
def clean_long(paras, fallback):
    """Drop README fragments that are still markup. Keep real sentences."""
    kept=[]; dropped=False
    for para in paras or []:
        if not isinstance(para, str): continue
        if re.search(r"<(?:h1|h2|h3|div|p|img|picture|source|br)\b", para, re.I) or para.count("<")>=2:
            dropped=True
            continue
        text=para.strip()
        if text: kept.append(text)
    if dropped and fallback and fallback not in kept:
        kept.insert(0, fallback)
    if not kept and fallback:
        kept=[fallback]
    return kept
def _join(ns): return ns[0] if len(ns)==1 else ", ".join(ns[:-1])+" and "+ns[-1]
def _alt_answer(x,cat,old):
    rel=REL.get(x["slug"]) or []
    if len(rel)>=3: return f"Similar tools include {_join([y['name'] for y in rel])}."
    FALLBACK.append(x["slug"])
    return f"Other {cat} tools on AgentScout include {old}." if old else None

def stamp_tool_badge(out,x):
    """Header badge on an MCP listing. Wording is badge_text(); a missing summary row is Not yet checked."""
    if not isinstance(x,dict) or x.get("category")!="MCP servers" or 'data-mcp-health="1"' in out.split("<h1",1)[0]:
        return out
    import sys
    from pathlib import Path
    p=str(Path(__file__).resolve().parent/"scripts")
    if p not in sys.path: sys.path.insert(0,p)
    import mcp_response_rate as mrr
    span=mrr.badge_html_for(x.get("slug"))
    return re.sub(r'(<div class="badges">(?:(?!</div>).)*?)(</div>\s*<h1 class="icoh")',lambda m:m.group(1)+span+m.group(2),out,count=1,flags=re.S)
def apply(out,x,t,catslug,prim,B):
    r=R.get(x["slug"])
    if not r:
        out,extra=auto(out,x,t,catslug,prim,B)
        return stamp_tool_badge(out,x),extra
    if r.get("kind")=="lite":
        out,extra=lite(out,x,t,catslug,prim,B,r)
        return stamp_tool_badge(out,x),extra
    n=x["name"];p=r["pricing"];cat=x["category"];cs=catslug(cat);pg=f"{B}tools/{x['slug']}.html"
    title=f"{n}: Features, Pricing & Alternatives | AgentScout"
    out=re.sub(r"<title>.*?</title>",f"<title>{e(title)}</title>",out,1,flags=re.S)
    out=re.sub(r'<meta name="description" content="[^"]*">',f'<meta name="description" content="{e(r["meta"])}">',out,1)
    out=re.sub(r'<meta property="og:title" content="[^"]*">',f'<meta property="og:title" content="{e(title)}">',out,1)
    out=re.sub(r'<meta property="og:description" content="[^"]*">',f'<meta property="og:description" content="{e(r["meta"])}">',out,1)
    out=out.replace('<meta name="twitter:card"',f'<meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(r["meta"])}"><meta name="twitter:card"',1)
    alts=[y for y in t if y is not x and y["category"]==cat]
    alts=sorted(alts,key=lambda y:(not y.get("featured"),not y.get("logo"),y["name"].lower()))[:5]
    altl=", ".join(f'<a href="{y["slug"]}.html">{e(y["name"])}</a>' for y in alts)
    altp=", ".join(y["name"] for y in alts)
    tiers="".join(f"<li><strong>{e(a)}</strong>: {e(b)}{(' · '+e(c)) if c else ''}</li>" for a,b,c in p["tiers"])
    freeq="Yes. "+e(n)+" has a free plan"+(f" ({e(p['tiers'][0][2])})" if p["tiers"][0][1] in ("$0","Free") else "")+"." if p["free"] else f"No free plan is listed{(', but there is a '+e(p['trial'])) if p['trial'] else ''}. Paid plans start at ${p['start']:g} a month."
    cost=f"{n} pricing starts at ${p['start']:g} a month for paid plans"+(", with a free plan available" if p["free"] else "")+". Plans: "+"; ".join(f"{a} {b}" for a,b,c in p["tiers"])+". "+p.get("note","")+" (as of Oct 2026)"
    longs=clean_long(r.get("long"), x.get("description"))
    faq=[(f"What is {n}?"," ".join(longs)),(f"How much does {n} cost?",cost),(f"Does {n} have a free plan?",re.sub("<[^>]+>","",html.unescape(freeq))),(f"What are alternatives to {n}?",_alt_answer(x,cat,altp))]
    faq=[q for q in faq if q[1]]
    faq=_dedupe(faq)
    sec=(f'{H2}What is {e(n)}?</h2>'+"".join(f'<p style="margin:0 0 12px">{e(s)}</p>' for s in longs)
      +f'<p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">Listed in our <a href="../categories/{cs}.html">{e(cat)}</a> category.'+(f' Official site: <a href="{e(prim)}" target="_blank" rel="noopener noreferrer">{e(re.sub(r"^https?://(www\.)?","",prim).rstrip("/"))}</a>.' if str(prim).startswith("http") else "")+'</p>'
      +f'{H2}Key features</h2><ul style="margin:0 0 28px;padding-left:20px;line-height:1.7">'+"".join(f"<li>{e(f)}</li>" for f in r["features"])+"</ul>"
      +f'{H2}{e(n)} pricing</h2><p style="margin:0 0 8px">{"Free plan available. " if p["free"] else ""}Paid plans from ${p["start"]:g}/month{(". "+e(p["trial"][0].upper()+p["trial"][1:])) if p["trial"] else ""}.</p><ul style="margin:0 0 8px;padding-left:20px;line-height:1.7">{tiers}</ul><p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">{e(p.get("note",""))} Prices as of Oct 2026, from the <a href="{e(p["src"])}" target="_blank" rel="noopener noreferrer">official pricing page</a>.</p>'
      +f'{H2}{e(n)} alternatives</h2><p style="margin:0 0 28px">Similar {e(cat)} tools: {altl}. <a href="../categories/{cs}.html">Browse all {e(cat)} tools →</a></p>'
      +f'{H2}{e(n)} FAQ</h2>'+"".join(f'<details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">{e(q)}</summary><p style="margin:8px 0 0">{e(a)}</p></details>' for q,a in faq)+'<div style="margin-bottom:28px"></div>')
    offers=[{"@type":"Offer","name":f"{n} {a}","price":re.match(r"\$([\d.]+)",b).group(1) if re.match(r"\$[\d.]+",b) else None,"priceCurrency":"USD","url":p["src"]} for a,b,c in p["tiers"]]
    offers=[o for o in offers if o["price"] is not None]
    app={"@type":"SoftwareApplication","name":n,"url":prim,"description":schema_text(r["meta"]),"applicationCategory":{"krea":"MultimediaApplication"}.get(x["slug"],"DeveloperApplication" if x["audience"]=="builders" else "BusinessApplication"),"operatingSystem":"macOS" if x["slug"]=="coddo" else "Web","offers":offers}
    if not str(prim).startswith("http"): app.pop("url", None)
    fq={"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":schema_text(a)}} for q,a in faq]}
    return stamp_tool_badge(out,x),(sec,app,fq,title)

OSI_NOTE="(verified on GitHub)"
def _mdy(d):
    import datetime
    try: return datetime.date.fromisoformat(d).strftime("%b %-d, %Y")
    except Exception: return d or ""
def _facts(n,r):
    """Verified facts block (licence, repo, stars, status) and FAQ items. Only fields present in r["facts"] are shown."""
    F=r.get("facts") or {}; li=[]; fq=[]
    lic=F.get("license")
    if lic:
        li.append(("Open source",(f"Yes ({re.sub(r'^the ','',lic)})" if F.get("osi") else f"Source-available, not OSI open source: {lic}") if F.get("osi") is not False or "Proprietary" not in lic else f"No ({lic})"))
        fq.append((f"Is {n} open source?",(f"Yes. {n} is released under {lic}, according to its GitHub repository." if F.get("osi") else (f"No. {n}'s code is published under {lic}, which is not an OSI-approved open-source licence." if "Proprietary" not in lic else f"No. {n}'s GitHub repository states: {lic}."))))
    if F.get("repo"):
        st=F.get("stars"); _ck=F.get("checked")
        _rp=F["repo"].replace("https://github.com/","").strip("/").lower()
        for _g in _GH.values():  # prefer the newer daily snapshot (data/github.json) over the one-off repo_facts stars
            if (_g.get("repo") or "").lower()==_rp and _g.get("stars") and (_g.get("fetched") or "")>(_ck or ""): st=_g["stars"]; _ck=_g["fetched"]; F=dict(F,forks=None); break
        F=dict(F,checked=_ck); li.append(("GitHub",f'<a href="{e(F["repo"])}" target="_blank" rel="noopener noreferrer">{e(F["repo"].replace("https://github.com/",""))}</a>'+(f" · {st:,} stars" if st else "")+(f" · {F['forks']:,} forks" if F.get("forks") else "")+(f" (as of {_mdy(F.get('checked'))})" if st else ""),True))
    if F.get("archived"): li.append(("Status","Archived: the GitHub repository is read-only and no longer maintained"))
    if F.get("status"): li.append(("Status",F["status"]))
    return li,fq
def _pricing(n,r):
    P=r.get("pricing_v")
    if not P: return "",[],None
    tiers=P["tiers"]; ck=_mdy(P.get("checked")); src=(P.get("src") or "").strip()
    if src:
        source=f'Source: <a href="{e(src)}" target="_blank" rel="noopener noreferrer">official pricing page</a>, checked {e(ck)}. Prices change; check the source before buying.'
    else:
        source=f'Checked {e(ck)}. No live pricing page was available for this listing. Prices change; check the maker before buying.'
    html_=(f'{H2}{e(n)} pricing</h2><ul style="margin:0 0 8px;padding-left:20px;line-height:1.7">'+"".join(f"<li><strong>{e(a)}</strong>: {e(b)}{(' · '+e(c)) if c else ''}</li>" for a,b,c in tiers)+"</ul>"
        +(f'<p style="margin:0 0 8px">{e(P["note"])}</p>' if P.get("note") else "")
        +f'<p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">{source}</p>')
    plans="; ".join(f"{a}: {b}" for a,b,c in tiers)
    fq=[(f"How much does {n} cost?",f"As of {ck}, {n}'s official pricing page lists: {plans}."+(" "+P["note"] if P.get("note") else ""))]
    free=[a for a,b,c in tiers if re.match(r"(?i)^([$€£¥]0(?![\d.,])|free\b)",b)]  # any currency (Oct 19 PT: Pragor lists €0 plans)
    isfree=(f"Yes. {n} has a free option ({', '.join(free)}), according to its pricing page (checked {ck})." if P.get("free") and free else f"{n} doesn't list a free plan on its pricing page (checked {ck}). Plans: {plans}.")
    offers=[]
    for a,b,c in tiers:
        m=re.match(r"^(?:from )?\$([\d,]+(?:\.\d+)?)(?:\s*/\s*mo|/mo|/month| per month|\b)",b)
        if (m and ("/mo" in b or "month" in b or re.match(r"^\$0(?![\d.])",b.strip()))) or re.match(r"(?i)^free$",b):
            offer={"@type":"Offer","name":f"{n} {a}","price":(m.group(1).replace(",","") if m else "0"),"priceCurrency":"USD","description":b+((" · "+c) if c else "")}
            if src: offer["url"]=src
            offers.append(offer)
    return html_,fq+[("__free__",isfree)],offers

def _mcp(n,r):
    """Optional MCP server section (Oct 19 2026, RobotTraining.jobs): endpoint, transport, auth, tools and client config, only from the maker's own docs or a live tools/list."""
    M=r.get("mcp")
    if not M: return ""
    li=[("Endpoint",f'<code>{e(M["endpoint"])}</code>')]+[(k,e(M[f])) for k,f in (("Transport","transport"),("Authentication","auth"),("MCP Registry name","registry")) if M.get(f)]
    return (f'{H2}{e(n)} MCP server</h2><ul style="margin:0 0 12px;padding-left:20px;line-height:1.7">'+"".join(f"<li><strong>{k}</strong>: {v}</li>" for k,v in li)+"</ul>"
      +(f'<p style="margin:0 0 6px"><strong>Tools</strong></p><ul style="margin:0 0 12px;padding-left:20px;line-height:1.7">'+"".join(f"<li><code>{e(a)}</code>: {e(b)}</li>" for a,b in M["tools"])+"</ul>" if M.get("tools") else "")
      +(f'<p style="margin:0 0 6px">Client config (Cursor, VS Code, Claude Code and other config-file clients):</p><pre style="margin:0 0 12px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;overflow-x:auto;white-space:pre-wrap;word-break:break-all;font-size:13px"><code>{e(M["config"])}</code></pre>' if M.get("config") else "")
      +(f'<p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">Setup docs: <a href="{e(M["docs"])}" target="_blank" rel="noopener noreferrer">{e(re.sub(r"^https?://(www\.)?","",M["docs"]).rstrip("/"))}</a>. Tool list checked live on {e(r.get("updated",""))}.</p>' if M.get("docs") else '<div style="margin-bottom:28px"></div>'))

def lite(out,x,t,catslug,prim,B,r):
    """Lighter rich section (Oct 2026 enrichment): grounded description, who it's for, key features, FAQ.
    Keeps the existing About paragraph (additive) and never states pricing beyond the directory's maker-stated label."""
    n=x["name"];cat=x["category"];cs=catslug(cat);pd=x.get("pricing_detail") or x["pricing"]
    alts=sorted([y for y in t if y is not x and y["category"]==cat and "discontinu" not in (y.get("maturity","")+y["description"]).lower()],key=lambda y:(-(y.get("github_stars") or 0),y["name"].lower()))[:5]
    altl=", ".join(f'<a href="{y["slug"]}.html">{e(y["name"])}</a>' for y in alts); altp=", ".join(y["name"] for y in alts)
    pq=f"{n}'s pricing, as the maker states it: {pd}."+(" Open-source tools are free to use, though you may still pay for model API usage or a hosted plan." if re.match(r"(?i)(free, )?open[- ]?source",pd) else "")+" Check the official site for current plans."
    fli,ffq=_facts(n,r); phtml,pfq,offers=_pricing(n,r)
    isfree=[a for q,a in pfq if q=="__free__"]; pfq=[(q,a) for q,a in pfq if q!="__free__"]
    if isfree: pq=isfree[0]
    longs=clean_long(r.get("long"), x.get("description"))
    faq=[(f"What is {n}?",longs[0]),(f"Who is {n} for?",r["who"]),(f"Is {n} free?",pq)]+pfq+ffq+[tuple(q) for q in r.get("faq",[])]
    if r.get("pros") or r.get("cons"):
        bits=[]
        if r.get("pros"): bits.append("Pros: "+", ".join(r["pros"]))
        if r.get("cons"): bits.append("Cons: "+", ".join(r["cons"]))
        faq.append((f"What are the pros and cons of {n}?"," ".join(bits)))
    if r.get("setup"):
        faq.append((f"How do I set up {n}?", " ".join(f"{i+1}. {step}" for i,step in enumerate(r["setup"]))))
    _aa=_alt_answer(x,cat,altp)
    if _aa: faq.append((f"What are alternatives to {n}?",_aa))
    hst=re.sub(r"^https?://(www\.)?","",prim).rstrip("/")
    faq=_dedupe(faq)
    sec=(f'{H2}What is {e(n)}?</h2>'+"".join(f'<p style="margin:0 0 12px">{e(p)}</p>' for p in longs)
      +(f'<p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">Sources: '+", ".join(f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">{e(re.sub(r"^https?://(www\.)?","",u).rstrip("/")[:70])}</a>' for u in r["sources"])+f' and our directory listing, checked {e(r.get("updated",""))}.</p>' if r.get("cite") else f'<p class="muted" style="margin:0 0 28px;overflow-wrap:anywhere">Sources: the official {"README" if r.get("src_kind")=="README" else "site"} and our directory listing, checked {e(r.get("updated",""))}.'+(f' Official site: <a href="{e(prim)}" target="_blank" rel="noopener noreferrer">{e(hst)}</a>.' if str(prim).startswith("http") else "")+'</p>')
      +(('<p style="margin:-12px 0 28px">If you are choosing n8n against Zapier, Make, or a code runtime, read <a href="../guides/how-to-automate-workflows-with-ai-agents.html">how to automate workflows with AI agents</a>.</p>') if x["slug"]=="n8n" else "")
      +f'{H2}Who is {e(n)} for?</h2><p style="margin:0 0 28px">{e(r["who"])}</p>'
      +(f'{H2}Pros and cons</h2>'
        +(f'<p style="margin:0 0 6px"><strong>Pros</strong></p><ul style="margin:0 0 12px;padding-left:20px;line-height:1.7">{"".join(f"<li>{e(s)}</li>" for s in r["pros"])}</ul>' if r.get("pros") else "")
        +(f'<p style="margin:0 0 6px"><strong>Cons</strong></p><ul style="margin:0 0 28px;padding-left:20px;line-height:1.7">{"".join(f"<li>{e(s)}</li>" for s in r["cons"])}</ul>' if r.get("cons") else '<div style="margin-bottom:28px"></div>')
        if r.get("pros") or r.get("cons") else "")
      +(f'{H2}Setup</h2><ol style="margin:0 0 {12 if r.get("needs_model") else 28}px;padding-left:20px;line-height:1.7">{"".join(f"<li>{e(s)}</li>" for s in r["setup"])}</ol>' + (quality_picks.model_note() if r.get("needs_model") else "") if r.get("setup") else "")
      +(f'{H2}{e(n)} at a glance</h2><ul style="margin:0 0 28px;padding-left:20px;line-height:1.7;overflow-wrap:anywhere">'+"".join(f"<li><strong>{e(k)}</strong>: {v[0] if isinstance(v,tuple) else (v if len(it)>2 else e(v))}</li>" for it in fli for k,v in [(it[0],it[1])])+"</ul>" if fli else "")
      +(f'{H2}Key features</h2><ul style="margin:0 0 28px;padding-left:20px;line-height:1.7">'+"".join(f"<li>{e(f)}</li>" for f in r["features"])+"</ul>" if r.get("features") else "")+_mcp(n,r)+phtml
      +(f'{H2}{e(n)} alternatives</h2><p style="margin:0 0 28px">Similar {e(cat)} tools: {altl}. <a href="../categories/{cs}.html">Browse all {e(cat)} tools →</a></p>' if r.get("show_alts") and altl else "")
      +f'{H2}{e(n)} FAQ</h2>'+"".join(f'<details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">{e(q)}</summary><p style="margin:8px 0 0">{e(a)}</p></details>' for q,a in faq)+'<div style="margin-bottom:28px"></div>')
    app={"@type":"SoftwareApplication","name":n,"url":prim,"description":schema_text(" ".join(longs))[:500],"applicationCategory":{"krea":"MultimediaApplication"}.get(x["slug"],"DeveloperApplication" if x["audience"]=="builders" else "BusinessApplication"),"applicationSubCategory":cat}
    if not str(prim).startswith("http"): app.pop("url", None)
    # Offer only when the price is verified: official pricing page tiers, or a verified OSI open-source licence (free to use)
    F=r.get("facts") or {}
    if offers: app["offers"]=offers
    elif F.get("osi") and F.get("license") and not F.get("archived"): app["offers"]={"@type":"Offer","price":"0","priceCurrency":"USD","description":"Open source ("+re.sub(r"^the ","",F["license"])+")"}
    if F.get("repo"): app["sameAs"]=F["repo"]
    if r.get("features"): app["featureList"]=r["features"]
    fq={"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":schema_text(a)}} for q,a in faq]}
    return out,(sec,app,fq,f"{n}: what it does, pricing and alternatives","lite")


# ---- Auto facts layer (Oct 18 2026): tools without a tool_rich.json entry still get an at-a-glance box, FAQ and
# FAQPage/SoftwareApplication JSON-LD, built ONLY from verified data: the directory listing (link-checked), the GitHub
# snapshot (data/github.json) and the licence file read from the repo (data/repo_facts.json). Pricing is never inferred:
# the maker-stated label is shown, and "See site" means we have not verified it.
_RF=json.load(open("data/repo_facts.json")) if os.path.exists("data/repo_facts.json") else {}
_GH=json.load(open("data/github.json")) if os.path.exists("data/github.json") else {}
def auto(out,x,t,catslug,prim,B):
    n=x["name"];cat=x["category"];cs=catslug(cat);pd=(x.get("pricing_detail") or x["pricing"]).strip()
    g=_GH.get(x["slug"]) or {}; rf=_RF.get(x["slug"]) or {}
    repo=("https://github.com/"+g["repo"]) if g.get("repo") else (x.get("github") or "")
    if repo and "github.com/" not in repo: repo=""
    hst=re.sub(r"^https?://(www\.)?","",prim).rstrip("/")
    unk=pd.lower() in ("see site","unknown","")
    stars=g.get("stars") if g.get("stars") is not None else x.get("github_stars")
    lic=rf.get("license"); osi=rf.get("osi")
    aud="Developers and teams building with AI agents" if x["audience"]=="builders" else "People and teams who want a ready-to-use AI product"
    li=[("Category",f'<a href="../categories/{cs}.html">{e(cat[:1].upper()+cat[1:])}</a>'),("Built for",e(aud)),
        ("Pricing",e("Not verified yet: see the official site" if unk else pd+" (as the maker states it)"))]
    if lic: li.append(("Licence",e(re.sub(r"^the ","",lic))+(" (OSI-approved open source)" if osi else "")))
    if repo:
        rp=repo.replace("https://github.com/","").strip("/")
        li.append(("GitHub",f'<a href="{e(repo)}" target="_blank" rel="noopener noreferrer">{e(rp)}</a>'+(f" · {stars:,} stars" if stars else "")+(f" (as of {_mdy(g.get('fetched') or x.get('stars_checked') or x.get('verified'))})" if stars else "")))
    if g.get("release_tag"): li.append(("Latest release",e((g["release_tag"] if len(g["release_tag"])<=40 else g["release_tag"][:39]+"…")+", "+_mdy(g.get("release_date")))))
    if g.get("pushed"): li.append(("Last commit",e(_mdy(g["pushed"]))))
    if g.get("archived"): li.append(("Status","Archived: the GitHub repository is read-only"))
    if str(prim).startswith("http"): li.append(("Official site",f'<a href="{e(prim)}" target="_blank" rel="noopener noreferrer">{e(hst)}</a>'))
    if x.get("added"): li.append(("Listed on AgentScout",e(_mdy(x["added"]))))
    alts=sorted([y for y in t if y is not x and y["category"]==cat and "discontinu" not in (y.get("maturity","")+y["description"]).lower()],key=lambda y:(-(y.get("github_stars") or 0),y["name"].lower()))[:5]
    altp=", ".join(y["name"] for y in alts)
    if unk: cost=f"AgentScout hasn't verified {n}'s pricing yet, so we don't list a price."+(f" Check the official site ({hst}) for current plans." if hst else " Check the maker for current plans.")
    else: cost=f"{n}'s pricing, as the maker states it: {pd}."+(" Open-source tools are free to use, though you may still pay for model API usage or a hosted plan." if re.match(r"(?i)(free, )?open[- ]?(source|weights)",pd) else "")+" Check the official site for current plans."
    faq=[(f"What is {n}?",x["description"]),(f"How much does {n} cost?",cost)]
    if lic and osi: faq.append((f"Is {n} open source?",f"Yes. {n}'s GitHub repository is published under {lic}, according to the licence file in the repo."))
    elif lic: faq.append((f"Is {n} open source?",f"{n}'s code is published under {lic}. Check the licence terms before commercial use."))
    if repo: faq.append((f"Where can I find {n}'s source code?",f"On GitHub at {repo.replace('https://github.com/','')}"+(f", which had {stars:,} stars as of {_mdy(g.get('fetched') or x.get('verified'))}" if stars else "")+(f". The latest release is {g['release_tag']} ({_mdy(g.get('release_date'))})." if g.get("release_tag") else ".")))
    _aa=_alt_answer(x,cat,altp)
    if _aa: faq.append((f"What are alternatives to {n}?",_aa))
    faq=_dedupe(faq)
    sec=(f'{H2}{e(n)} at a glance</h2><ul style="margin:0 0 28px;padding-left:20px;line-height:1.7;overflow-wrap:anywhere">'+"".join(f"<li><strong>{e(k)}</strong>: {v}</li>" for k,v in li)+"</ul>"
      +f'{H2}{e(n)} FAQ</h2>'+"".join(f'<details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">{e(q)}</summary><p style="margin:8px 0 0">{e(a)}</p></details>' for q,a in faq)
      +f'<p class="muted" style="margin:10px 0 28px">Facts from our link-checked listing{", the GitHub repository" if repo else ""} and the official site. See something wrong? <a href="../submit.html?type=update&amp;tool={x["slug"]}" rel="nofollow">Suggest an edit</a>.</p>')
    app={"@type":"SoftwareApplication","name":n,"url":prim,"description":schema_text(x["description"]),"applicationCategory":{"krea":"MultimediaApplication"}.get(x["slug"],"DeveloperApplication" if x["audience"]=="builders" else "BusinessApplication"),"applicationSubCategory":cat}
    if not str(prim).startswith("http"): app.pop("url", None)
    if osi and lic and not g.get("archived"): app["offers"]={"@type":"Offer","price":"0","priceCurrency":"USD","description":"Open source ("+re.sub(r"^the ","",lic)+")"}
    if repo: app["sameAs"]=repo
    if g.get("release_tag") and len(g["release_tag"])<=40: app["softwareVersion"]=g["release_tag"]
    fq={"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":schema_text(a)}} for q,a in faq]}
    return out,(sec,app,fq,f"{n}: what it does, pricing and alternatives","lite")
