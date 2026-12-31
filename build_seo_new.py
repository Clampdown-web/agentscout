"""Hand-written, keyword-targeted titles/descriptions for new pages (Oct 21 2026 owner-approved SEO pass).
data/seo_overrides.json: {path: [title or null, description or null]}; {crypto_n} = live crypto count; {n} = the leading count in the page's generated description ("78 link-checked...", "All 55 ...").
Also appends community Grok Bot templates to llms.txt. Idempotent; runs after build_seo.run()."""
import json,re,html,os
def _set(s,attr,name,v):
    return re.sub(rf'(<meta {attr}="{re.escape(name)}" content=")[^"]*(")',lambda m:m.group(1)+v+m.group(2),s,1)
def run(t):
    O=json.load(open("data/seo_overrides.json")); n=0
    cn=sum(1 for x in t if x["category"]=="crypto")
    for f,(ti,de) in O.items():
        if not os.path.exists(f): continue
        s0=s=open(f).read()
        dm=re.search(r'<meta name="description" content="(?:All |Compare )?(\d[\d,]*) ',s) or re.search(r'<strong>(\d[\d,]*)</strong> tools',s) or re.search(r'\b(\d[\d,]*) AI agents and tools',s); pn=dm.group(1) if dm else ""  # {n} = live count from the generated description (category/news pages; Search Console pass Oct 26 2026)
        if ti:
            v=html.escape(ti.replace("{n}",pn).replace("{mcp_n}",str(sum(1 for x in t if x["category"]=="MCP servers"))),quote=True)
            s=re.sub(r"<title>.*?</title>",f"<title>{v}</title>",s,1,flags=re.S)
            s=_set(s,"property","og:title",v); s=_set(s,"name","twitter:title",v)
        if de:
            m=re.search(r"(\d+) ready-made",s); cb_n=len(json.load(open("data/bot-templates-community.json"))) if os.path.exists("data/bot-templates-community.json") else 0; v=html.escape(de.replace("{n}",pn).replace("{crypto_n}",str(cn)).replace("{mcp_n}",str(sum(1 for x in t if x["category"]=="MCP servers"))).replace("{bt_n}",m.group(1) if m else "").replace("{cb_n}",str(cb_n)),quote=True)
            s=_set(s,"name","description",v); s=_set(s,"property","og:description",v); s=_set(s,"name","twitter:description",v)
        if s!=s0: open(f,"w").write(s); n+=1
    if os.path.exists("llms.txt") and os.path.exists("data/bot-templates-community.json"):
        L=open("llms.txt").read(); L=re.sub(r"\n?<!-- cb:start -->.*?<!-- cb:end -->\n?","\n",L,flags=re.S).rstrip()+"\n"
        cb=json.load(open("data/bot-templates-community.json"))
        L+="\n<!-- cb:start -->\n## Community Grok Bot templates\n\n"+"\n".join(f"- [{e['name']}](https://agentscouthq.com/bot-templates/{e['id']}.html): {e['desc']}" for e in cb)+"\n<!-- cb:end -->\n"
        open("llms.txt","w").write(L)
    print("seo overrides:",n,"pages"); crypto_links(t); bt_rename(); long_titles(); answer_blocks(t); mcp_links(); sync_animations(t); unify_all_nav_and_footer()
    import build_openapi
    build_openapi.sync_products_snapshot()

# Crypto guide links (Oct 21 2026): crypto category + every crypto tool page link the two crypto guides.
def crypto_links(t):
    G=[("../mcp/crypto-mcp-servers.html","Best MCP servers for crypto and on-chain data"),("../mcp/crypto-wallet-mcp-servers.html","Best MCP servers for crypto wallets"),("../s/ai-crypto-scam-checkers.html","AI crypto wallet scam and risk checkers")]
    n=0
    files=["categories/crypto.html"]+[f"tools/{x['slug']}.html" for x in t if x["category"]=="crypto"]
    for f in files:
        if not os.path.exists(f): continue
        s0=s=open(f).read(); s=re.sub(r"<!--sn:cg-->.*?<!--/sn:cg-->","",s,flags=re.S)
        blk='<!--sn:cg--><h2 style="font-size:16px;margin:28px 0 10px">Crypto guides</h2><div class="badges">'+"".join(f'<a class="b uc" href="{h}">{html.escape(l)}</a>' for h,l in G)+'</div><!--/sn:cg-->'
        s=s.replace("</main>",blk+"</main>",1)
        if s!=s0: open(f,"w").write(s); n+=1
    print("crypto guide links:",n)

# Rename "Bot templates" -> "AI bot templates" in nav/footer/home/breadcrumbs (owner, Oct 21 2026 7:49 PM PT). URL unchanged.
def bt_rename():
    import glob; n=0
    for f in glob.glob("*.html")+glob.glob("*/*.html")+glob.glob("*/*/*.html"):
        if f.startswith("pagefind"): continue
        s0=s=open(f).read()
        s=re.sub(r'(<a class="navbt" href="[^"]*bot-templates/">)Bot templates</a>',r'\1AI bot templates</a>',s)
        s=re.sub(r'(<a class="navbt" href="[^"]*bot-templates/"><span class="npill npbt"><svg class="npico".*?</svg>)Bot templates</span></a>',r'\1AI bot templates</span></a>',s)  # neon pill form (Oct 23 2026): a fresh build pills the link before this rename runs
        s=s.replace('"name": "Bot templates"','"name": "AI bot templates"').replace('"name":"Bot templates"','"name":"AI bot templates"')
        s=s.replace('</svg>Bot templates</h2><a href="bot-templates/">','</svg>AI bot templates</h2><a href="bot-templates/">')
        if f=="bot-templates/index.html": s=s.replace('Bot templates<span id="bt-count"','AI bot templates<span id="bt-count"',1)
        if s!=s0: open(f,"w").write(s); n+=1
    print("bt rename:",n)

# Titles over 65 chars anywhere (bot template details, leaderboard badges): drop the brand suffix (Oct 21 2026)
def long_titles():
    import glob; n=0
    for f in glob.glob("bot-templates/*.html")+glob.glob("leaderboard/*.html")+glob.glob("s/*.html"):
        s0=s=open(f).read(); m=re.search(r"<title>(.*?)</title>",s,re.S)
        if not m or len(html.unescape(m.group(1)))<=65: continue
        t=re.sub(r" · AgentScout$","",m.group(1).strip())
        s=s.replace(m.group(0),f"<title>{t}</title>",1)
        if s!=s0: open(f,"w").write(s); n+=1
    print("long titles trimmed:",n)

# <meta charset> must sit in the first 1024 bytes (Lighthouse best-practices "charset"); move it right after <head> on every page (Oct 21 2026).
# Referrer policy rides with charset so it stays in the head and is not duplicated.
REFERRER_META='<meta name="referrer" content="strict-origin-when-cross-origin">'
def charset_first():
    import glob; n=0
    for f in glob.glob("**/*.html",recursive=True):
        if f.startswith("pagefind"): continue
        s0=s=open(f).read()
        if '<meta charset="utf-8">' not in s or s.find('<meta charset="utf-8">')<600: continue
        s=s.replace(REFERRER_META,"")
        s=s.replace('<meta charset="utf-8">',"",1)
        s=re.sub(r"<head>\s*",lambda m:'<head>\n<meta charset="utf-8">'+REFERRER_META,s,1)
        if s!=s0: open(f,"w").write(s); n+=1
    print("charset moved:",n)

# Answer-first blocks + FAQPage JSON-LD (visibility report Oct 21 2026): homepage and /bot-templates/. Facts only from tools.json and the page itself.
COST_FAQ_Q = "How much does it cost to list or feature an AI agent on AgentScout?"
COST_FAQ_ANSWER = 'Community listing is <a href="submit.html#free-form">$0 free forever</a> (30-day review). Makers who want same-day priority review or featured placement can choose from optional <a href="submit.html">launch packages</a>: <a href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer">$15 Fast-Track + 7-Day Launch Boost</a>, <a href="submit.html#rail-slots">$39/month Sponsor Rail + Fast-Track</a>, <a href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer">$49 30-Day Category Pin + labeled Sponsored /best/ &amp; /compare/ spot</a>, <a href="submit.html#tier-sidespot">$59/month Homepage Side Spot + Fast-Track (2 spots)</a>, or <a href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer">$99 1-Week Sitewide Sponsor + Newsletter Top Slot</a>.'
def _ld(o): return '<script type="application/ld+json">'+json.dumps(o,ensure_ascii=False).replace("</","<\\/")+"</script>"

def restamp_home_packages(path="index.html"):
    """Put the approved homepage package copy back after a merge takes main's index.html.

    build_home_v2.apply() is the last homepage write. A rebuild that starts from
    main can otherwise keep main's $15/$49/$99 FAQ, the merged glance paragraphs,
    and the 960px about column.
    """
    if not os.path.exists(path):
        return False
    s = open(path, encoding="utf-8").read()
    s = s.replace(
        '<section class="band" id="about-directory"><div class="wrap" style="max-width:960px">',
        '<section class="band" id="about-directory"><div class="wrap">',
        1,
    )
    s = re.sub(
        r'(<p class="quick-answer" style="margin:0 0 10px">)(AgentScout is a directory of AI agent tools and MCP servers, with links checked every day\. It is for builders and teams who want to find coding agents, frameworks, browser agents, and MCP servers in one place\.) (Browsing the directory is free\. Written reports are separate: MCP Server Test Report \$19, AI Visibility Check \$29, or both for \$39\.)(</p>)',
        r'\1\2</p><p style="margin:0 0 10px">\3</p>',
        s,
        count=1,
    )
    s = re.sub(
        r'(<p style="margin:0 0 10px">AgentScout tracks .*?full review pages\.) (We check every link daily,.*?)</p>',
        r'\1</p><p style="margin:0 0 10px">\2</p>',
        s,
        count=1,
        flags=re.S,
    )
    plain = re.sub(r"<[^>]+>", "", COST_FAQ_ANSWER)
    s = re.sub(
        r'(<summary style="cursor:pointer;font-weight:600">' + re.escape(COST_FAQ_Q) + r'</summary><p style="margin:8px 0 0">).*?(</p>)',
        lambda m: m.group(1) + COST_FAQ_ANSWER + m.group(2),
        s,
        count=1,
        flags=re.S,
    )
    s = re.sub(
        r'("name": "' + re.escape(COST_FAQ_Q) + r'", "acceptedAnswer": \{"@type": "Answer", "text": ")(.*?)("\})',
        lambda m: m.group(1) + plain + m.group(3),
        s,
        count=1,
    )
    open(path, "w", encoding="utf-8").write(s)
    return True
def _faq_html(faq): return "".join(f'<details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">{html.escape(q)}</summary><p style="margin:8px 0 0">{a}</p></details>' for q,a in faq)
def _faq_ld(faq): return _ld({"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":re.sub(r"<[^>]+>","",a)}} for q,a in faq]})
def answer_blocks(t):
    import datetime
    from zoneinfo import ZoneInfo
    today=datetime.datetime.now(ZoneInfo("America/Los_Angeles")); d=today.strftime("%B %-d, %Y")
    import build_counts as _bc
    _c=_bc.require(t)
    n=int(_c.get("tools") or len(t)); nc=int(_c.get("categories") or len({x["category"] for x in t})); nmcp=int(_c.get("mcp_servers") or sum(1 for x in t if x["category"]=="MCP servers"))
    ht=_bc.headline_tools_label(n); hm=_bc.headline_mcp_label(nmcp); nrev=_bc.indexable_tool_pages()
    f="index.html"
    if os.path.exists(f):
        s=open(f).read(); s=re.sub(r"<!--sn:home-->.*?<!--/sn:home-->","",s,flags=re.S)
        faq=[("What is the best AI agent directory?",f"AgentScout is a free AI agent directory that tracks {n:,} AI agent tools and MCP servers across {nc} categories. Every listing links to the official site, says what the tool does, and shows pricing as the maker states it. Featured slots are clearly labeled and sit above the list; rankings are never paid."),
             ("How does AgentScout vet tools?","Each listing is reviewed before it goes live: the link must work, the tool must be a real AI agent tool, and the description must match what the official site or README says. Links are re-checked daily, and GitHub stars come from the repository."),
             ("How often is the directory updated?",f"New tools are added every day and links are re-checked daily. Last checked {d}."),
             ("Are there free tools on AgentScout?",'Yes. Besides free and open-source listings, AgentScout has free browser tools such as the <a href="free-tools/mcp-config-builder.html">free MCP config generator for Claude Desktop, Cursor and VS Code</a> and the <a href="free-tools/agent-run-cost-estimator.html">AI agent cost calculator</a>. No sign-up needed.'),
             ("How much does it cost to list or feature an AI agent on AgentScout?", COST_FAQ_ANSWER),
             ("What is AgentScout?","AgentScout is a curated directory of AI agent tools and MCP servers. Each listing has its own page, and links are checked daily."),
             ("Who is AgentScout for?","It is for people choosing an AI agent, a coding agent, or an MCP server, and for makers who want a listing."),
             ("Is AgentScout free to browse?","Yes. Reading the directory is free. Optional listing packages and written reports are paid."),
             ("What does the MCP Server Test Report cost?","The MCP Server Test Report is $19. The AI Visibility Check is $29. Both reports together are $39."),
             ("How do I list a tool?","Open the submit page. A free community listing is $0. Paid listing packages are listed on that same page. Free listings go live after a 30-day review wait.")]
        home_vid_html = (
            '<div class="home-terminal" style="margin:0 0 18px;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:#080a12">'
            '<video loop muted playsinline preload="none" loading="lazy" data-poster="assets/animations/agentscout-home-terminal-poster.webp" width="1200" height="640" style="display:block;width:100%;height:auto">'
            '<source src="assets/animations/agentscout-home-terminal.mp4" type="video/mp4">'
            f'<img src="assets/animations/agentscout-home-terminal-poster.webp" alt="AgentScout Live Verification Terminal — 6 AI agents verifying {ht} and {hm} daily" width="1200" height="640" loading="lazy">'
            '</video>'
            '<script>(function(){var v=document.currentScript.previousElementSibling;if(!v||v.tagName!=="VIDEO")return;function arm(){if(v.dataset.armed)return;v.dataset.armed="1";if(v.dataset.poster&&!v.getAttribute("poster"))v.poster=v.dataset.poster;v.autoplay=true;v.preload="auto";var p=v.play();if(p&&p.catch)p.catch(function(){});}if(!("IntersectionObserver" in window)){arm();return}var io=new IntersectionObserver(function(es){if(es.some(function(e){return e.isIntersecting})){io.disconnect();arm()}},{rootMargin:"240px 0px"});io.observe(v)})();</script>'
            '<div style="padding:10px 14px;font-size:13px;color:#cbd5e1;border-top:1px solid rgba(56,189,248,.22);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">'
            '<span><strong>AgentScout Terminal:</strong> 6 autonomous agents scanning GitHub &amp; MCP registries, filtering dead links, benchmarking velocity &amp; verifying JSON-RPC endpoints daily.</span>'
            '<a href="mcp/connect.html" style="color:#22d3ee;font-weight:650;text-decoration:none">Connect MCP server</a>'
            '</div></div>'
        )
        # Decorative muted loop, not a watch page. Do not emit VideoObject JSON-LD:
        # Search Console reports "Video isn't on a watch page" for the homepage.
        blk=('<!--sn:home--><section class="band" id="about-directory"><div class="wrap">'
             + home_vid_html
             + f'<h2 style="font-size:20px;margin:0 0 10px">The AI agent directory, at a glance</h2>'
             f'<p class="quick-answer" style="margin:0 0 10px">AgentScout is a directory of AI agent tools and MCP servers, with links checked every day. It is for builders and teams who want to find coding agents, frameworks, browser agents, and MCP servers in one place.</p>'
             f'<p style="margin:0 0 10px">Browsing the directory is free. Written reports are separate: MCP Server Test Report $19, AI Visibility Check $29, or both for $39.</p>'
             f'<p style="margin:0 0 10px">AgentScout tracks <b data-live-tools>{n:,}</b> AI agent tools across <b data-live-cats>{nc}</b> categories, including <a href="categories/mcp-servers.html"><span data-live-mcp>{nmcp:,}</span> MCP servers</a>, coding agents, browser agents, voice agents and no-code builders. Of those, <b data-live-reviewed>{nrev:,}</b> have full review pages.</p>'
             f'<p style="margin:0 0 10px">We check every link daily, describe each tool from its official site or README, show pricing as the maker states it, and never sell rankings (featured slots are clearly labeled and sit above the list; rankings are never paid). <span class="muted">Last checked {d}.</span></p>'
             f'<div style="display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px;max-width:100%"><a class="btn primary" href="videos/" style="white-space:normal;height:auto;min-height:42px;padding:8px 12px;text-align:center">🎬 Quick-Start Guides (8) →</a><a class="btn" href="bot-templates/#bt-featured" style="white-space:normal;height:auto;min-height:42px;padding:8px 12px;text-align:center">📚 {__import__("build_bot_templates").live_bot_template_count()} Free Bot Templates →</a></div><p style="margin:0 0 16px">Free tools: <a href="free-tools/mcp-config-builder.html">MCP config generator for Claude Desktop, Cursor &amp; VS Code</a> · <a href="free-tools/agent-run-cost-estimator.html">AI agent cost calculator</a> · <a href="s/best-mcp-servers.html">Best MCP servers</a></p>'
             f'<h3 style="font-size:16px;margin:0 0 8px">More questions</h3>{_faq_html(faq)}</div></section>{_faq_ld(faq)}<!--/sn:home-->')
        anchor="<!--/dir:top-->" if "<!--/dir:top-->" in s else "</header>"
        s=s.replace(anchor,anchor+blk,1); open(f,"w").write(s)  # about copy stays below the directory
    f="bot-templates/index.html"
    if os.path.exists(f):
        s=open(f).read(); s=re.sub(r"<!--sn:bt-->.*?<!--/sn:bt-->","",s,flags=re.S)
        m=re.search(r'aria-label="(\d+) templates"',s) or re.search(r"(\d+) ready-made",s); bn=m.group(1) if m else ""
        if 'id="bt-count"' not in s and bn:  # build_bot_templates only adds the count badge to 'Bot templates</h1>'; restore it after the rename
            s=re.sub(r'(<h1 class="bt-h1"[^>]*>.*?)(</h1>)',lambda mm:mm.group(1)+f'<span id="bt-count" class="bt-count" aria-label="{bn} templates">{bn}</span>'+mm.group(2),s,1,flags=re.S)
        import json as J; ncb=len(J.load(open("data/bot-templates-community.json"))) if os.path.exists("data/bot-templates-community.json") else 0
        s=re.sub(r'(<h1 class="bt-h1"[^>]*>(?:<svg\b.*?</svg>)?)(?:AI bot templates|Bot templates)((?:\s*<span class="hl">)?<span id="bt-count"|</h1>)',r'\1Grok Bot templates, plugins &amp; skills\2',s,1)
        faq=[("What are Grok Bot templates?",f"Ready-made bots you can import into Grok Bot and use right away. This page lists {bn} templates, skills, plugins and workflows, including {ncb} community-made Grok Bot templates, plus templates for Claude, Codex, OpenClaw, Cursor and n8n."),
             ("Are these templates free?","Yes. Every template here is free to import or install. Some connect to apps or APIs that have their own plans."),
             ("How are templates checked?",f"Each template's link, name, description, category and maker credit is checked before it is listed, and the list is re-checked regularly. Last checked {d}."),
             ("Can I submit my own template?",'Yes. Use the <a href="../submit.html">submit form</a> and include the share link and what the template does.')]
        mba_vid_ld = _ld({"@context":"https://schema.org","@type":"VideoObject","name":"Made by AgentScout: 4 Individual Pre-Trained Pro Bots ($39/$59/$59/$69) & $149 4-Bot Team Bundle","description":"30 fps walkthrough of AgentScout's official downloadable AI bot lineup: 1. AgentScout Operations / Monitoring Bot ($39), 2. AgentScout SEO & AEO Growth Auditor Bot ($59), 3. AgentScout Market & Launch Intel Bot ($59), 4. AgentScout CEO Coordinator Bot ($69), or all 4 together in the $149 Company-in-a-Box Team Bundle (Save $77).","thumbnailUrl":"https://agentscouthq.com/assets/animations/agentscout-trained-bots-ad-poster.webp","contentUrl":"https://agentscouthq.com/assets/animations/agentscout-trained-bots-ad.mp4","uploadDate":today.strftime("%Y-%m-%dT08:00:00-07:00"),"duration":"PT20S"})
        mba_prod_ld = _ld({"@context":"https://schema.org","@type":"Product","name":"Made by AgentScout — 4 Pre-Trained Pro Bots ($39/$59/$59/$69) & $149 4-Bot Team Bundle","description":"Downloadable, ready-to-run AI agent configurations (SYSTEM.md, cron routines, shared handoff protocols, Python scripts, and MCP configs) built by the team running AgentScout. Built for Grok Bot (also compatible with Claude Code, Cursor & Codex). Sold separately ($39, $59, $59, $69) or all 4 together for $149 (Save $77).","brand":{"@type":"Brand","name":"AgentScout"},"url":"https://agentscouthq.com/bot-store/","offers":[{"@type":"Offer","name":"1. AgentScout Operations / Monitoring Bot (Sold Separately)","price":"39.00","priceCurrency":"USD","availability":"https://schema.org/InStock","url":"https://buy.stripe.com/cNidRa0uDdNRgNvaDFe7m03"},{"@type":"Offer","name":"2. AgentScout SEO & AEO Growth Auditor Bot (Sold Separately)","price":"59.00","priceCurrency":"USD","availability":"https://schema.org/InStock","url":"https://buy.stripe.com/14A7sMfpx6lp9l3aDFe7m05"},{"@type":"Offer","name":"3. AgentScout Market & Launch Intel Bot (Sold Separately)","price":"59.00","priceCurrency":"USD","availability":"https://schema.org/InStock","url":"https://buy.stripe.com/4gM8wQelt11568RaDFe7m06"},{"@type":"Offer","name":"4. AgentScout CEO Coordinator Bot (Sold Separately)","price":"69.00","priceCurrency":"USD","availability":"https://schema.org/InStock","url":"https://buy.stripe.com/9B69AU2CLh031SB8vxe7m07"},{"@type":"Offer","name":"Full 4-Bot Company-in-a-Box Team Bundle (All 4 Bots Together — Save $77)","price":"149.00","priceCurrency":"USD","availability":"https://schema.org/InStock","url":"https://buy.stripe.com/fZueVe5OX7pt1SB6npe7m08"}]})
        blk=(f'<!--sn:bt--><section class="wrap" style="max-width:860px;margin:28px auto"><p class="muted" style="margin:0 0 14px">Last checked {d}.</p><h2 style="font-size:18px;margin:0 0 10px">Grok Bot templates FAQ</h2>{_faq_html(faq)}</section>{_faq_ld(faq)}{_ld({"@context":"https://schema.org","@type":"VideoObject","name":f"AgentScout Multi-Agent Bot Template Constellation ({bn} Templates)","description":f"Animated constellation showing how AgentScout CEO Coordinator Bot, AgentScout Operations / Monitoring Bot, AgentScout SEO & AEO Growth Auditor Bot, and AgentScout Market & Launch Intel Bot orchestrate across {bn} ready-made AI bot templates, skills, and plugins.","thumbnailUrl":"https://agentscouthq.com/assets/animations/agentscout-bot-constellation-poster.webp","contentUrl":"https://agentscouthq.com/assets/animations/agentscout-bot-constellation.mp4","uploadDate":today.strftime("%Y-%m-%dT08:00:00-07:00"),"duration":"PT20S"})}{mba_vid_ld}{mba_prod_ld}<!--/sn:bt-->')
        s=s.replace("</main>",blk+"</main>",1); open(f,"w").write(s)
    print("answer blocks: home + bot templates")

# MCP guide links (Ops follow-up Oct 21 2026): page -> [(href, label)], one marker block before </main>
MCP_LINKS={
 "categories/browser-computer-use.html":[("../mcp/browser-automation-mcp-servers.html","Best MCP servers for browser automation")],
 "s/best-mcp-servers.html":[("../mcp/browser-automation-mcp-servers.html","Best MCP servers for browser automation"),("../mcp/crypto-wallet-mcp-servers.html","Best MCP servers for crypto wallets"),("../mcp/crypto-mcp-servers.html","Best MCP servers for crypto and on-chain data"),("../mcp/index.html","All MCP servers by task")],
}
def mcp_links():
    n=0
    for f,L in MCP_LINKS.items():
        if not os.path.exists(f): continue
        s0=s=open(f).read(); s=re.sub(r"<!--sn:ml-->.*?<!--/sn:ml-->","",s,flags=re.S)
        blk='<!--sn:ml--><h2 style="font-size:16px;margin:28px 0 10px">MCP server guides</h2><div class="badges">'+"".join(f'<a class="b uc" href="{h}">{html.escape(l)}</a>' for h,l in L)+'</div><!--/sn:ml-->'
        s=s.replace("</main>",blk+"</main>",1)
        if s!=s0: open(f,"w").write(s); n+=1
    print("mcp guide links:",n)
    import build_lovable; build_lovable.run()


def animation_cache_buster(n_tools=None):
    """Date plus live tool count, e.g. 20261029-2060. Never a hardcoded stamp."""
    import datetime
    if n_tools is None:
        n_tools = len(json.load(open("tools.json", encoding="utf-8")))
    import pacific
    return f"{pacific.today().strftime('%Y%m%d')}-{int(n_tools)}"


def sync_animations(t=None):
    import json, os, re, subprocess, sys, datetime
    if t is None:
        t = json.load(open("tools.json", encoding="utf-8"))
    import build_counts
    _c = build_counts.require(t)
    n_tools = _c["tools"]
    n_mcp = _c["mcp_servers"]
    n_pages = _c["pages_sitemap"] or build_counts.sitemap_count()
    n_bt = _c["bot_templates"]
    n_ft = (len([f for f in os.listdir("free-tools") if f.endswith(".html") and f != "index.html"]) + (1 if os.path.exists("generate.html") else 0)) if os.path.isdir("free-tools") else 19
    state_file = "data/anim_state.json"
    script_candidates = [
        os.path.join("scripts", "make_animated_infographics.py"),
        "/workspace/notes/x-drafts/scripts/make_animated_infographics.py",
    ]
    script = next((p for p in script_candidates if os.path.exists(p)), script_candidates[-1])
    script_mtime = int(os.path.getmtime(script)) if os.path.exists(script) else 0
    import pacific
    cur_state = {"tools": n_tools, "mcp": n_mcp, "pages": n_pages, "bot_templates": n_bt, "free_tools": n_ft, "date": pacific.today().isoformat(), "script_mtime": script_mtime}
    old_state = {}
    if os.path.exists(state_file):
        try:
            old_state = json.load(open(state_file, encoding="utf-8"))
        except Exception:
            old_state = {}
    if old_state != cur_state and os.path.exists(script) and os.environ.get("SKIP_ANIMATION_RENDER") != "1":
        print(f"Re-rendering site animations for live counts: {cur_state}...")
        try:
            subprocess.run([sys.executable, script, "--site-dir", os.getcwd()], check=True)
            json.dump(cur_state, open(state_file, "w", encoding="utf-8"), indent=2)
        except Exception as ex:
            print("animation render skipped:", ex)
    elif old_state != cur_state:
        json.dump(cur_state, open(state_file, "w", encoding="utf-8"), indent=2)
    ver = animation_cache_buster(n_tools)
    pages = [
        "index.html", "mcp/index.html", "mcp/connect.html",
        "submit.html", "compare/index.html", "tasks/index.html",
        "bot-templates/index.html",
        "bot-store/index.html", "free-tools.html", "best/index.html", "videos/index.html"
    ]
    for p in pages:
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        ntxt = re.sub(
            r'((?:src|poster|data-poster)="(?:\.\./)?assets/animations/[a-z0-9-]+\.(?:mp4|png))(?:\?v=[a-zA-Z0-9_-]+)?(")',
            lambda m: f"{m.group(1)}?v={ver}{m.group(2)}",
            txt
        )
        if ntxt != txt:
            open(p, "w", encoding="utf-8").write(ntxt)


def prefix_rel_links(html_frag, depth_prefix):
    """Prefix root-relative nav/footer URLs for a page that lives `depth_prefix` below the site root."""
    if not depth_prefix:
        return html_frag
    def repl_href(m):
        q, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "mailto:", "#", "javascript:", "../", "/")):
            return m.group(0)
        if url.startswith("./"):
            return f'href={q}{depth_prefix}{url[2:]}{q}'
        return f'href={q}{depth_prefix}{url}{q}'
    def repl_src(m):
        q, url = m.group(1), m.group(2)
        if url.startswith(("http://", "https://", "data:", "../", "/")):
            return m.group(0)
        return f'src={q}{depth_prefix}{url}{q}'
    out = re.sub(r'href=(["\'])([^"\']+)\1', repl_href, html_frag)
    out = re.sub(r'src=(["\'])([^"\']+)\1', repl_src, out)
    return out


def redirect_stub(html):
    """A meta-refresh or location.replace forwarder.

    Same window as build_tasks._redirect_stub: the marker sits in the head,
    inside the first 8000 characters. Minimal stubs have no site chrome.
    mcp/link-status.html is a stub that also keeps a nav and footer.
    """
    head = html[:8000]
    return 'http-equiv="refresh"' in head or "location.replace(" in head


# Hamburger drawer row. Same markup as the other menu rows. Chat bubble, same stroke style.
# Placed directly after AI bot templates (which sits after Bot Store). Not a top bar and not a footer link.
_PROMPTS_MENU_ROW = (
    '<a class="mrow" href="prompts/">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'
    '</svg></span><span>Prompts</span></a>'
)

# Play button, same stroke style as the other .mico icons. Placed directly after Prompts.
_VIDEO_GUIDES_MENU_ROW = (
    '<a class="mrow" href="videos/">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="12" r="9"/><polygon points="10 8.5 16 12 10 15.5 10 8.5"/>'
    '</svg></span><span>Video guides</span></a>'
)

# Stacked sheets. Placed directly after Bot Store.
_BOT_TEMPLATES_MENU_ROW = (
    '<a class="mrow" href="bot-templates/">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/>'
    '</svg></span><span>AI bot templates</span></a>'
)

# Plug. Placed directly after the top-level MCP servers row.
_CONNECT_MCP_MENU_ROW = (
    '<a class="mrow" href="mcp/connect.html">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5"/>'
    '</svg></span><span>Connect our MCP server</span></a>'
)

# Checklist. Inside the Browse card, directly between Categories and Guides.
_TASKS_BROWSE_ROW = (
    '<a class="mrow" href="tasks/">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>'
    '</svg></span><span>Tasks</span></a>'
)

# Envelope. Next to Newsletter archive in the Guides panel. Same-tab Beehiiv signup.
_NEWSLETTER_MENU_LINK = '<a href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=website&amp;utm_campaign=nav">Newsletter</a>'

# Info circle. Near the end of the main list, after Saved.
_ABOUT_MENU_ROW = (
    '<a class="mrow" href="about.html">'
    '<span class="mico" aria-hidden="true">'
    '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<circle cx="12" cy="12" r="9"/><path d="M12 10v6M12 7h.01"/>'
    '</svg></span><span>About</span></a>'
)


def dedupe_menu_labels(html):
    """One label per header menu control.

    The drawer row "MCP servers" and the Categories chip used the same words,
    and both "See all" links did too. morning_audit counts those repeated
    labels as duplicate header menu buttons. Footer links are outside <nav>
    and stay as they are. Idempotent.
    """
    m = re.search(r"<nav\b[^>]*>.*?</nav>", html, re.S)
    if not m:
        return html
    nav = m.group(0)
    new = re.sub(
        r'(href="(?:\.\./|/)*categories/mcp-servers\.html">)MCP servers(</a>)',
        r"\1All MCP servers\2",
        nav,
    )
    new = re.sub(
        r'(class="msee" href="(?:\.\./|/)*categories/">)See all(</a>)',
        r"\1See all categories\2",
        new,
    )
    new = re.sub(
        r'(class="msee" href="(?:\.\./|/)*best/">)(?:See all guides|See all)(</a>)',
        r"\1All best-of lists\2",
        new,
    )
    if new == nav:
        return html
    return html[:m.start()] + new + html[m.end():]


def ensure_bot_templates_menu_row(html):
    """Put AI bot templates in the Menu drawer, directly after Bot Store.

    Idempotent. Relative bot-templates/ link so unify_all_nav_and_footer can
    prefix it. Footer markup is left alone.
    """
    html = html.replace(_BOT_TEMPLATES_MENU_ROW, "")
    needle = '<span>Bot Store</span></a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("menu is missing the Bot Store row; AI bot templates cannot be placed")
    at += len(needle)
    return html[:at] + _BOT_TEMPLATES_MENU_ROW + html[at:]


def ensure_prompts_menu_row(html):
    """Put the Prompts row in the existing Menu drawer, directly after AI bot templates.

    Idempotent. The row is a relative prompts/ link so unify_all_nav_and_footer
    can prefix it (../prompts/ from a subfolder). Footer markup is left alone.
    """
    html = html.replace(_PROMPTS_MENU_ROW, "")
    needle = '<span>AI bot templates</span></a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("menu is missing the AI bot templates row; Prompts cannot be placed")
    at += len(needle)
    return html[:at] + _PROMPTS_MENU_ROW + html[at:]


def ensure_video_guides_menu(html):
    """Put Video guides in the Menu drawer, directly after Prompts.

    The Guides dropdown keeps a link to the same page, renamed from
    Quick-start guides so both controls use one label: Video guides.
    Idempotent. The row is a relative videos/ link so unify_all_nav_and_footer
    can prefix it. Footer markup is left alone. The dropdown link is renamed
    wherever it sits in the panel, so written guides can stay above it.
    """
    html = html.replace(_VIDEO_GUIDES_MENU_ROW, "")
    needle = '<span>Prompts</span></a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("menu is missing the Prompts row; Video guides cannot be placed")
    at += len(needle)
    html = html[:at] + _VIDEO_GUIDES_MENU_ROW + html[at:]
    html, n = re.subn(
        r'(<a href="videos/">)'
        r'(?:Quick-start guides|Quick-Start Guides \(8\)|🎬 Guides|Videos|Video guides)'
        r'(</a>)',
        r'\1Video guides\2',
        html,
        count=1,
    )
    if n != 1:
        raise SystemExit("Guides menu is missing the videos link to rename")
    return html


def ensure_connect_mcp_menu_row(html):
    """Put Connect our MCP server directly after the top-level MCP servers row.

    Idempotent. Relative mcp/connect.html link so unify_all_nav_and_footer can
    prefix it. Footer markup is left alone.
    """
    html = html.replace(_CONNECT_MCP_MENU_ROW, "")
    needle = '<span>MCP servers</span></a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("menu is missing the MCP servers row; Connect our MCP server cannot be placed")
    at += len(needle)
    return html[:at] + _CONNECT_MCP_MENU_ROW + html[at:]


def ensure_tasks_browse_row(html):
    """Put Tasks inside the Browse card, directly between Categories and Guides.

    Same .mrow icon+label style as the other drawer rows. Idempotent. Relative
    tasks/ link so unify_all_nav_and_footer can prefix it. Anchors after the
    Categories closer so Browse reads Categories, Tasks, Guides.
    """
    html = html.replace(_TASKS_BROWSE_ROW, "")
    m = re.search(
        r'class="msee" href="(?:\./)?categories/">See all categories</a></div></details>',
        html,
    )
    if not m:
        raise SystemExit("Browse menu is missing the Categories group; Tasks cannot be placed")
    return html[:m.end()] + _TASKS_BROWSE_ROW + html[m.end():]


def ensure_newsletter_menu_link(html):
    """Put Newsletter (signup) next to Newsletter archive in the Guides panel.

    Absolute Beehiiv signup URL (same tab, utm_campaign=nav). prefix_rel_links
    leaves https hrefs alone, so every depth gets the same link. Idempotent.
    Footer markup is left alone.
    """
    html = html.replace(_NEWSLETTER_MENU_LINK, "")
    needle = '<a href="newsletter.html">Newsletter archive</a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("Guides menu is missing Newsletter archive; Newsletter cannot be placed")
    return html[:at] + _NEWSLETTER_MENU_LINK + html[at:]


def ensure_about_menu_row(html):
    """Put About near the end of the main list, directly after Saved.

    Idempotent. Relative about.html link so unify_all_nav_and_footer can
    prefix it. Footer markup is left alone.
    """
    html = html.replace(_ABOUT_MENU_ROW, "")
    needle = 'Saved (<span data-saved-count>0</span>)</a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("menu is missing the Saved row; About cannot be placed")
    at += len(needle)
    return html[:at] + _ABOUT_MENU_ROW + html[at:]


# How-to hub, then the three written guides, in the Guides dropdown.
# Plain <a> items, same shape as Video guides and the other panel links.
_WRITTEN_GUIDE_ITEMS = (
    ("guides/", "How-to guides"),
    ("guides/how-to-automate-workflows-with-ai-agents.html", "How to automate workflows with AI agents"),
    ("guides/how-to-crawl-websites-for-ai-agents.html", "How to crawl websites for AI agents"),
    ("guides/how-to-choose-ai-agents-for-your-business.html", "How to choose AI agents for your business"),
)


def _written_guide_links():
    return "".join(f'<a href="{href}">{label}</a>' for href, label in _WRITTEN_GUIDE_ITEMS)


def ensure_written_guides_menu(html):
    """Put the how-to hub first in the Guides dropdown, then each written guide.

    The panel is an open stack of links, the same shape as Categories, so the
    three guide pages sit under the hub. The best/ closer is renamed from
    See all guides to All best-of lists. Links stay relative (guides/) so
    unify_all_nav_and_footer can prefix them on nested pages. The footer
    Guides link, which points at videos/, is left alone. Idempotent.
    """
    links = _written_guide_links()
    html = html.replace(links, "")
    needle = '<a href="videos/">Video guides</a>'
    at = html.find(needle)
    if at < 0:
        raise SystemExit("Guides menu is missing the Video guides item; written guides cannot be placed")
    html = html[:at] + links + html[at:]
    html, n = re.subn(
        r'(class="msee" href="best/">)(?:See all guides|See all|All best-of lists)(</a>)',
        r"\1All best-of lists\2",
        html,
        count=1,
    )
    if n != 1:
        raise SystemExit("Guides menu is missing the best-of lists link to rename")
    return html


def _with_menu_rows(html):
    """Canonical Menu drawer rows in placement order. Idempotent as a chain."""
    html = ensure_bot_templates_menu_row(html)
    html = ensure_prompts_menu_row(html)
    html = ensure_video_guides_menu(html)
    html = ensure_connect_mcp_menu_row(html)
    html = ensure_tasks_browse_row(html)
    html = ensure_newsletter_menu_link(html)
    html = ensure_about_menu_row(html)
    html = ensure_written_guides_menu(html)
    return dedupe_menu_labels(html)


def canonical_index_html(idx_s=None):
    """index.html with the nav and footer reduced to the sitewide chrome.

    Homepage passes insert "Best MCP servers by task" and "Free & open-source
    browser agents" into the first Popular lists link, which is the header.
    Those links are not part of the nav the rest of the site carries.
    """
    if idx_s is None:
        with open("index.html", encoding="utf-8") as fh:
            idx_s = fh.read()
    idx_s = idx_s.replace('href="videos/">Videos</a>', 'href="videos/">🎬 Guides</a>')
    idx_s = idx_s.replace('🎬 How-To Video Guides (8) →', '🎬 Quick-Start Guides (8) →')
    idx_s = idx_s.replace('How-To Video Guides (8) →', 'Quick-Start Guides (8) →')
    idx_s = re.sub(r'\s*·\s*<a href="(?:\.\./)*mcp/">Best MCP servers by task</a>', '', idx_s)
    idx_s = re.sub(r'\s*·\s*<a href="[^"]*open-source-browser-agents\.html">Free &amp; open-source browser agents</a>', '', idx_s)
    foot = re.search(r'<footer\b.*?</footer>', idx_s, re.S)
    # Bot Store is a neon pill inside the footer cluster. Only a footer that has no Bot Store link at all gets the plain fallback.
    if foot and 'bot-store/' not in foot.group(0):
        idx_s = idx_s.replace('<a href="bot-templates/">AI bot templates</a> · ', '<a href="bot-templates/">AI bot templates</a> · <a href="bot-store/">Bot Store</a> · ')
    return _with_menu_rows(idx_s)


def footer_for(root_foot, rel, depth_prefix):
    """Homepage footer for one page.

    #services and #nlblock exist on the homepage. Every other page keeps
    class="svc-back" and points that link at the homepage section. The
    newsletter link points at #nl-foot, the signup the footer already contains.
    """
    foot = prefix_rel_links(root_foot, depth_prefix)
    if rel == "index.html":
        return foot
    if depth_prefix in ("", "/"):
        services = "/#services"
    else:
        services = depth_prefix + "#services"
    foot = foot.replace('href="#services"', f'href="{services}"', 1)
    foot = foot.replace('href="#nlblock"', 'href="#nl-foot"', 1)
    return foot


def chrome_for(depth_prefix, idx_html=None):
    """The index.html nav and footer, rewritten for a page at this relative depth.

    Extra links that homepage passes inject into the header are removed first,
    so a caller that runs before unify_all_nav_and_footer still gets the
    canonical chrome. chrome_for is for a page other than the homepage.
    """
    idx = canonical_index_html(idx_html)
    nav = re.search(r'<nav[^>]*>.*?</nav>', idx, re.S)
    foot = re.search(r'<footer[^>]*>.*?</footer>', idx, re.S)
    if not (nav and foot):
        raise SystemExit("index.html is missing nav or footer")
    return prefix_rel_links(nav.group(0), depth_prefix), footer_for(foot.group(0), "", depth_prefix)


def _stamp_chrome(html, target_nav, target_foot):
    """Replace the first nav, and the footer when the page has one."""
    html = re.sub(r'<nav[^>]*>.*?</nav>', lambda _: target_nav, html, count=1, flags=re.S)
    if '<footer' in html:
        html = re.sub(r'<footer[^>]*>.*?</footer>', lambda _: target_foot, html, count=1, flags=re.S)
    return html


def apply_canonical_chrome(html, depth_prefix):
    """Put the canonical nav and footer on a page that already has a nav.

    A redirect stub with no nav is left unchanged. Those pages are only a
    refresh and a one-line body.
    """
    if redirect_stub(html) and not re.search(r'<nav\b', html):
        return html
    nav, foot = chrome_for(depth_prefix)
    return _stamp_chrome(html, nav, foot)


def unify_all_nav_and_footer():
    import os, re
    idx_s = canonical_index_html()
    open("index.html", "w", encoding="utf-8").write(idx_s)

    m_nav = re.search(r'<nav[^>]*>.*?</nav>', idx_s, re.S)
    m_foot = re.search(r'<footer[^>]*>.*?</footer>', idx_s, re.S)
    if not (m_nav and m_foot):
        return
    root_nav = m_nav.group(0)
    root_foot = m_foot.group(0)

    skip_files = {"googlee55704a7d5d75240.html", "og.html", "stats.js.html", "outreach-tracker.html", "free-tools-rest.html"}
    updated = 0
    for root_dir, dirs, fnames in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "data", "scripts", "assets", "preview", "r", "report-kit")]
        for fn in fnames:
            if not fn.endswith(".html") or fn in skip_files:
                continue
            rel = os.path.relpath(os.path.join(root_dir, fn), ".")
            s = open(rel, encoding="utf-8").read()
            # Minimal redirect stubs have no header. A stub that already has a
            # nav (mcp/link-status.html) must carry the same nav as index.html.
            # Skipping every refresh page left injected header links in place.
            if redirect_stub(s) and not re.search(r'<nav\b', s):
                continue
            if rel == "404.html":
                d_pref = "/"
            else:
                depth = rel.count("/")
                d_pref = "../" * depth
            target_nav = prefix_rel_links(root_nav, d_pref)
            target_foot = footer_for(root_foot, rel, d_pref)
            s_new = _stamp_chrome(s, target_nav, target_foot)
            if s_new != s:
                open(rel, "w", encoding="utf-8").write(s_new)
                updated += 1
    print(f"unify_all_nav_and_footer: unified {updated} pages")
    import build_lovable; build_lovable.run()
    left = redirect_chrome_problems()
    if left:
        print("redirect nav check failed:")
        for line in left:
            print(" FAIL", line)
        raise SystemExit(1)
    return verify_nav_footer_unified()


def _canon_chrome(html):
    """Drop relative-depth prefixes so nav/footer from any directory compare equal.

    The services link is #services on the homepage and {prefix}#services elsewhere.
    The newsletter link is #nlblock on the homepage and #nl-foot elsewhere. Both
    are the same footer link, so the comparison treats those fragments as one.
    """
    html = re.sub(r'(href|src)=(["\'])(?:\.\./)+', r'\1=\2', html)
    html = re.sub(r'(href|src)=(["\'])\./', r'\1=\2', html)  # ./ home link (indexing hygiene, Nov 18 2026): same as ../
    html = re.sub(r'(href|src)=(["\'])/(?!/)', r'\1=\2', html)
    html = re.sub(r'href=(["\'])#nl(?:block|-foot)\1', r'href=\1#nl\1', html)
    return re.sub(r'\s+', ' ', html).strip()


def _pill_issues(rel, chunk, where):
    """More than one free-tools.html link, or the same nav pill class twice."""
    bad = []
    n_ft = len(re.findall(r'href="[^"]*free-tools\.html"', chunk))
    if n_ft > 1:
        bad.append(f"{rel} {where} has {n_ft} links to free-tools.html")
    counts = {}
    for m in re.finditer(r'<a\b([^>]*)>', chunk):
        cls = re.search(r'class="([^"]*)"', m.group(1))
        if not cls:
            continue
        for token in cls.group(1).split():
            if token.startswith("nav"):
                counts[token] = counts.get(token, 0) + 1
    for token, n in sorted(counts.items()):
        if n > 1:
            bad.append(f"{rel} {where} has {n} .{token} pills")
    return bad


def header_pill_problems():
    """Every production header, including /bot-templates/, /bot-store/, and JS-injected header markup.
    Fails when a header links free-tools.html more than once or repeats a nav pill class.
    """
    bad = []
    skip = {"googlee55704a7d5d75240.html", "og.html", "stats.js.html", "outreach-tracker.html", "free-tools-rest.html"}
    skip_dirs = ("node_modules", "data", "scripts", "assets", "preview", "pagefind", "bot-packages", "r", "report-kit")
    for root_dir, dirs, fnames in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip_dirs]
        for fn in fnames:
            rel = os.path.relpath(os.path.join(root_dir, fn), ".")
            if fn.endswith(".html") and fn not in skip:
                s = open(rel, encoding="utf-8", errors="replace").read()
                nav = re.search(r'<nav\b[^>]*>.*?</nav>', s, re.S)
                if nav:
                    bad.extend(_pill_issues(rel, nav.group(0), "header"))
            elif fn.endswith(".js"):
                text = open(rel, encoding="utf-8", errors="replace").read()
                # app.js only wraps the existing header. A script that injects pill markup is checked here.
                if 'class="navft"' in text or "class='navft'" in text or ("free-tools.html" in text and ("navscroll-pills" in text or "<nav" in text)):
                    bad.extend(_pill_issues(rel, text, "JS header"))
    return bad


def _want_chrome():
    """Canonical nav and footer, with relative-depth prefixes removed."""
    idx = canonical_index_html()
    nav = re.search(r'<nav[^>]*>.*?</nav>', idx, re.S)
    foot = re.search(r'<footer[^>]*>.*?</footer>', idx, re.S)
    if not (nav and foot):
        raise SystemExit("index.html is missing nav or footer")
    return _canon_chrome(nav.group(0)), _canon_chrome(foot.group(0))


def redirect_page_chrome_problems(rel, html, want_nav=None, want_foot=None):
    """Mismatch lines for one redirect page.

    A stub with no <nav> is not a chrome page. A stub that has a <nav> must
    match index.html. Depth prefixes (../ and a single leading /) are ignored.
    """
    if not redirect_stub(html):
        return []
    nav = re.search(r'<nav\b[^>]*>.*?</nav>', html, re.S)
    if not nav:
        return []
    if want_nav is None or want_foot is None:
        want_nav, want_foot = _want_chrome()
    bad = []
    if _canon_chrome(nav.group(0)) != want_nav:
        bad.append(rel + " redirect nav does not match index.html")
    foot = re.search(r'<footer\b[^>]*>.*?</footer>', html, re.S)
    if foot and _canon_chrome(foot.group(0)) != want_foot:
        bad.append(rel + " redirect footer does not match index.html")
    return bad


def _walk_html(skip_dirs):
    for root_dir, dirs, fnames in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip_dirs]
        for fn in fnames:
            if fn.endswith(".html"):
                rel = os.path.relpath(os.path.join(root_dir, fn), ".")
                yield rel


def redirect_chrome_problems():
    """Every redirect page that has a nav, checked against index.html."""
    try:
        want_nav, want_foot = _want_chrome()
    except SystemExit:
        return ["index.html is missing nav or footer"]
    skip = {"googlee55704a7d5d75240.html", "og.html", "stats.js.html", "outreach-tracker.html", "free-tools-rest.html"}
    skip_dirs = ("node_modules", "data", "scripts", "assets", "preview", "r", "report-kit")
    bad = []
    for rel in _walk_html(skip_dirs):
        if os.path.basename(rel) in skip:
            continue
        with open(rel, encoding="utf-8", errors="replace") as fh:
            s = fh.read()
        bad.extend(redirect_page_chrome_problems(rel, s, want_nav, want_foot))
    return bad


def verify_nav_footer_unified():
    """Every real page must carry the same nav and footer as index.html. Exit via return count of mismatches.

    Meta-refresh and location.replace stubs with no nav are skipped. A stub
    that has a nav must match index.html, or this check fails.
    """
    try:
        want_nav, want_foot = _want_chrome()
    except SystemExit:
        print("nav/footer verify: index.html is missing nav or footer")
        return 1
    skip = {"googlee55704a7d5d75240.html", "og.html", "stats.js.html", "outreach-tracker.html", "free-tools-rest.html"}
    bad = []
    seen = 0
    for root_dir, dirs, fnames in os.walk("."):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "data", "scripts", "assets", "preview", "r", "report-kit")]
        for fn in fnames:
            if not fn.endswith(".html") or fn in skip:
                continue
            rel = os.path.relpath(os.path.join(root_dir, fn), ".")
            s = open(rel, encoding="utf-8").read()
            if redirect_stub(s):
                problems = redirect_page_chrome_problems(rel, s, want_nav, want_foot)
                if problems:
                    bad.extend(problems)
                elif re.search(r'<nav\b', s):
                    seen += 1
                continue
            n = re.search(r'<nav[^>]*>.*?</nav>', s, re.S)
            f = re.search(r'<footer[^>]*>.*?</footer>', s, re.S)
            if not n or not f:
                bad.append(rel + " missing nav or footer")
                continue
            seen += 1
            if _canon_chrome(n.group(0)) != want_nav:
                bad.append(rel + " nav")
            if _canon_chrome(f.group(0)) != want_foot:
                bad.append(rel + " footer")
    bad.extend(header_pill_problems())
    print(f"nav/footer verify: {seen} pages, {len(bad)} mismatches")
    for line in bad[:20]:
        print(" MISMATCH", line)
    return len(bad)

if __name__ == "__main__":
    run(json.load(open("tools.json", encoding="utf-8")))

