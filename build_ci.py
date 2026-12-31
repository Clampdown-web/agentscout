"""Competitive-intel pass (owner-approved Oct 22 2026 PT):
- /skills/: Agent Skills section with install commands copied from each project's own README (checked Oct 22 2026).
- Homepage hero line + og/twitter description: "<N> MCP servers, link-checked daily", N from tools.json.
- Free listing vs other directories (low–high from data/competitor_listing_prices.json; no competitor named, owner request Oct 22 2026) on index.html and submit.html. The comparison footnote stamps checked_on from that file as "Month D, YYYY".
Idempotent (marker blocks). Every count is computed from tools.json."""
import json,re,html,os,datetime
import pacific
e=lambda s:html.escape(str(s),quote=True)
B="https://agentscouthq.com/"
CHECKED="Oct 22, 2026"
# (slug, client label, [commands], README url). Commands are verbatim from the README; nothing invented.
SKILLS=[
 ("skills-sh","Any agent via the skills CLI (Claude Code, Codex, Cursor, OpenCode and more)",["npx skills add vercel-labs/agent-skills"],"https://github.com/vercel-labs/skills"),
 ("playwright-skill","skills CLI, installed globally",["npx skills add lackeyjb/playwright-skill --skill playwright-skill --global --yes"],"https://github.com/lackeyjb/playwright-skill"),
 ("agents-cli","skills CLI",["npx skills add google/agents-cli"],"https://github.com/google/agents-cli"),
 ("hyperframes","skills CLI",["npx skills add heygen-com/hyperframes"],"https://github.com/heygen-com/hyperframes"),
 ("binance-agent-os","skills CLI",["npx skills add https://github.com/binance/binance-skills-hub"],"https://github.com/binance/binance-skills-hub"),
 ("ultralytics-agents","Claude Code (terminal)",["claude plugin marketplace add ultralytics/skills","claude plugin install yolo@ultralytics"],"https://github.com/ultralytics/skills"),
 ("nvidia-tao-agent-skills","Claude Code (inside a session)",["/plugin marketplace add NVIDIA-TAO/tao-skill-bank@7.3.0","/plugin install tao-skills@tao-skill-bank"],"https://github.com/NVIDIA-TAO/tao-skill-bank"),
 ("onetake","Claude Code (copy into your skills folder)",["git clone https://github.com/feitangyuan/onetake.git ~/.claude/skills/onetake"],"https://github.com/feitangyuan/onetake"),
 ("antalpha-wallet-guard","ClawHub",["clawhub install antalpha-wallet-guard"],"https://github.com/AntalphaAI/wallet-guard"),
]
def mcp_n(t):
    try:
        import build_counts
        n = int((build_counts.require(t) or {}).get("mcp_servers") or 0)
        if n:
            return n
    except Exception:
        pass
    return sum(1 for x in t if x["category"]=="MCP servers")

def _blk(s,tag,html_,anchor,after=True):
    s=re.sub(rf"<!--ci:{tag}-->.*?<!--/ci:{tag}-->","",s,flags=re.S)
    b=f"<!--ci:{tag}-->{html_}<!--/ci:{tag}-->"
    if anchor not in s: raise SystemExit(f"build_ci: anchor for {tag} missing")
    return s.replace(anchor,anchor+b if after else b+anchor,1)
def place_block(s,tag,html_,anchor,after=True):
    """Insert a marker block, or replace it where it already sits so later passes do not move it."""
    b=f"<!--ci:{tag}-->{html_}<!--/ci:{tag}-->"
    pat=re.compile(rf"<!--ci:{tag}-->.*?<!--/ci:{tag}-->",re.S)
    if pat.search(s): return pat.sub(lambda m:b,s,count=1)
    if anchor not in s: raise SystemExit(f"build_ci: anchor for {tag} missing")
    return s.replace(anchor,anchor+b if after else b+anchor,1)
def _usd(n):
    return f"${n:,}"
def listing_prices(path="data/competitor_listing_prices.json"):
    """Low/high listing fees. Names in the file never reach the HTML."""
    data=json.load(open(path,encoding="utf-8"))
    prices=[]
    for ent in data.get("entries") or []:
        if not ent.get("include_in_range"): continue
        p=ent.get("price_usd")
        if isinstance(p,bool) or not isinstance(p,int) or p<0:
            raise SystemExit(f"build_ci: include_in_range entry {ent.get('id')} needs an integer price_usd")
        prices.append(p)
    if not prices: raise SystemExit(f"build_ci: no prices marked include_in_range in {path}")
    return min(prices), max(prices), data
def price_check_day(when=None, data=None):
    """Competitor check date for the comparison footnote, e.g. November 5, 2026.

    The monthly price routine writes checked_on (YYYY-MM-DD) in
    data/competitor_listing_prices.json. The page follows that file.
    `when` is accepted for tests that pass a date directly.
    """
    if when is not None:
        day=when
    else:
        payload=data if data is not None else listing_prices()[2]
        raw=str((payload or {}).get("checked_on") or "").strip()
        try:
            day=datetime.date.fromisoformat(raw)
        except Exception:
            raise SystemExit(f"build_ci: competitor_listing_prices.json checked_on is missing or not YYYY-MM-DD: {raw!r}")
    return day.strftime("%B %-d, %Y")
def cmp_table():
    lo,hi,data=listing_prices()
    day=price_check_day(data=data)
    cap=f"Free listing vs {_usd(lo)}–{_usd(hi)} elsewhere"
    other=f"{_usd(lo)} to {_usd(hi)} to get listed"
    foot=f"Prices checked {day}, may change."
    table=('<div style="overflow-x:auto;margin:12px 0 16px"><table style="border-collapse:collapse;font-size:14px;min-width:0;width:100%;max-width:640px">'
     f'<caption style="text-align:left;font-weight:700;margin-bottom:6px">{cap}</caption>'
     '<thead><tr><th style="text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)">Directory</th><th style="text-align:left;padding:6px 8px;border-bottom:1px solid var(--line)">Cost to get listed</th></tr></thead><tbody>'
     '<tr><td style="padding:6px 8px;border-bottom:2px solid var(--line)"><b>AgentScout</b></td><td style="padding:6px 8px;border-bottom:2px solid var(--line)"><p style="margin:0"><b>Free ($0 forever · 30-day review).</b> Every submission is reviewed.</p><p style="margin:32px 0 0;padding-top:28px;border-top:2px solid var(--line)"><b style="display:block;margin-bottom:6px">Optional paid boosts</b><a href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer"><b>$15 Fast-Track + 7-Day Launch Boost</b></a> (same-day review), <a href="submit.html#rail-slots"><b>$39/month Sponsor Rail + Fast-Track</b></a>, <a href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer"><b>$49 30-Day Category Pin + Sponsored SEO/AEO Placement</b></a> (30 full days featured vs. 5-day boosts elsewhere), <a href="submit.html#tier-sidespot"><b>$59/month Homepage Side Spot + Fast-Track (2 spots)</b></a>, &amp; <a href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer"><b>$99 1-Week Sitewide Sponsor</b></a>.</p><p style="margin:16px 0 8px;font-size:13px;color:var(--muted)">Featured slots are clearly labeled and sit above the list; rankings are never paid.</p></td></tr>'
     f'<tr><td style="padding:6px 8px;border-bottom:1px solid var(--line)">Other directories</td><td style="padding:6px 8px;border-bottom:1px solid var(--line)">{other}</td></tr>'
     f'</tbody></table><p class="muted" style="font-size:12.5px;margin:6px 0 0">{foot}</p></div>')
    hit=[ent.get("name") for ent in (data.get("entries") or []) if ent.get("name") and ent["name"].lower() in table.lower()]
    if hit: raise SystemExit(f"build_ci: comparison table named a competitor: {hit}")
    return table
def refresh_free_listing():
    """Rewrite only the free-listing comparison on index.html and submit.html."""
    blk=(f'<h3 style="font-size:16px;margin:0 0 8px">Get listed free</h3>{cmp_table()}'
         '<p style="margin:0 0 16px"><a href="submit.html#free-form">Submit your tool free ($0) →</a> · '
         '<a href="submit.html">Compare all 6 packages ($0 / $15 / $39/mo / $49 / $59/mo / $99) →</a></p>')
    s=place_block(open("index.html",encoding="utf-8").read(),"free",blk,'<h3 style="font-size:16px;margin:0 0 8px">More questions</h3>',after=False)
    open("index.html","w",encoding="utf-8").write(s)
    u=open("submit.html",encoding="utf-8").read()
    if "<!--/xl:submit-->" in u:
        u=place_block(u,"free",cmp_table(),"<!--/xl:submit-->",after=True)
    else:
        u=place_block(u,"free",cmp_table(),'<form id="sf"',after=False)
    open("submit.html","w",encoding="utf-8").write(u)
    lo,hi,_=listing_prices()
    print(f"build_ci: free-listing comparison {_usd(lo)}–{_usd(hi)}, prices checked {price_check_day()}")
def home(t):
    import build_aicite as _bac
    phrase=_bac.reach_card_phrase(_bac.mcp_reachability(t))
    n=mcp_n(t); s=open("index.html").read()
    line=('<ul class="guide-list">'
          f'<li><a href="categories/mcp-servers.html"><b><span data-live-mcp>{n:,}</span> MCP servers</b>, link-checked daily</a></li>'
          f'<li><a href="mcp/status/">{e(phrase)}</a></li>'
          '<li><a href="skills/">Agent Skills with install commands</a></li></ul>')
    s=_blk(s,"mcp",line,'</p><p class="quizcta">',after=False) if '<!--ci:mcp-->' not in s else re.sub(r"<!--ci:mcp-->.*?<!--/ci:mcp-->",f"<!--ci:mcp-->{line}<!--/ci:mcp-->",s,flags=re.S)
    # TASK-18: the homepage meta description carries no catalog total.
    d="AgentScout: AI agent tools and MCP servers, link-checked daily. Coding agents, frameworks, browser use, voice and no-code."
    for a,k in (("name","description"),("property","og:description"),("name","twitter:description")):
        s=re.sub(rf'(<meta {a}="{k}" content=")[^"]*',lambda m:m.group(1)+e(d),s,count=1)
    s=re.sub(r'(<a href="categories/mcp-servers.html">)(?:<span data-live-mcp>)?\d[\d,]*(?:</span>)? MCP servers(</a>)',lambda m:m.group(1)+f'<span data-live-mcp>{n:,}</span> MCP servers'+m.group(2),s)
    open("index.html","w").write(s)
    refresh_free_listing()
    print(f"build_ci: homepage MCP line {n}")
def pages(t):
    import build_extras as X
    bs={x["slug"]:x for x in t}; rows=[]
    for slug,client,cmds,src in SKILLS:
        x=bs.get(slug)
        if not x: print("build_ci: skill tool missing, skipped:",slug); continue
        code="".join(f'<pre style="overflow-x:auto;white-space:pre;margin:6px 0;padding:8px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px"><code>{e(c)}</code></pre>' for c in cmds)
        rows.append(f'<section style="margin:0 0 22px"><h2 style="font-size:17px;margin:0 0 4px"><a href="../tools/{e(slug)}.html">{e(x["name"])}</a></h2><p style="margin:0 0 6px">{e(x["description"])}</p>'
                    f'<p class="muted" style="margin:0;font-size:13px">Install with: {e(client)}</p>{code}<p class="muted" style="margin:0;font-size:12.5px">Command from the <a href="{e(src)}" rel="noopener noreferrer" target="_blank">official README</a>.</p></section>')
    k=len(rows)
    title=f"Agent Skills with Install Commands ({k} picks) · AgentScout"
    desc=f"{k} agent skills for Claude Code, Codex, Cursor and other coding agents, each with the install command from its official README. Checked {CHECKED}."
    body=(f'<p class="crumb"><a href="../">AgentScout</a> › Agent Skills</p><h1>Agent Skills with install commands</h1>'
          f'<p class="lede" style="margin-left:0;text-align:left">Agent skills are folders of instructions and scripts (a SKILL.md plus files) that coding agents load when a task needs them. '
          f'Here are {k} skills from the AgentScout directory, each with the install command copied from its official README on {CHECKED}. Anthropic\'s own example skills install in Claude Code with '
          f'<code>/plugin marketplace add anthropics/skills</code> (<a href="https://github.com/anthropics/skills" rel="noopener noreferrer" target="_blank">README</a>).</p>'
          +'<div data-pg data-pg-item=":scope > section">'+"".join(rows)+'</div><p class="disclose">Read a skill before you install it: skills can run scripts on your machine. Know a skill we should add? <a href="../submit.html">Submit it free</a>.</p>')
    canon=B+"skills/"
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":title,"description":desc,"url":canon},
        {"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i+1,"url":f"{B}tools/{s}.html","name":bs[s]["name"]} for i,(s,*_) in enumerate([r for r in SKILLS if r[0] in bs])]}]}
    os.makedirs("skills",exist_ok=True)
    h=X.shell("../",title,desc,canon,body,ld).replace('<meta property="og:url"',f'<meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta property="og:url"',1)
    if 'name="twitter:image"' not in h:  # mirror og:image so X cards show the share image (post-update pass Oct 22 2026)
        m=re.search(r'<meta property="og:image" content="([^"]+)">',h)
        if m: h=h.replace('<meta name="twitter:title"',f'<meta name="twitter:image" content="{m.group(1)}"><meta name="twitter:title"',1)
    open("skills/index.html","w").write(h); print("build_ci: skills page",k,"skills")
    return [canon]
