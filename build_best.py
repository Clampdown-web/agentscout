"""Ranked 'best of' list pages in best/ (Oct 2026 batch) + the best/ hub. Called from build_extras.build().
Ranking uses only directory data: GitHub stars as tracked on each listing, or listing maturity. No invented ratings."""
import re,os,glob,datetime,collections
import build_extras as X
B=X.B; e=X.e
OS={"Open source","Open source + cloud"}
MAT=lambda x:0 if x["maturity"].startswith("Mature") else 1 if x["maturity"].startswith("Active") else 2
def live(x): return "iscontinued" not in x["maturity"]
# slug, h1/title stem, filter, ranking ("stars"|"maturity"), cap, intro, see-also html
PAGES=[
("ai-coding-agents","Best AI Coding Agents",lambda x:x["category"]=="coding","stars",20,
 "AI coding agents, AI editors and CLI coding tools that write, edit and review code for you.",
 '<a href="cursor-alternatives.html">Grok Build (formerly Cursor) alternatives</a> · <a href="../tasks/writing-code.html">AI agents for writing code</a> · <a href="../tasks/terminal-coding.html">Coding in the terminal</a>'),
("ai-agent-frameworks","Best AI Agent Frameworks",lambda x:x["category"]=="frameworks","stars",20,
 "Frameworks, SDKs and harnesses developers use to build their own AI agents.",
 '<a href="../tasks/building-ai-agents.html">AI agents for building AI agents</a> · <a href="../tasks/multi-agent-systems.html">Multi-agent systems</a>'),
("ai-browser-agents","Best AI Browser Agents",lambda x:x["category"]=="browser/computer use","stars",20,
 "Agents and libraries that browse websites, fill in forms and control a computer the way a person would.",
 '<a href="../tasks/browsing-the-web.html">AI agents for browsing the web</a> · <a href="../tasks/computer-use.html">Controlling a computer</a> · <a href="../guides/how-to-choose-a-browser-for-ai-agents.html">How to choose a browser for AI agents</a>'),
("open-source-mcp-servers","Best Open-Source MCP Servers",lambda x:x["category"]=="MCP servers" and x["pricing"] in OS,"stars",25,
 "Open-source MCP servers and MCP infrastructure you can run yourself and connect to Claude Code, Cursor, Codex and other MCP clients.",
 '<a href="../categories/mcp-servers.html">All MCP servers</a> · <a href="../categories/agent-infra.html">Agent infra</a> · <a href="mcp-servers-for-claude-code.html">for Claude Code</a> · <a href="mcp-servers-for-cursor.html">for Grok Build</a> · <a href="mcp-servers-for-codex.html">for Codex</a>'),
("most-starred-open-source-ai-agents","Most-Starred Open-Source AI Agent Projects",lambda x:x["pricing"] in OS|{"Open weights","Open standard"},"stars",25,
 "The open-source AI agent projects in our directory with the most GitHub stars, across every category.",
 '<a href="../tasks/open-source-agents.html">Open-source agents by task</a> · <a href="self-hosted-ai-agents.html">Self-hosted AI agents</a>'),
("self-hosted-ai-agents","Best Self-Hosted AI Agents",lambda x:x["audience"]=="ready to use" and x["pricing"] in OS,"stars",20,
 "Ready-to-use AI agent apps that are open source, so you can run them on your own computer or server instead of only in someone else's cloud.",
 '<a href="../tasks/running-agents-locally.html">AI agents for running agents locally</a> · <a href="free-ai-agents.html">Free AI agents (free plans)</a>'),
("free-ai-agents","Best Free AI Agents (Free Plans)",lambda x:x["audience"]=="ready to use" and x["pricing"]=="Freemium","maturity",20,
 "Ready-to-use AI agents whose makers list a free plan (freemium), so you can try them before paying.",
 '<a href="self-hosted-ai-agents.html">Self-hosted AI agents (open source)</a> · <a href="personal-ai-agents.html">Personal AI agents</a>'),
("no-code-ai-agent-builders","Best No-Code AI Agent Builders",lambda x:x["category"] in ("no-code builders","app builders"),"stars",20,
 "Visual, drag-and-drop and prompt-to-app builders for making AI agents and apps without writing code.",
 '<a href="../tasks/building-apps-without-code.html">Building apps without code</a> · <a href="../tasks/automating-workflows.html">Automating workflows</a> · <a href="../guides/how-to-automate-workflows-with-ai-agents.html">How to automate workflows with AI agents</a>'),
("ai-voice-agent-platforms","Best AI Voice Agent Platforms",lambda x:x["category"]=="voice","maturity",25,
 "Platforms and open-source frameworks for building AI voice agents that talk, listen and handle phone calls.",
 '<a href="../tasks/building-voice-agents.html">Building voice agents</a> · <a href="../tasks/phone-calls.html">Handling phone calls</a> · <a href="../compare/livekit-agents-vs-pipecat.html">LiveKit Agents vs Pipecat</a>'),
# best/ai-vision-tools removed Oct 18 2026: same tools as categories/vision (redirect in redirects.json)
("ai-agent-observability-tools","Best AI Agent Observability & Eval Tools",lambda x:x["category"]=="evals & observability","stars",20,
 "Tracing, evaluation, guardrail and monitoring tools for seeing what your AI agents do and checking that they work.",
 '<a href="../tasks/monitoring-agents.html">Monitoring agents in production</a> · <a href="../tasks/evaluating-agents.html">Evaluating agents</a> · <a href="../compare/langfuse-vs-langsmith.html">Langfuse vs LangSmith</a>'),
("personal-ai-agents","Best Personal AI Agents",lambda x:x["category"]=="personal agents","stars",20,
 "Personal AI agents and assistants that work for you directly: chat apps, desktop assistants and always-on helpers.",
 '<a href="../tasks/personal-assistants.html">AI agents for personal assistance</a> · <a href="../tasks/chat-apps.html">Agents in chat apps</a>'),
("ai-business-agents","Best AI Agents for Business Teams",lambda x:x["category"]=="business agents","maturity",20,
 "Ready-made AI agents for business work: operations, finance, support, sales and back-office tasks.",
 '<a href="../tasks/business-automation.html">Running business operations</a> · <a href="../categories/customer-support.html">Customer support category</a> · <a href="../categories/sales-marketing.html">Sales &amp; marketing category</a> · <a href="../guides/how-to-choose-ai-agents-for-your-business.html">How to choose AI agents for your business</a>'),
("crypto-ai-agents","Best Crypto AI Agents",lambda x:x["category"]=="crypto","maturity",20,
 "AI agents, MCP servers and toolkits for crypto: on-chain data, wallets, DeFi and research. None of this is financial advice.",
 '<a href="../tasks/crypto-and-wallets.html">Crypto and wallets</a> · <a href="../tasks/trading.html">Trading</a> · <a href="../tasks/smart-contract-security.html">Smart contract security</a>'),
("open-source-browser-automation-agents","Best Open-Source Browser Automation Agents",lambda x:x["pricing"] in OS and (x["category"]=="browser/computer use" or any(u in ("browser automation","computer use","web scraping","browser & web") for u in x.get("use_cases",[]))),"stars",25,
 "Open-source browser automation, web-scraping and computer-use agents with public GitHub repositories that you can inspect, self-host or run locally.",
 '<a href="ai-browser-agents.html">All AI browser agents</a> · <a href="../tasks/browsing-the-web.html">Browsing the web</a> · <a href="../tasks/computer-use.html">Controlling a computer</a> · <a href="../guides/how-to-choose-a-browser-for-ai-agents.html">How to choose a browser for AI agents</a>'),
("local-offline-ai-agents","Best Local & Offline AI Agents",lambda x:x["pricing"] in OS|{"Free","Freemium","Open weights"} and (x["category"]=="models & local runtimes" or any(u in ("local models","offline","privacy") for u in x.get("use_cases",[])) or bool(re.search(r"\b(offline|on-device|local-first|runs locally|local llm|ollama|gguf|llama\.cpp|mlx)\b",(x.get("description","")+" "+" ".join(x.get("use_cases",[]))).lower()))),"stars",25,
 "AI agents, desktop coding assistants and local LLM runtimes that can run on your own machine or offline without sending data to a third-party cloud.",
 '<a href="../categories/models-local-runtimes.html">Models &amp; local runtimes</a> · <a href="self-hosted-ai-agents.html">Self-hosted AI agents</a> · <a href="../tasks/running-agents-locally.html">Running agents locally</a>'),
# best/ai-productivity-tools removed Oct 18 2026: same tools as categories/productivity (redirect in redirects.json)
# ai-agent-memory-rag-tools removed Oct 18 2026: duplicated categories/memory-rag (redirect in redirects.json)
# best/ai-agent-security-tools removed Oct 18 2026: same tools as categories/security-governance (redirect in redirects.json)
# best/ai-sales-marketing-agents removed Oct 18 2026: same tools as categories/sales-marketing (redirect in redirects.json)
("ai-customer-support-agents","Best AI Customer Support Agents",lambda x:x["category"]=="customer support","maturity",20,
 "AI agents and platforms that answer customer questions, resolve support tickets and hand off to a person when needed.",
 '<a href="../categories/customer-support.html">Customer support category</a> · <a href="../for/customer-support-teams.html">AI agents for customer support teams</a> · <a href="ai-business-agents.html">AI agents for business teams</a> · <a href="../guides/how-to-choose-ai-agents-for-your-business.html">How to choose AI agents for your business</a>'),  # restored as a real best-of page Oct 29 2026 (owner-approved)
# best/local-ai-models-and-runtimes removed Oct 18 2026: same tools as categories/models-local-runtimes (redirect in redirects.json)
]
OLD=[("mcp-servers-for-claude-code","Best MCP servers for Claude Code"),("mcp-servers-for-cursor","Best MCP servers for Grok Build (formerly Cursor)"),("mcp-servers-for-codex","Best MCP servers for Codex"),("cursor-alternatives","Grok Build (formerly Cursor) alternatives")]
def rank(items,how):
    st=lambda x:-(x.get("github_stars") or 0)
    has=lambda x:x.get("github_stars") is None
    if how=="stars": return sorted(items,key=lambda x:(has(x),st(x),x["name"].lower()))
    return sorted(items,key=lambda x:(MAT(x),has(x),st(x),x["name"].lower()))
def method(how,asof,slug=""):
    if slug=="most-starred-open-source-ai-agents": return f"Ranked by GitHub stars as recorded on each AgentScout listing (link checks {asof}). Tools without a tracked public repo come after, in alphabetical order. Stars measure developer popularity, not quality or fit for your job, so read each listing before you choose. No paid placements."
    if how=="stars": return f"Our picks first, then sorted by GitHub stars as recorded on each AgentScout listing (link checks {asof}). Tools without a tracked public repo come after, in alphabetical order. Stars measure developer popularity, not quality or fit for your job, so read each listing before you choose. No paid placements."
    return "Most tools here are commercial products without public GitHub repos, so we rank by the maturity stated on each listing: Mature first, then Active, then newer launches. Within each group, tools with more tracked GitHub stars come first, then alphabetical order. This is not a quality score. No paid placements."
def item(i,x):
    gs=f'<span class="b">★ {x["github_stars"]:,} GitHub stars</span>' if x.get("github_stars") is not None else ""
    attrs=health=""
    if x.get("category")=="MCP servers":
        m=X._mrr(); attrs=m.responds_attrs(x["slug"]); health=m.badge_html_for(x["slug"])
    return (f'<li class="card tile"{attrs} style="list-style:none"><a class="stretch" href="../tools/{x["slug"]}.html" aria-label="{e(x["name"])}"></a><div class="ct">{X.ico(x)}<div class="tn"><h3>{i}. {e(x["name"])}</h3><div class="badges">'
            f'<a class="b cat has-cico" href="../categories/{X.catslug(x["category"])}.html">{X.cico(x["category"])}{e(x["category"])}</a><span class="b">{e(x["pricing"])}</span>{health}{gs}{X.sponsored_badge(x["slug"])}</div></div></div>'
            f'<p class="hook">{e(x["description"])}</p><p class="muted" style="font-size:12.5px;flex:0">Pricing (as stated): {e(x.get("pricing_detail") or x["pricing"])} · {e(x["maturity"])}</p></li>')
def page(t,P,asof):
    s,h,f,how,cap,intro,see=P
    allm=[x for x in t if f(x) and live(x)]; items=rank(allm,how)[:cap]
    path=f"best/{s}.html"; canon=B+path; title=f"{h} in 2026 · AgentScout"
    top=", ".join(x["name"] for x in items[:3])
    desc=f"{h} in 2026: top {len(items)} from AgentScout's link-checked directory, including {top}. Ranking method stated; pricing as makers state it."
    if len(desc)>158: desc=f"{h} (2026): top {len(items)}, including {top}. Ranking method stated; pricing as stated."[:158]
    cats=collections.Counter(x["category"] for x in allm).most_common()
    catl="".join(f'<a class="b uc has-cico" href="../categories/{X.catslug(c)}.html">{X.cico(c)}{e(c)} ({n:,})</a>' for c,n in cats)
    more=f"the top {len(items):,} of {len(allm):,} matching tools" if len(allm)>len(items) else f"all {len(items):,} matching tools"
    mcp_list=bool(items) and all(x.get("category")=="MCP servers" for x in items)
    bar=attr=""
    if mcp_list:
        m=X._mrr(); bar=m.responds_bar()+m.responds_script("../"); attr=" data-responds-list"
    related=[p.strip() for p in re.split(r"\s*·\s*", see) if "<a " in p]
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
        {"@type":"ItemList","name":h,"itemListOrder":"https://schema.org/ItemListOrderDescending","numberOfItems":len(items),"itemListElement":[{"@type":"ListItem","position":i+1,"name":x["name"],"url":f"{B}tools/{x['slug']}.html"} for i,x in enumerate(items)]},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Best lists","item":B+"best/"},{"@type":"ListItem","position":3,"name":h,"item":canon}]}]}
    body=(f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Best lists</a> / {e(h)}</div><section class="calm"><h1 style="text-align:left">{e(h)} (2026)</h1>'
          f'<p class="lede" style="margin-left:0;text-align:left">{e(intro)} Below are {more} in the AgentScout directory, ranked.</p>'
          f'<p class="muted" style="margin:0 0 18px"><strong>How we ranked:</strong> {method(how,asof,s)}</p>'
          f'{bar}<ol class="grid" data-pg{attr} style="padding:0;margin:0">{"".join(item(i+1,x) for i,x in enumerate(items))}</ol>'
          f'<h2 style="font-size:16px;margin:32px 0 10px">Browse by category</h2><div class="badges">{catl}</div>'
          f'<h2 style="font-size:16px;margin:24px 0 8px">Related</h2><ul class="guide-list">{"".join(f"<li>{a}</li>" for a in related)}</ul>'
          f'<p style="margin-top:12px"><a href="./">All best lists →</a></p>'
          f'{X.sponsored_slot_html(t, "../", f)}'
          f'<p class="disclose">Facts come from our directory listings; pricing is as each maker states it and GitHub stars are as recorded on each listing. Our rankings are never paid, and sponsored spots are always labeled. Check official sites before you choose.</p></section>')
    open(path,"w").write(X.shell("../",title,desc,canon,body,ld)); return canon,h,len(items)
def hub(t,made,alt=()):
    canon=B+"best/"; title="Best AI Agent Tools Lists (2026) · AgentScout"
    desc=f"{len(made)+len(OLD)} ranked and curated best-of lists from AgentScout: coding agents, agent frameworks, MCP servers, browser, voice, crypto and free AI agents."
    tiles="".join(f'<a class="card" href="{s}.html"><div class="ct"><h3>{e(h)}</h3></div><p>Top {n}, ranked</p></a>' for _,h,n,s in made)
    old="".join(f'<a class="card" href="{s}.html"><div class="ct"><h3>{e(h)}</h3></div><p>Curated list</p></a>' for s,h in OLD)
    old+='<a class="card" href="best-mcp-servers-2026.html"><div class="ct"><h3>Best MCP servers 2026</h3></div><p>Our picks first, then sorted by GitHub stars, live status from status.json</p></a>'
    old+='<a class="card" href="mcp-server-directories.html"><div class="ct"><h3>Best MCP server directories</h3></div><p>Glama, PulseMCP, Smithery and the rest</p></a>'
    import build_tasks as _bt
    _sh=_bt.start_here_html("best")
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon,"hasPart":[{"@type":"WebPage","name":h,"url":u} for u,h,_,_ in made]+[{"@type":"WebPage","name":h,"url":f"{B}best/{s}.html"} for s,h in OLD]},{"@type":"VideoObject","name":"Top 6 Trending AI Agent & MCP Stacks Benchmark Overview","description":"Animated benchmark and adoption overview across coding agents, browser automation and Model Context Protocol (MCP) servers on AgentScout.","thumbnailUrl":B+"assets/animations/agentscout-radar-infographic-poster.webp","contentUrl":B+"assets/animations/agentscout-radar-infographic.mp4","uploadDate":"2026-10-26T17:00:00-07:00","duration":"PT20S"}]}
    body=(f'<div class="crumb"><a href="../">AgentScout</a> / Best lists</div><section class="calm"><h1 style="text-align:left">Best AI agent tools lists (2026)</h1>'
          f'<p class="lede" style="margin-left:0;text-align:left">Ranked lists built from the AgentScout directory. Each list says how it is ranked (GitHub stars or listing maturity). We use no invented scores and sell no placements.</p>'
          f'{_sh}'
          f'<ul class="guide-list"><li><a href="../tasks/">AI agents by task</a></li><li><a href="../categories/">All categories</a></li><li><a href="../compare/">Comparisons</a></li></ul>'
          f'<figure style="margin:18px 0 24px;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--soft)"><video autoplay loop muted playsinline preload="metadata" poster="../assets/animations/agentscout-radar-infographic-poster.webp" style="display:block;width:100%;height:auto;max-width:100%"><source src="../assets/animations/agentscout-radar-infographic.mp4" type="video/mp4"></video></figure>'
          f'<h2 style="font-size:16px;margin:24px 0 10px">Ranked lists</h2><div class="grid" data-pg>{tiles}</div><h2 style="font-size:16px;margin:32px 0 10px">MCP and coding guides</h2><div class="grid" data-pg>{old}</div>'
          +(f'<h2 id="alternatives" style="font-size:16px;margin:32px 0 10px">Tool alternatives ({len(alt)})</h2><div class="badges">'+"".join(f'<a class="b uc" href="{sl}.html">{e(x["name"])} alternatives</a>' for x,sl,_ in sorted(alt,key=lambda z:z[0]["name"].lower()))+'</div>' if alt else "")
          +'</section>')
    open("best/index.html","w").write(X.shell("../",title,desc,canon,body,ld)); return canon
def link_in(path,anchor,add,marker):
    if not os.path.exists(path): return
    s=open(path).read()
    if marker in s or anchor not in s: return
    open(path,"w").write(s.replace(anchor,anchor+add,1))
def pages(t):
    os.makedirs("best",exist_ok=True)
    asof=max(x["verified"] for x in t)
    made=[]
    for P in PAGES:
        u,h,n=page(t,P,asof); made.append((u,h,n,P[0]))
    import build_alternatives; ALT=build_alternatives.pages(t)
    urls=[hub(t,made,ALT)]+[m[0] for m in made]+[f"{B}best/{sl}.html" for _,sl,_ in ALT]
    # link from where best/ pages are already listed (additive)
    # The homepage guide list stays short. Every ranked list is linked from best/index.html.
    link_in("best/mcp-servers.html",'Guides by client: ','<a href="./">All best lists</a> · <a href="open-source-mcp-servers.html">Best open-source MCP servers</a> · ','href="open-source-mcp-servers.html"')
    link_in("best/cursor-alternatives.html",'<a href="../compare/cursor-vs-windsurf.html">Grok Build (formerly Cursor) vs Windsurf</a>','. More: <a href="ai-coding-agents.html">Best AI coding agents (ranked)</a> · <a href="./">All best lists</a>','href="ai-coding-agents.html"')
    link_in("llms.txt",f'- [Grok Build (formerly Cursor) alternatives 2026]({B}best/cursor-alternatives.html)',"\n"+f"- [All best-of lists]({B}best/)\n"+"\n".join(f"- [{h} 2026]({u})" for u,h,_,_ in made),f"]({B}best/)")
    urls.append(mcp_2026_page(t))
    import build_mcp_directories
    directory_url = build_mcp_directories.page()
    if directory_url:
        urls.append(directory_url)
    print("best-of:",len(made),"new ranked pages +hub;",len(glob.glob("best/*.html"))-1,"best pages total")
    return urls
MCP2026_CAP=25
MCP2026_RULE=("Our picks first, then sorted by GitHub stars recorded on each AgentScout listing. "
    "Servers without a tracked public star count come after those with one, then A to Z. "
    "Live, down, or not-yet-checked status and the last-checked time are copied from status.json. "
    "No paid placements.")
def _mcp_page_for(slug):
    import build_mcp_tasks as M
    for s,_,_,_,_,_,L in M.TASKS:
        if slug in L: return f"../mcp/{s}.html"
    return "../mcp/"
def _fit_desc(text):
    text=" ".join(text.split())
    if len(text)<=156: return text
    cut=text[:156]
    if " " in cut: cut=cut.rsplit(" ",1)[0]
    return cut
def mcp_2026_page(t):
    """Ranked /best/best-mcp-servers-2026.html from directory rows and status.json only."""
    import json as _json
    status=_json.load(open("status.json"))
    by={s["slug"]:s for s in status.get("servers") or []}
    pool=[x for x in t if x.get("category")=="MCP servers" and live(x) and x["slug"] in by and by[x["slug"]].get("status")]
    ranked=rank(pool,"stars")[:MCP2026_CAP]
    if not ranked: raise SystemExit("best MCP 2026: no servers with status.json rows")
    catalog=status.get("catalog") or {}
    checked=str(catalog.get("mcp_last_checked") or "")
    tz=str(catalog.get("timezone") or "")
    top=[x["name"] for x in ranked[:3]]
    title="Best MCP Servers 2026 · AgentScout"
    desc=_fit_desc(f"Best MCP servers in 2026: top {len(ranked)} by GitHub stars on AgentScout, including {', '.join(top)}. Live status from status.json.")
    if len(title)>60 or len(desc)>156: raise SystemExit(f"seo length title={len(title)} desc={len(desc)}")
    h1="Best MCP servers (2026)"
    canon=B+"best/best-mcp-servers-2026.html"
    def stars(x):
        if x.get("github_stars") is None: return "GitHub stars not tracked on the listing"
        return f'{x["github_stars"]:,} GitHub stars on the listing'
    def when(st):
        return st.get("last_checked") or "last-checked time not in status.json"
    rows=[]
    _hm=X._mrr()
    for i,(x, ) in enumerate(((x,) for x in ranked),1):
        st=by[x["slug"]]
        mcp=_mcp_page_for(x["slug"])
        rows.append(
            f'<li class="card tile"{_hm.responds_attrs(x["slug"])} style="list-style:none;min-width:0;max-width:100%">'
            f'<div class="ct">{X.ico(x)}<div class="tn"><h3>{i}. <a href="../tools/{x["slug"]}.html">{e(x["name"])}</a></h3>'
            f'<div class="badges"><span class="b">{e(x["pricing"])}</span><span class="b">{e(st["status"])}</span>{_hm.badge_html_for(x["slug"])}{X.sponsored_badge(x["slug"])}</div></div></div>'
            f'<p class="hook">{e(x["description"])}</p>'
            f'<p class="muted" style="font-size:12.5px;overflow-wrap:anywhere">{stars(x)} · Status {e(st["status"])}'
            +(f' ({e(st["detail"])})' if st.get("detail") else "")
            +f' · Checked <time datetime="{e(str(st.get("last_checked") or ""))}">{e(when(st))}</time>'
            +f' · <a href="{mcp}">MCP page</a></p></li>')
    names=", ".join(top)
    checked_bit=f"status.json last checked {checked}" + (f" ({tz})" if tz else "")
    qa=(f"The top picks on this list are {names}. "
        f"They lead {len(ranked)} MCP servers with our picks first, then sorted by GitHub stars recorded on each AgentScout listing. "
        f"{checked_bit}. No vendor paid for a position.")
    faq=[
        (f"What are the best MCP servers in 2026?",
         f"On this page, with our picks first, then sorted by GitHub stars recorded on each AgentScout listing, the top servers are {names}. "
         f"Each row's status and last-checked time are the values in status.json ({checked_bit})."),
        ("How are these MCP servers ranked?", MCP2026_RULE),
        ("Where does the live status come from?",
         f"From status.json, not from a separate estimate. {checked_bit}. "
         "A row says live, down, or not yet checked only when status.json says that."),
        ("Did anyone pay for a place on this list?",
         "No. Paid placements are not part of this ranking. Order is our picks first, then sorted by GitHub stars on the listing, then servers without a tracked star count, then A to Z."),
    ]
    import build_list_copy as _list_copy
    faq.extend(_list_copy.mcp_extra_faq())
    fq="".join(f'<h3 style="font-size:15px;margin:18px 0 4px">{e(q)}</h3><p style="margin:0">{e(a)}</p>' for q,a in faq)
    import build_status
    doc={"catalog":catalog,"servers":status.get("servers") or []}
    shown=[by[x["slug"]] for x in ranked]
    verify=build_status.panel(doc, shown, "../", "Verification")
    # panel() shortens ../mcp/status/ to status/ for pages that live in /mcp/.
    # This page is in /best/, so that relative URL 404s. Keep the /mcp/ path.
    verify=verify.replace('href="status/"', 'href="../mcp/status/"')
    share=('<div class="shareacts"><span class="sharewrap"><button type="button" class="btn sharebtn" data-share aria-label="Share this page">'
           '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
           '<path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M16 6l-4-4-4 4"/><path d="M12 2v13"/></svg>Share</button>'
           '<span class="sharecount" hidden></span></span></div>')
    body=(f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Best lists</a> / {e(h1)}</div>'
          f'<section style="padding-top:20px;text-align:left"><h1 style="text-align:left" data-pagefind-weight="10">{e(h1)}</h1>{share}'
          f'<p class="qa"><b>Quick answer:</b> {e(qa)}</p>'
          f'<p class="lede" style="margin-left:0;text-align:left">These are the top {len(ranked):,} of {len(pool):,} MCP servers in the AgentScout directory that also have a row in status.json, ranked.</p>'
          f'<p class="muted" style="margin:0 0 18px"><strong>How we ranked:</strong> {e(MCP2026_RULE)}</p>'
          f'{verify}'
          f'{_hm.responds_bar()}{_hm.responds_script("../")}<ol class="grid" data-pg data-responds-list style="padding:0;margin:0">{"".join(rows)}</ol>'
          f'<h2 style="font-size:16px;margin:32px 0 10px">FAQ</h2>{fq}'
          f'<p style="margin-top:24px">More</p><ul class="guide-list"><li><a href="./">All best lists</a></li><li><a href="../mcp/">MCP servers by task</a></li><li><a href="open-source-mcp-servers.html">Open-source MCP servers</a></li><li><a href="../categories/mcp-servers.html">All MCP servers</a></li></ul>'
          f'<p class="disclose">Stars and pricing come from each AgentScout listing. Status and check times come from status.json. Nothing else on this list is estimated.</p></section>')
    # The quick-answer links were escaped then unescaped via replace of escaped names. Rebuild qa links cleanly.
    linked=e(qa)
    for x in ranked[:3]:
        linked=linked.replace(e(x["name"]), f'<a href="../tools/{x["slug"]}.html">{e(x["name"])}</a>', 1)
    body=body.replace(f'<p class="qa"><b>Quick answer:</b> {e(qa)}', f'<p class="qa"><b>Quick answer:</b> {linked}', 1)
    # The replace above may fail because body already tried a messy replace. Set qa directly.
    body=re.sub(r'<p class="qa">.*?</p>', f'<p class="qa"><b>Quick answer:</b> {linked}</p>', body, count=1)
    ld={"@context":"https://schema.org","@graph":[
        {"@type":"CollectionPage","name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
        {"@type":"ItemList","name":h1,"itemListOrder":"https://schema.org/ItemListOrderDescending","numberOfItems":len(ranked),
         "itemListElement":[{"@type":"ListItem","position":i+1,"name":x["name"],"url":f"{B}tools/{x['slug']}.html"} for i,x in enumerate(ranked)]},
        {"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq]},
        {"@type":"BreadcrumbList","itemListElement":[
            {"@type":"ListItem","position":1,"name":"AgentScout","item":B},
            {"@type":"ListItem","position":2,"name":"Best lists","item":B+"best/"},
            {"@type":"ListItem","position":3,"name":h1,"item":canon}]}]}
    _write_best_chrome("best/best-mcp-servers-2026.html", title, desc, canon, body, ld)
    _link_mcp_2026(len(ranked))
    print(f"best MCP 2026: {len(ranked)} servers, title {len(title)} chars, description {len(desc)} chars")
    return canon
def _write_best_chrome(path, title, desc, canon, body, ld):
    donor=open("best/open-source-mcp-servers.html").read()
    donor=re.sub(r"<title>.*?</title>", f"<title>{e(title)}</title>", donor, count=1)
    donor=re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{e(desc)}">', donor, count=1)
    donor=re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{canon}">', donor, count=1)
    donor=re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{e(title)}">', donor, count=1)
    donor=re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{e(desc)}">', donor, count=1)
    donor=re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{canon}">', donor, count=1)
    donor=re.sub(r'<meta property="og:image" content="[^"]*">', '<meta property="og:image" content="https://agentscouthq.com/og.png">', donor, count=1)
    donor=re.sub(r'<meta property="og:image:alt" content="[^"]*">', f'<meta property="og:image:alt" content="{e(title)}">', donor, count=1)
    donor=re.sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{e(title)}">', donor, count=1)
    donor=re.sub(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{e(desc)}">', donor, count=1)
    donor=re.sub(r'<meta name="twitter:image" content="[^"]*">', '<meta name="twitter:image" content="https://agentscouthq.com/og.png">', donor, count=1)
    import build_tasks
    donor = build_tasks.stamp(donor)
    import json as _json
    script='<script type="application/ld+json">'+_json.dumps(ld,ensure_ascii=False).replace("</","<\\/")+'</script>'
    def repl(m):
        raw=m.group(1)
        if "ItemList" in raw or "BreadcrumbList" in raw:
            return script
        return m.group(0)
    donor=re.sub(r'<script type="application/ld\+json">(.*?)</script>', repl, donor, count=0, flags=re.S)
    donor=re.sub(r'<main class="wrap"[^>]*>.*?</main>', '<main class="wrap" data-pagefind-body>'+body+'</main>', donor, count=1, flags=re.S)
    open(path,"w").write(donor)
def _link_mcp_2026(n):
    href="best-mcp-servers-2026.html"
    card=(f'<a class="card" href="{href}"><div class="ct"><h3>Best MCP servers 2026</h3></div>'
          f'<p>Top {n}, our picks first, then sorted by GitHub stars and live status</p></a>')
    if os.path.exists("best/index.html"):
        s=open("best/index.html").read()
        if href not in s:
            anchor='<a class="card" href="cursor-alternatives.html"><div class="ct"><h3>Grok Build (formerly Cursor) alternatives</h3></div><p>Curated list</p></a>'
            if anchor in s:
                s=s.replace(anchor, anchor+card, 1)
                open("best/index.html","w").write(s)
    if os.path.exists("mcp/index.html"):
        s=open("mcp/index.html").read()
        link='<a href="../best/best-mcp-servers-2026.html">Best MCP servers 2026</a>'
        if "best-mcp-servers-2026.html" not in s and 'Open-source MCP servers</a>' in s:
            s=s.replace('Open-source MCP servers</a>', 'Open-source MCP servers</a> · '+link, 1)
            open("mcp/index.html","w").write(s)
    loc="https://agentscouthq.com/best/best-mcp-servers-2026.html"
    import build_extras as _X
    _X.sitemap_append_url(loc, "2026-10-30")
    if os.path.exists("llms.txt"):
        txt=open("llms.txt").read()
        line=f"- [Best MCP servers 2026]({loc})"
        # One llms.txt entry. build_extras and build_seo.llms_extra also emit this URL.
        if loc in txt:
            pass
        elif line not in txt:
            anchor="- [Best Open-Source MCP Servers 2026](https://agentscouthq.com/best/open-source-mcp-servers.html)"
            if anchor in txt:
                txt=txt.replace(anchor, anchor+"\n"+line, 1)
            else:
                txt=txt.rstrip()+"\n"+line+"\n"
            open("llms.txt","w").write(txt)

