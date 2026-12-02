"""Generates use-case tags, slugs and static detail pages from tools.json."""
import subprocess as _sp,sys as _sys; _sp.run([_sys.executable,'scripts/update_latest_issue.py'])  # newsletter Latest issue (Oct 20 2026)
import json,re,html,os,build_extras,build_rich,build_related
t=json.load(open("tools.json"))
_sys.path.insert(0,"scripts")
from takedown_blocklist import blocked_tool as _blocked_tool
from maker_flag import check as _maker_check, badge_html as _maker_badge
_maker_check(t)  # submit-form sources must already carry maker_submitted + submitted
_kept=[]; _dropped=0
for _x in t:
    if _blocked_tool(_x): _dropped+=1
    else: _kept.append(_x)
if _dropped:
    print(f"takedown blocklist dropped {_dropped} listing(s) before build")
t=_kept
import build_logocheck; build_logocheck.run(t)  # stop the build if any tool lacks a valid local logo (Oct 18 2026)
# Sponsor bar on every page (build_sponsor.py). OFF until a sponsor is booked: set True and fill data/sponsor_bar.json, then rebuild.
SPONSOR_ENABLED = False
RULES=[("write code",r"cod|IDE|PR|ticket|repo|program"),("automate the browser",r"browser|web browser|headless"),("control a computer",r"computer-use|desktop|operating system|cloud computer"),
("build multi-agent systems",r"multi-agent|crew|swarm|subagent"),("build an agent",r"framework|SDK|library|toolkit|harness|Development Kit"),("research the web",r"research|search|web data|website|cited|papers"),
("voice & phone calls",r"voice|phone|(?<!tool )(?<!tool-)(?<!API )(?<!function )(?<!RPC )\bcall(s|ers?)?\b|speech|TTS|talk"),("automate workflows",r"workflow|automation|automate|Zapier|apps"),("build apps without code",r"prompt-to-app|full apps|web apps|No-code|no-code|Drag-and-drop|visually"),
("connect tools via MCP",r"MCP"),("run code safely",r"sandbox|Sandbox|secure|policies"),("monitor & evaluate agents",r"observab|trac|evals|monitor|Evals|evaluat"),
("give agents memory",r"memory|Memory"),("sales & support",r"sales|prospect|customer|account"),("make diagrams",r"diagram"),("computer vision",r"vision")]
# Film, TV, video and music categories (added Oct 18, 2026) get their own use-case tags; agent rules above don't fit media tools
MEDIA_CATS={"film & TV production","video generation","film & TV audio","music production"}
MEDIA_RULES=[("plan & storyboard",r"storyboard|screenplay|script coverage|pre-production|previs|shot list|call sheet"),("edit video",r"\bedit|rough cut|stringout|\bcuts?\b|timeline|footage"),
("generate video",r"video generat|text to video|image to video|video model|generate video|AI video generator"),("visual effects",r"\bVFX|composit|roto|motion capture|mocap|relight|camera track|upscal|enhanc|grading|color"),
("subtitles & transcripts",r"subtitle|caption|transcri"),("dub & localize",r"\bdub|lip.?sync|locali[sz]|translat"),("clean up audio",r"noise|dialogue|de-?reverb|repair|clean"),
("sound effects & Foley",r"sound effect|\bSFX|Foley|sound design"),("voiceover",r"voice ?over|narration|voice clon|voice convers|voices"),
("make music",r"song|music generat|compos|melod|beats?\b|singing|score|soundtrack"),("mix & master",r"\bmix|master"),("separate stems",r"\bstems?\b|vocal remov|separat|splitter|unmix")]
# Art, design, 3D & photo categories (added Oct 18, 2026): hand-set use_cases in tools.json are kept; ART_RULES only fill empty ones.
ART_CATS={"image generation","graphic design & branding","3D & concept art","photography & photo editing"}
ART_UC={"generate images","open image models","concept art","logos & branding","vectorize","UI design","design graphics","social posts & ads","generate 3D","animate characters","3D scanning","3D texturing","architecture visuals","real estate photos","cull photos","edit photos","edit in your style","retouch portraits","upscale images","restore photos","remove backgrounds","product photos","headshots","organize photos","protect artwork"}
ART_RULES=[("generate images",r"image generat|text-to-image|generat\w* images"),("concept art",r"illustrat|concept art"),("logos & branding",r"\blogos?\b|brand kit"),("vectorize",r"\bSVG\b|vectoriz"),
("UI design",r"\bUI\b|wireframe|mockup|prototyp"),("social posts & ads",r"social posts?|\bads?\b|ad creatives?"),("design graphics",r"graphic design|posters?|infographic"),("generate 3D",r"\b3D (?:models?|assets?|worlds?)|to 3D\b"),
("animate characters",r"rigg|character animation|mocap"),("cull photos",r"\bcull"),("retouch portraits",r"retouch|portrait"),("upscale images",r"upscal"),("remove backgrounds",r"background remov"),
("product photos",r"product photo|on-model"),("headshots",r"headshot"),("real estate photos",r"real[- ]estate|virtual stag"),("organize photos",r"photo librar|face recognition"),("edit photos",r"photo edit|raw editor")]
# Existing tools in other categories that also belong on the art task pages (explicit tags, Oct 18, 2026)
ART_XLINK_UC={"canva-mcp":["design graphics","social posts & ads"],"figma-mcp-server":["UI design"],"talk-to-figma-mcp":["UI design"],"framelink-figma-mcp":["UI design"],
"figma-console-mcp":["UI design"],"picsart-genai-mcp":["generate images","edit photos"],"icons8-mcp":["design graphics"],"brandfetch-mcp":["logos & branding"],
"logo-dev-mcp":["logos & branding"],"mcp-for-blender":["generate 3D"],"imagesorcery-mcp":["remove backgrounds"],"comfyui":["generate images","open image models"],
"adobe-firefly":["generate images"],"higgsfield":["generate images"],"dreamina":["generate images"],"luma-dream-machine":["generate images"],
"scenario":["concept art","generate 3D"],"intangible":["concept art"],"simulon":["concept art"]}
# Reviewed use cases that replace the keyword guess (Oct 19, 2026 PT). agent-resource-market: agent-to-agent discovery and coordination;
# its site says it does not claim MCP or A2A support, so the MCP & infra category default ("connect tools via MCP") would be wrong.
APP_CAT={"krea":"MultimediaApplication"}  # Oct 23 PT: per-tool JSON-LD applicationCategory overrides
LD_KW={"krea":["video generation","text to video","image to video"]}  # Oct 23 PT: extra JSON-LD keywords (Krea video refresh)
UC_SET={"disconfirmai":["research the web"],  # Nov 14 2026: maker correction. "account" in the approved description matched sales & support; this is a research workspace, not sales or support.
"priorivo":["research the web","connect tools via MCP"],  # Nov 15 2026: maker correction. Read-only technical SEO/indexability checks; "control a computer" was a keyword guess.
"morphic":["business agents","automate workflows"],  # Nov 15 2026: maker correction. AI assistant for Airbnb hosts, not a helpdesk/chat app.
"kling-ai":["video generation","connect tools via MCP"],  # Nov 13 2026: listing-edit. Hosted MCP for image/video workflows; MEDIA_RULES would drop the MCP tag and leave only the category fallback.
"1zheai":["write code","automate workflows","generate images"],  # Nov 9 2026: maker correction. "account" in the approved description matched sales & support; this is a developer API for coding assistants, text workflows and image apps.
"botsee":["automate workflows","connect tools via MCP"],  # Nov 5 2026: maker correction. "share of voice" (brand GEO) matched the voice rule; BotSee measures AI visibility, it does not handle phone or voice calls. tasks_exclude keeps it off the voice-agent task.
"editara":["edit photos","remove backgrounds","restore photos","upscale images"],
"puremidi":["make music"],
"lakewood-agents":["personal agents","research the web","automate workflows"],
"aiartflow":["generate images","remove backgrounds","upscale images","edit photos"],
"midiflow":["make music"],
"trybestspecs":["edit photos","retouch portraits"],
"machine-like":["business agents","sales & support","automate workflows"],
"kiwi":["business agents","sales & support","automate workflows"],
"lobstermatch":["build multi-agent systems","automate workflows"],
"tanatasa-beauty-mcp":["connect tools via MCP","automate workflows"],
"neverapply":["connect tools via MCP","automate workflows"],
"ai-music-mastering":["mix & master"],
"book-cover-generator":["design graphics","generate images"],
"raydo-agent-os":["control a computer","automate the browser","automate workflows"],
"zozo-hq":["write code","automate workflows"],  # Oct 24 PM PT: maker submissions
"reverse-image-location-geosolver":["connect tools via MCP","computer vision","research the web"],
"mach":["sales & support","research the web","automate workflows"],
"tta1":["voice & phone calls"],
"ccc":["write code","monitor & evaluate agents"],
"tokenrip":["build multi-agent systems","give agents memory","connect tools via MCP"],
"agiloop":["build apps without code","write code"],
"clipkai":["generate video","edit video"],
"pangolinfo-amazon-data-mcp":["connect tools via MCP","research the web"],
"imgs-ai":["generate images","edit photos"],
"menlo-insurance-mcp":["connect tools via MCP","automate workflows"],
"enhancewizard":["upscale images","restore photos","edit photos"],  # Oct 24 PT: maker submissions + discovery UC overrides
"pudding":["control a computer","automate the browser","write code"],
"orbi":["write code","automate workflows"],
"sora2-hub":["generate images","generate video"],
"massvai":["build apps without code","write code"],
"images-upscale":["upscale images","edit photos","remove backgrounds"],
"siphotoeditor":["edit photos","retouch portraits","remove backgrounds"],
"sigamegen":["games","build apps without code"],
"agenvas":["design graphics","generate images","edit photos"],
"my-green-robot":["personal agents","voice & phone calls","automate workflows"],
"codeaf":["write code","build multi-agent systems"],
"chatacademia":["research the web"],
"json2video-mcp":["connect tools via MCP","generate video"],
"secureauth-mcp-authority":["security & governance","connect tools via MCP"],
"fileaify":["write code","give agents memory","connect tools via MCP"],  # Oct 23 PT: maker submission (project context, vault-brokered credentials, human-approved actions, hosted MCP)
"diri-ai":["sales & support","voice & phone calls"],  # Oct 23 PT: maker submission (voice AI sales role-play with call reports)
"magic-studio":["headshots","generate images","remove backgrounds"],
"krea":["generate images","generate video","upscale images"],  # Oct 23 PT: Krea refresh (images + text/image-to-video + upscaling, per krea.ai/features/ai-video-generator)
"crolytics":["sales & support","connect tools via MCP","automate workflows"],  # Oct 23 PT: owner request (governed GTM agent workspace; GA4/Search Console/CMS via MCP)
"vellm":["generate video","connect tools via MCP"],  # Oct 23 PT: maker submission (photo-to-video templates with OAuth MCP)
"vidmoat":["edit video","connect tools via MCP"],"salestouch":["sales & support","connect tools via MCP"],  # Oct 23 PT: maker submissions (hosted AI video editor with MCP; LinkedIn MCP for sales agents)
"system-one-api":["build an agent","automate workflows"],"peekpanda":["research the web","social posts & ads","connect tools via MCP"],"hiredov":["business agents","automate workflows"],  # Oct 23 PT: maker submissions, hand-checked ("call logs" wrongly matched voice)
"flogpt":["voice & phone calls","sales & support"],  # Oct 22 PT: "website" keyword wrongly added research the web
"superagnt":["sales & support","research the web","social posts & ads"],  # Nov 6 2026: maker Ellie rewrite — marketing plugin for Claude/ChatGPT (outbound, SEO, ads); was MCP/memory stack
"gmapsscraper-ai":["sales & support","research the web","connect tools via MCP"],  # submission Oct 21: AI Google Maps lead scraper with REST API and MCP server
"metix-ai":["business agents","automate workflows"],  # submission Oct 21: AI recruiter agent (Mira) that sources, does approved outreach and books interviews
"playable-notes":["make music"],  # submission Oct 21: AI piano sheet music reader and arranger for teachers
"fireply-ai":["social posts & ads"],  # submission Oct 21: AI agent that finds X conversations and replies in your voice
"cliptalk":["generate video","edit video"],  # submission Oct 21: AI video agent for short-form social videos
"bidhelm":["social posts & ads","automate workflows"],  # submission Oct 21: AI marketing department (Google Ads, X); maker edit Oct 21: not customer support or sales outreach
"sphinx":["write code"],  # upkeep Oct 21: git push quiz hook for agent-written code
"reticle":["write code","monitor & evaluate agents"],  # upkeep Oct 21: verifies coding-agent work in the running app
"openknowledge":["give agents memory","productivity","write code"],  # daily discovery Oct 21: keyword guess gave control a computer
"cumora":["build multi-agent systems","productivity","give agents memory"],  # Oct 21: guess gave browser/computer/voice
"monocode":["write code"],  # Oct 21
"pr-lens":["write code","make diagrams"],  # Oct 21
"openappa":["security & governance","monitor & evaluate agents"],  # Oct 21: guess gave write code + voice
"hermex":["personal agents"],  # Oct 21
"wake":["write code"],  # Oct 21: guess gave computer + research
"superlog":["monitor & evaluate agents","automate workflows","write code"],  # Oct 21
"ida-mcp-hex-rays":["connect tools via MCP","security & governance"],  # Oct 21: guess gave automate the browser
"layerfs":["agent infra","run code safely","build multi-agent systems"],  # Oct 21: guess gave voice
"co-op-anything":["games","write code"],  # Oct 21
"tov":["write code"],  # Oct 21: "Tov song" tripped voice
"concat":["edit video","subtitles & transcripts","voiceover"],  # Oct 21
"onetake":["generate video","edit video"],  # Oct 21: guess gave make music
"opencomputer":["build an agent","run code safely","agent infra"],  # Oct 21
"fish-audio":["voiceover","voice & phone calls","build an agent"],  # Oct 21
"lvlz":["personal agents","automate the browser","business agents"],  # Oct 21: guess gave voice
"sundae":["personal agents","automate the browser"],  # Oct 21: guess gave sales & support
"wavespeed-mcp":["connect tools via MCP","generate images","generate video"],  # Oct 21
"trivago-mcp":["connect tools via MCP","research the web"],  # Oct 21: guess gave voice
"wren-x402-doctor":["crypto"],  # maker edit Oct 21: x402 seller tool; "30-day calls" tripped the voice rule
"wren-pre-sign-check":["security & governance","build an agent"],  # submission Oct 21: pre-sign wallet check API
"iart":["generate video","design graphics","voiceover"],  # submission Oct 20 PM: keyword guess gave subtitles & transcripts
"moltgate":["automate workflows"],  # submission Oct 20 PM: "research task" keyword added research the web
"ai-memory":["give agents memory","write code"],  # upkeep Oct 20 PM: keyword guess added build an agent
"smolvm":["run code safely"],"lemonade":["models & local runtimes"],"recall-ai":["voice & phone calls","connect tools via MCP"],"agentic-scientist":["research the web"],"opengcua":["control a computer","automate the browser"],  # upkeep Oct 20 2026 PT: keyword guess added write code / evals
"robylon":["sales & support","voice & phone calls","automate workflows"],"agent-resource-market":["build multi-agent systems"],
# Oct 20, 2026 PT weekly batch: keyword rules mis-tagged these (e.g. "extracts" -> monitor, "browser interface" -> browser automation, "phone number" -> code), so pinned by hand
"mem0":["give agents memory","build an agent"],"zcode":["write code","build multi-agent systems"],"andee":["control a computer","voice & phone calls"],
# Oct 20, 2026 PT afternoon discovery: keyword guess added computer use / browsing / email / multi-agent
"memmy":["give agents memory","personal agents"],"thclaws":["build an agent","models & local runtimes"],"tel-agent":["voice & phone calls","sales & support"],"open-kritt":["security & governance"],
"bops":["automate workflows","control a computer","voice & phone calls"],"graphicle":["give agents memory","write code","connect tools via MCP"],"shipyard":["write code"],
"puter-ai-builder":["build apps without code"],"agentenv-framework":["monitor & evaluate agents","build an agent","connect tools via MCP"],"vicoa":["write code","build multi-agent systems"],
"halofy":["run code safely","connect tools via MCP"],"hiroute":["write code"],"sentio":["automate workflows","connect tools via MCP"],"agent-tincan":["build multi-agent systems","connect tools via MCP"],
"robottraining-jobs":["connect tools via MCP","research the web"],  # Oct 19 PT audit: "hiring data" tripped the customer/sales rule; it is a job board + MCP server, not customer support
"ceofans":["business agents","automate workflows"],
"9bot":["connect tools via MCP","automate workflows"],
"pragor":["security & governance","build multi-agent systems"],  # Pragor (Oct 19 PT, maker request): coordination and governance layer for people and agents, not an autonomous agent; the keyword guess would add "write code"
"cosvoice":["voice & phone calls","connect tools via MCP"],  # CosVoice (Oct 20 PT, owner): phone/email for AI assistants; keyword guess would add "write code" (mentions Cursor, repo)
"mailveri-mcp":["connect tools via MCP"],
"1lookup":["connect tools via MCP"],  # Nov 19 2026: phone/email/IP validation MCP. "phone" would tag it as voice calls.
"builditomi":["build apps without code"],  # Nov 20 2026: app builder. The approved sentence says "website", which the keyword rule would tag as research.
# Oct 20, 2026 PT morning discovery: keyword rules mis-tagged these ("call"/"phone" -> voice, "browser" -> browser automation, "search" -> research), so pinned by hand
"opcode":["write code"],"memori":["give agents memory","build an agent"],"cloudcli":["write code"],"xerj":["give agents memory","connect tools via MCP"],
"onlook":["build apps without code","write code"],"agentos":["run code safely","write code"],"agent-sandbox-kubernetes":["run code safely","automate the browser"],
"pooled":["build an agent"],"thinkwatch-lite":["security & governance","write code"],"eleven":["security & governance","write code"],"hy-memory":["give agents memory"],
"oneuptime-mcp":["connect tools via MCP"],"openlayer-mcp":["monitor & evaluate agents","connect tools via MCP"],"mapbox-mcp":["connect tools via MCP"],
"browserstack-mcp":["connect tools via MCP","write code","automate the browser"],"phase":["security & governance"],"zapia":["personal agents","research the web"],
"agentbay":["run code safely","automate the browser","control a computer"],"microsoft-copilot-studio":["build apps without code","build an agent","connect tools via MCP"],
"reason-network":["write code","build multi-agent systems"]}  # MailVeri MCP: email/list verification; kept off customer support (not a support desk); the keyword guess would add "write code"  # CEOFans: the keyword guess would tag it "write code" (it mentions Codex) and "control a computer" ("desktop")
import datetime as _dt
from zoneinfo import ZoneInfo as _Z
_c=(_dt.datetime.now(_Z("America/Los_Angeles")).date()-_dt.timedelta(days=13)).isoformat()
# Slugs that must not follow the display name (Nov 8 2026): MagenticLite keeps its indexed magentic-ui URL (PR #70 renamed the tool);
# names with accents keep a readable ASCII slug.
SLUG_PIN={"Grok Build (formerly Cursor)":"cursor","MagenticLite":"magentic-ui","Está no Ir for Bots":"esta-no-ir-for-bots","Sandstorm (formerly forkd)":"forkd","MachGTM":"mach","MausBot (OpenMausBot)":"openmausbot","1Lookup MCP":"1lookup"}  # Nov 15 2026: keep /tools/openmausbot.html after the MausBot rename. Nov 19 2026: 1Lookup MCP keeps /tools/1lookup.html. Nov 30 2026: Grok Build (formerly Cursor) keeps /tools/cursor.html.
GH=json.load(open("data/github.json")) if os.path.exists("data/github.json") else {}
for x in t:
    x["new"]=(not x.get("seed")) and x.get("added","")>=_c and "discontinued" not in x.get("maturity","").lower()  # seed = starting catalog (launch Oct 14 + bulk import Oct 16), never "new"
    d=x["name"]+" "+x["description"]+" "+x["category"]
    if x["category"] in ART_CATS:
        _k=[u for u in (x.get("use_cases") or []) if u in ART_UC]
        x["use_cases"]=_k or [u for u,p in ART_RULES if re.search(p,x["name"]+" "+x["description"],re.I)][:3] or [x["category"]]
    else: x["use_cases"]=([u for u,p in MEDIA_RULES if re.search(p,x["name"]+" "+x["description"],re.I)][:3] or [x["category"]]) if x["category"] in MEDIA_CATS else ([u for u,p in RULES if re.search(p,d)][:3] or [x["category"]])
    x["slug"]=SLUG_PIN.get(x["name"]) or re.sub(r"[^a-z0-9]+","-",x["name"].lower()).strip("-")
    if x["slug"] in ART_XLINK_UC: x["use_cases"]=list(dict.fromkeys(x["use_cases"]+ART_XLINK_UC[x["slug"]]))
    if x["slug"] in UC_SET: x["use_cases"]=list(UC_SET[x["slug"]])
    if os.path.exists(f"assets/logos/{x['slug']}.png"): x["logo"]=f"assets/logos/{x['slug']}.png"
    else: x.pop("logo",None)
    _g=GH.get(x["slug"]) or {}
    if x.get("github") and _g.get("stars") is not None:
        x["github_stars"]=_g["stars"]
        if _g.get("fetched"): x["stars_checked"]=_g["fetched"]
json.dump(t,open("tools.json","w"),indent=2,ensure_ascii=False)
import build_counts; build_counts.write(t)  # data/site_counts.json before any page that prints a total
os.makedirs("tools",exist_ok=True)
import csp as _csp
e=_csp.escape  # maker text and URLs; quote=True so a quote cannot break an attribute
sponsored_rel=build_extras.sponsored_rel  # rel=sponsored helper (Nov 18 2026, indexing hygiene); implemented in build_extras so tests can import it without running the build
tpl=open("data/detail.tpl").read()
SOC=[("x.com","X"),("twitter.com","X"),("discord.gg","Discord"),("discord.com","Discord"),("reddit.com","Reddit"),("github.com","GitHub"),("linkedin.com","LinkedIn"),("youtube.com","YouTube")]
def soc_lab(u):
    h=re.sub(r"^https?://(www\.)?","",u).split("/")[0].lower()
    return next((l for d,l in SOC if h==d),None)
def demo_row(x):
    # maker demo video. Served from our own domain (CSP default-src 'self' blocks off-site media), poster + link to the maker's original
    v=x.get("demo_video")
    if not v: return ""
    src=x.get("demo_video_local") or v
    pos=x.get("demo_poster")
    pa=f' poster="{e(pos)}"' if pos else ""
    return f'<h2 style="font-size:16px;margin-bottom:10px">Demo video</h2><div style="margin-bottom:32px;max-width:100%"><video controls preload="none" playsinline{pa} style="display:block;width:100%;max-width:100%;height:auto;aspect-ratio:16/9;border-radius:10px;background:#000" aria-label="{e(x["name"])} demo video"><source src="{e(src)}" type="video/mp4"></video><p style="margin:8px 0 0;font-size:14px"><a href="{e(v)}" target="_blank" rel="nofollow noopener noreferrer">Watch the original demo video ↗</a> (MP4, from the maker)</p></div>'
def soc_row(x):
    # verified official social links only (tools.json "socials"); no block when empty
    ls=[(u,soc_lab(u)) for u in x.get("socials") or [] if soc_lab(u)]
    if not ls: return ""
    a="".join(f'<a class="b" href="{e(u)}" target="_blank" rel="nofollow noopener noreferrer" aria-label="{e(x["name"])} on {l}">{l} ↗</a>' for u,l in ls)
    return f'<h2 style="font-size:16px;margin-bottom:10px">Official channels</h2><div class="badges soc" style="margin-bottom:32px;flex-wrap:wrap">{a}</div>'

REL=build_related.pick(t)  # similarity + load-balanced, so no tool in a category is left unlinked
build_rich.REL=REL
for x in t:
    rel=REL[x["slug"]]
    relh="".join(f'<a class="card" href="{y["slug"]}.html"><div class="ct">{build_extras.ico(y,"../","sm")}<h3 style="flex:1">{e(y["name"])}</h3></div><p>{e(y["description"])}</p></a>' for y in rel)
    facts=[("Category",x["category"]+(" · "+", ".join(x["tags"]) if x.get("tags") else "")),("Audience","For builders" if x["audience"]=="builders" else "Ready to use"),("Pricing",(x.get("pricing_detail") or x["pricing"])),("Maturity",x["maturity"])]
    if x.get("github_stars") is not None: facts.append(("GitHub stars",f'{x["github_stars"]:,} (as of {x.get("stars_checked") or x["verified"]})'))
    if x.get("added"): facts.append(("Added",x["added"]))
    facts.append(("Link checked",x["verified"]))
    fh="".join(f"<dt>{e(a)}</dt><dd>{e(b)}</dd>" for a,b in facts)
    g=GH.get(x["slug"]) or {}
    if g.get("release_tag") and x.get("github"):
        _tg=g["release_tag"] if len(g["release_tag"])<=22 else g["release_tag"][:21]+"…"
        fh+=f'<dt>Latest release</dt><dd><a href="{e(g.get("release_url") or x["github"].rstrip("/")+"/releases")}" target="_blank" rel="noopener noreferrer" title="{e(g["release_tag"])} · GitHub data fetched {e(g.get("fetched",""))}">{e(_tg)}</a>, {e(_dt.date.fromisoformat(g["release_date"]).strftime("%b %-d, %Y"))}</dd>'
    fh+=f'<dt>Listing</dt><dd><a class="suggestedit" href="../submit.html?type=update&amp;tool={x["slug"]}" rel="nofollow">Suggest an edit</a></dd>'
    if g.get("pushed") and x.get("github"): fh+=f'<dt>Last commit</dt><dd title="GitHub data fetched {e(g.get("fetched",""))}">{e(_dt.date.fromisoformat(g["pushed"]).strftime("%b %-d, %Y"))}</dd>'
    uc="".join(f'<a class="b uc" rel="nofollow" href="../?uc={e(u)}#directory">{e(u)}</a>' for u in x["use_cases"])
    uc+="".join(f'<a class="b uc" href="../categories/{build_extras.catslug(c)}.html">Also see: {e(c)}</a>' for c in build_extras.media_xlink_cats(x["slug"]))
    prim=build_extras.su(x.get("website") or x["url"])
    host=re.sub(r"^https?://(www\.)?","",prim).split("/")[0]
    gh=build_extras.su(x.get("github","")) if x.get("github") else ""
    ghb=f' <a class="btn" href="{e(gh)}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>' if gh and gh!=prim else ""
    # maker-requested setup/docs link (tools.json "docs_url" + optional "docs_label"); no button when empty
    if x.get("docs_url"): ghb+=f' <a class="btn" href="{e(x["docs_url"])}" target="_blank" rel="noopener noreferrer">{e(x.get("docs_label") or "Docs")} ↗</a>'
    aud="builders" if x["audience"]=="builders" else "people who want a ready-to-use product"
    about=f'<h2 style="font-size:16px;margin-bottom:10px">About {e(x["name"])}</h2><p style="margin:0 0 28px">{e(x["name"])} is listed in our {e(x["category"])} category and is aimed at {aud}. {e(x["description"])} Pricing, as the maker states it: {e((x.get("pricing_detail") or x["pricing"]))}. Maturity: {e(x["maturity"])}. We last checked the official link on {e(x["verified"])}.</p>'
    maker_cta='<p class="quiet-feature"><a href="../sponsor.html">Get featured</a></p>'
    botstore=""
    out=tpl.replace("{{META}}",e(build_extras.meta(x))).replace("{{MAKER_CTA}}",maker_cta).replace("{{ABOUT}}",about).replace("{{BOTSTORE}}",botstore).replace("{{CATSLUG}}",build_extras.catslug(x["category"]))
    for k,v in {"ICO":build_extras.ico(x,"../","lg"),"NAME":e(x["name"]),"DESC":e(x["description"]),"URL":e(build_extras.utm(x.get("visit_url") or prim,x)),"HOST":e(host),"GHBTN":ghb,"FACTS":fh,"UC":uc,"REL":relh,"SLUG":x["slug"],"CAT":e(x["category"]),"PRICE":e(x["pricing"]),"BADGE":build_extras.badge_html(x),"MCPCHECK":build_extras.mcp_check_html(x),"CMP":build_extras.cmp_links(x,t),"NEW":(('<span class="b new">New</span>' if x["new"] else "")+(f'<span class="b added">Added {_dt.date.fromisoformat(x["added"]).strftime("%b %-d, %Y")}</span>' if x.get("added") else ""))}.items():
        out=out.replace("{{"+k+"}}",v)
    # Archived GitHub repo label (tools.json "repo_archived": true, owner-approved Oct 22 2026)
    if x.get("repo_archived"):
        out=out.replace('<div class="badges">','<div class="badges"><span class="b warn" title="The GitHub repository is archived (read-only) and no longer updated.">Archived repo</span>',1)
    # Visible status note for archived or stale listings (tools.json "status_note", owner-approved Oct 18 2026)
    if x.get("status_note"):
        _arch=x.get("maturity","").lower().startswith(("archived","discontinued"))
        if _arch or not x.get("repo_archived"):
            out=out.replace('<div class="badges">','<div class="badges"><span class="b warn">'+(("Discontinued" if "discontinued" in x.get("maturity","").lower() else "Archived") if _arch else "No recent updates")+'</span>',1)
        out=out.replace('<p class="lede">'+e(x["description"])+'</p>','<p class="lede">'+e(x["description"])+'</p><p class="statusnote" role="note" style="margin:-6px 0 16px;padding:10px 14px;border:1px solid #b45309;border-radius:10px;font-size:14px">⚠️ '+e(x["status_note"])+'</p>',1)
    # Maker-submitted listings (tools.json "maker_submitted": true + "submitted": YYYY-MM-DD, Pacific): small badge by the name (standing perk, Oct 18 2026)
    if x.get("maker_submitted"):
        out=re.sub(r'(<div class="badges">.*?)(</div>\s*<h1 class="icoh")',lambda m:m.group(1)+_maker_badge(x)+m.group(2),out,count=1,flags=re.S)
    # Moves funds label (Oct 21 2026, owner-approved): tools that can sign or send transactions from a wallet
    if x.get("moves_funds"):
        out=re.sub(r'(<div class="badges">.*?)(</div>\s*<h1 class="icoh">)',lambda m:m.group(1)+'<span class="b funds" title="Can move money: this tool can sign or send crypto transactions from a connected wallet. Use spend limits, a separate wallet and human approval for large amounts.">⚠ Moves funds</span>'+m.group(2),out,count=1,flags=re.S)
        out=out.replace('<p class="lede">'+e(x["description"])+'</p>','<p class="lede">'+e(x["description"])+'</p><p class="fundsnote" role="note"><b>⚠ Moves funds.</b> This tool can sign or send crypto transactions from a connected wallet. Give it a separate wallet with only what it needs, set spend limits, and keep human approval on for large amounts. Not financial advice.</p>',1)
    out=out.replace('<h2 style="font-size:16px;margin-bottom:10px">Use cases</h2>',soc_row(x)+demo_row(x)+'<h2 style="font-size:16px;margin-bottom:10px">Use cases</h2>',1)
    B="https://agentscouthq.com/";pg=f"{B}tools/{x['slug']}.html"
    out,_rich=build_rich.apply(out,x,t,build_extras.catslug,prim,B)
    if _rich: out=out.replace(about,(about+_rich[0]) if _rich[4:]==("lite",) else _rich[0],1)  # lite entries keep the About paragraph (additive)
    ld={"@context":"https://schema.org","@graph":[{"@type":"WebPage","@id":pg,"url":pg,"name":f"{x['name']}: what it does, pricing and alternatives","dateModified":x["verified"],"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B},
        "about":{"@type":"SoftwareApplication","name":x["name"],"description":x["description"],"url":prim,**({"sameAs":([gh] if gh and gh!=prim else [])+[u for u in x.get("socials") or [] if soc_lab(u)]} if (gh and gh!=prim) or x.get("socials") else {}),**({"codeRepository":gh} if gh else {}),"applicationCategory":APP_CAT.get(x["slug"],"DeveloperApplication" if x["audience"]=="builders" else "BusinessApplication"),"keywords":", ".join(dict.fromkeys([x["category"]]+x["use_cases"]+LD_KW.get(x["slug"],[])))}},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":x["category"],"item":f"{B}categories/{build_extras.catslug(x['category'])}.html"},{"@type":"ListItem","position":3,"name":x["name"],"item":pg}]}]}
    if _rich:
        ld["@graph"][0]["name"]=_rich[3]; ld["@graph"][0]["about"]={**ld["@graph"][0]["about"],**_rich[1]}; ld["@graph"].append(_rich[2])
    import build_api as _ba
    _ab=ld["@graph"][0]["about"]
    if "operatingSystem" not in _ab: _ab["operatingSystem"]=", ".join(_ba.platforms(x))
    _pt=_ba.tag(x["pricing"])
    _ofs=_ab.get("offers")
    _ofl=_ofs if isinstance(_ofs,list) else ([_ofs] if isinstance(_ofs,dict) else [])
    if _pt in ("free","freemium") or any(isinstance(o,dict) and str(o.get("price",""))=="0" for o in _ofl): _ab["isAccessibleForFree"]=True
    elif _pt=="paid": _ab["isAccessibleForFree"]=False
    if "offers" not in _ab and _pt=="free": _ab["offers"]={"@type":"Offer","price":"0","priceCurrency":"USD","description":x.get("pricing_detail") or x["pricing"]}
    def _schema_text(v):
        return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",str(v or ""))).strip()
    def _scrub(node):
        if isinstance(node,dict):
            for k,v in list(node.items()):
                if k in ("description","text","name") and isinstance(v,str): node[k]=_schema_text(v)
                else: _scrub(v)
        elif isinstance(node,list):
            for v in node: _scrub(v)
    _scrub(ld)
    out=out.replace("</head>",'<script type="application/ld+json">'+json.dumps(ld,ensure_ascii=False).replace("<","\\u003c")+"</script></head>",1)
    import tool_banner
    out=tool_banner.ensure(out)  # Bot Store strip from data/detail.tpl, on every new tool page
    out=sponsored_rel(out,x["slug"],host)  # rel=sponsored on the tool's own-host links (paid placement)
    open(f"tools/{x['slug']}.html","w").write(out)
    if x["slug"]=="lovable":
        import build_lovable; build_lovable.run()  # packs section, re-applied after later rewrites
print(len(t),"pages")
build_extras.build(t)
import build_api
build_api.build(t)
import build_reviews
build_reviews.run(t)  # ratings & reviews section + JSON-LD (real data only)

# Keep homepage static counts in sync with tools.json
def _sync_index_counts():
    import re, json as _j, datetime as _dt
    n = len(_j.load(open("tools.json")))
    s = open("index.html").read()
    try:
        _api=_j.load(open("api/tools.json"))
        _lc_raw=_api.get("last_checked","") if isinstance(_api,dict) else ""
        _y,_m,_d = map(int, _lc_raw.split("-"))
        _lc = _dt.date(_y,_m,_d).strftime("%b %-d, %Y")
    except Exception:
        # TASK-22 (Nov 18 2026): the badge date is Pacific time, never the
        # container's UTC date — an evening-PT build stamped tomorrow's date.
        _lc = _dt.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().strftime("%b %-d, %Y")
    # TASK-18: the homepage title (and its og/twitter mirrors) carries no catalog total.
    s = re.sub(r"AgentScout: \d[\d,]* AI Agent Tools &amp; MCP Servers \(2026\)", "AgentScout: AI Agent Tools & MCP Servers (2026)", s)
    s = re.sub(r"Directory of \d[\d,]* link-checked", f"Directory of {n:,} link-checked", s)
    s = re.sub(r'(id="s-eyebrow">)\d[\d,]* tools · Links checked [^<]+', lambda m: m.group(1) + f"{n:,} tools · Links checked " + _lc, s)
    s = re.sub(r'(id="s-total">)\d[\d,]*', lambda m: m.group(1) + f"{n:,}", s)
    try:
        _mcp = int(_j.load(open("data/site_counts.json")).get("mcp_servers") or 0)
    except Exception:
        _mcp = sum(1 for _x in _j.load(open("tools.json")) if _x.get("category") == "MCP servers")
    s = re.sub(
        r'(<a href="categories/mcp-servers.html"><b)(?: id="s-mcp")?(>)\d[\d,]*',
        lambda m: m.group(1) + ' id="s-mcp"' + m.group(2) + f"{_mcp:,}",
        s,
        count=1,
    )
    # homepage JS re-renders the counts from tools.json: keep thousands separators (Oct 18 2026)
    s = s.replace('$("s-total").textContent=d.length;$("s-eyebrow").textContent=$("s-eyebrow").textContent.replace(/^\\d+/,d.length)','$("s-total").textContent=d.length.toLocaleString("en-US");$("s-eyebrow").textContent=$("s-eyebrow").textContent.replace(/^[\\d,]+/,d.length.toLocaleString("en-US"))')
    s = s.replace('fetch("tools.json",{cache:"no-cache"})', 'fetch("tools.json")')
    # Filter chips (?uc= / ?cat=) are homepage query variants. Static GitHub Pages
    # cannot emit a noindex robots meta only for those URLs, so the links themselves
    # carry rel="nofollow". Idempotent: only the form without rel is rewritten.
    s = s.replace('<a class="cattile" href="?cat=', '<a class="cattile" rel="nofollow" href="?cat=')
    s = s.replace('<a class="cattile" href="?uc=', '<a class="cattile" rel="nofollow" href="?uc=')
    # Homepage VideoObject / poster alt: floor-rounded public headlines
    # (6,000+ / 3,200+) derived from tools.json, not a stale literal.
    import build_counts as _bc
    _ht = _bc.headline_tools_label(n)
    _hm = _bc.headline_mcp_label(_mcp)
    _nrev = _bc.indexable_tool_pages()
    s = re.sub(
        r"Live Verification Terminal \([^)]*AI [Aa]gents?[^)]*MCP [Ss]ervers?\)",
        f"Live Verification Terminal ({_ht} & {_hm})",
        s,
    )
    s = re.sub(
        r"indexes [\d,]+(?:\+)? AI agent tools and [\d,]+(?:\+)? MCP servers daily",
        f"indexes {_ht} and {_hm} daily",
        s,
    )
    s = re.sub(
        r"verifying [\d,]+(?:\+)? AI agent tools and [\d,]+(?:\+)? MCP servers daily",
        f"verifying {_ht} and {_hm} daily",
        s,
    )
    s = _stamp_reviewed_count(s, _nrev)
    # main landmark for screen readers (a11y audit Oct 18 2026): hero through the newsletter box, footer stays outside
    if "<main" not in s and '<header class="hero">' in s and "<footer" in s:
        s = s.replace('<header class="hero">', '<main id="main"><header class="hero">', 1)
        i = s.rfind("<footer"); s = s[:i] + "</main>\n" + s[i:]
    open("index.html", "w").write(s)
def _stamp_reviewed_count(s=None, nrev=None):
    """Homepage 'full review pages' uses sitemap tool URLs, after the thin-page prune."""
    import build_counts as _bc
    write = s is None
    if nrev is None:
        nrev = _bc.indexable_tool_pages()
    if s is None:
        if not os.path.exists("index.html"):
            return ""
        s = open("index.html", encoding="utf-8").read()
    # The live attribute is data-live-reviewed> with no quote. The quoted form
    # never matched, so the sentence kept the pre-prune catalog total.
    s2, _n = re.subn(r'(data-live-reviewed"?>)[\d,]*', lambda m: m.group(1) + f"{int(nrev):,}", s, count=1)
    if write and s2 != s:
        open("index.html", "w", encoding="utf-8").write(s2)
    return s2
_sync_index_counts()
import build_recent
build_recent.build(t)

import build_sponsor
# sponsor.html is frozen (Oct 20 2026): rebuilt only when missing or SPONSOR_REBUILD=1, and restored byte-for-byte at the end of the
# build so sitewide passes (asset versions, nav, footer, live stats) never touch the hidden page.
build_sponsor.page(t)  # public sponsor & packages page (sponsor.html)
import build_bot_templates; build_bot_templates.run()  # extra Bot templates from data/bot-templates-extra.json (Oct 21 2026)
import build_prompts; build_prompts.run()  # /prompts/ library from data/prompts.json (Nov 18 2026)
import build_tasks
build_tasks.sitewide(t)
import build_sections
build_sections.build(t)
import build_pick
build_pick.pick(t)
import build_links
import build_openapi
build_openapi.run()  # /openapi.json + /.well-known/openapi.json from the real api/*.json (Oct 21 2026)
build_links.run(t)
import build_seo; build_seo.run(t)
import build_seo_new; build_seo_new.run(t)  # keyword-targeted titles/descriptions for new pages (Oct 21 2026)
import build_ci; build_ci.home(t)  # MCP line, og/twitter desc, free-listing comparison (Oct 22 2026); after build_seo_new, which rewrites the homepage about block
import build_fresh; build_fresh.run(t)  # Updated dates, dateModified, quick comparison tables (Oct 18 2026)
import build_aeo; build_aeo.run(t)  # quick answer + ranked table + verified date on best/mcp/s pages (Oct 22 2026)
import build_listlogos; build_listlogos.run(t)  # logos next to tool names in tables and inline tool lists (Oct 18 2026)
import build_og; build_og.run(t)  # per-page share images (Oct 18 2026)
build_logocheck.listings_gate()  # stop the build if any tool link in a listing lacks its logo (Oct 18 2026)
import build_lighten; build_lighten.run(t)  # lighter leaderboard, writing-code and mcp-servers pages (Oct 22 2026)
import build_fonts; build_fonts.run()  # self-hosted Inter on every page (idempotent)
import build_intlinks; build_intlinks.run(t)  # Popular lists chips on hubs + footer line site-wide (home pills removed Nov 9 2026)
import build_fix1022; build_fix1022.run(t)  # category options in HTML, agent.json copy, lighter free-tools/new pages (Oct 22 2026)
import build_aeo as _baeo; _baeo.sync_entity_schema()
build_sponsor.page(t)  # refresh with final sitemap.xml count
build_tasks.submit_page(t)
import build_bot_store; build_bot_store.pages(t)
import build_videos; build_videos.pages(t)
build_sponsor.apply_bar(SPONSOR_ENABLED)  # last step: adds the bar when on, removes it when off
build_tasks.sitewide(t)

import build_seo_new as _bsn; _bsn.bt_rename(); _bsn.unify_all_nav_and_footer(); _bsn.sync_animations(t); _bsn.charset_first()  # charset within first 1024 bytes (Oct 21 2026)
import build_lovable; build_lovable.run()  # after every tools/*.html rewrite: 25 AI Agent Packs on /tools/lovable.html
import build_status; build_status.apply(t)  # link-check evidence, status.json, best-page dates already in build_aeo
import build_seo_trim; build_seo_trim.run(t)  # title<=60 / desc<=156 trims, /best/ index Quick answer, Verification card on every listing (owner-approved Oct 29 2026)
import build_alt; build_alt.run(t)  # descriptive alt text on tool logos (Search Console playbook, Nov 17 2026)
import build_title_brand; build_title_brand.run()  # every page <title> keeps ' · AgentScout'; over-cap titles lose description words, never the brand. Fails the build if any title lacks it (owner rule Dec 2 2026)
# Relevance check (Oct 18, 2026): flag any tasks/, s/, for/ or best/ page with >10% off-topic tools; the build exits 1 so nothing gets committed
import subprocess as _sp, sys as _sys
import build_counts as _bcounts
_bcounts.refresh_pages()  # sitemap.xml is final; rewrite the page total and the files that quote it
import build_aeo as _baeo_counts
_baeo_counts.write_llms_full(t)
import build_openapi as _bapi_counts
_bapi_counts.build_commerce_files(json.load(open("api/tools.json", encoding="utf-8")))
build_sponsor.page(t)
build_tasks.sitewide(t)  # sponsor.html was just rewritten; put the shared scripts back
if _sp.run([_sys.executable,"scripts/check_relevance.py","--strict","--write"]).returncode: print("BUILD FAILED: relevance check (see data/relevance_report.json)"); _sys.exit(1)

# Thin tool pages and the daily index cap. Runs after the exit hooks that rewrite HTML and sitemap
# (featured, GA, lastmod) and before Pagefind, which only indexes sitemap URLs that are not noindex.
ENRICH_FIELDS=("long","who","features","pros","cons","setup","faq","pricing","pricing_v","mcp")
THIN_WORDS=80
NEW_TOOL_CAP=None  # no daily limit on new full tool pages (owner removed the 2-a-day cap, 2 Dec 2026). Today's new pages are still listed in data/index_admit.json.
HOLD_BATCH=3  # data/index_hold.json releases its dated batches three slugs at a time, one batch a day. Unrelated to the removed cap.
def _tool_rich():
    import build_rich
    return build_rich.R
def _unique_words(x,rich):
    """Words of the listing plus enrichment prose. Boilerplate FAQ from the auto layer is not included."""
    parts=[x.get("description") or ""]
    r=rich.get(x["slug"]) or {}
    parts+=[p for p in (r.get("long") or []) if isinstance(p,str)]
    if isinstance(r.get("who"),str): parts.append(r["who"])
    for key in ("features","pros","cons","setup"):
        parts+=[p for p in (r.get(key) or []) if isinstance(p,str)]
    for q in r.get("faq") or []:
        if isinstance(q,(list,tuple)): parts+=[str(p) for p in q]
    return len(re.findall(r"[A-Za-z0-9']+"," ".join(parts)))
def _has_enrichment(x,rich):
    r=rich.get(x["slug"]) or {}
    if any(r.get(k) for k in ENRICH_FIELDS): return True
    # First-party MCP probe (Nov 18 2026, indexing content): a server that responded
    # to our own handshake counts as enriched. Admission is decided in apply_thin_page_rule (there is
    # no daily new-page cap); this only changes the enriched signal.
    return build_extras.mcp_responded(x["slug"])
def _is_thin_tool(x,rich):
    """Short or boilerplate tool copy with no enrichment fields. Enriched pages are not thin."""
    if _has_enrichment(x,rich): return False
    return _unique_words(x,rich)<THIN_WORDS
def _well_filled(x,rich):
    """A full indexable page needs a real description, features, use cases and a logo."""
    if len(re.findall(r"[A-Za-z0-9']+", x.get("description") or ""))<12: return False
    if not any(str(u).strip() for u in (x.get("use_cases") or [])): return False
    feats=(rich.get(x["slug"]) or {}).get("features") or []
    if not any(isinstance(p,str) and p.strip() for p in feats): return False
    logo=x.get("logo") or ""
    return logo==f"assets/logos/{x['slug']}.png" and os.path.isfile(logo)
def apply_thin_page_rule(tools):
    """Tool pages under 80 unique words and with no enrichment fields get noindex,follow and leave sitemap.xml.
    They still render and stay linked. There is no daily limit on new full tool URLs. A new
    full page, including a catalog_only row promoted by dropping that flag, needs a real description, features,
    use cases and a logo. Thin pages stay noindex. catalog_only listings are
    always noindex and never take a slot, even when the blurb is long. Returns counts for the build log."""
    import datetime as _d
    from zoneinfo import ZoneInfo as _Zi
    rich=_tool_rich()
    today=_d.datetime.now(_Zi("America/Los_Angeles")).date().isoformat()
    state_path="data/index_admit.json"
    try: state=json.load(open(state_path))
    except Exception: state={}
    admitted=dict(state.get("admitted") or {})
    slots=list((state.get("slots") or {}).get(today) or [])
    by={x["slug"]:x for x in tools}
    if not state.get("seeded"):
        for x in tools:
            if x.get("catalog_only"): continue
            if (x.get("added") or "")<today and not _is_thin_tool(x,rich):
                admitted.setdefault(x["slug"], x.get("added") or "1970-01-01")
        state["seeded"]=True
    import index_hold as _ih
    try: _hold=json.load(open("data/index_hold.json"))
    except Exception: _hold={}
    # Dated batches stay noindex until that LA date, one batch of HOLD_BATCH per day.
    held=_ih.held_slugs(today, _hold, state, HOLD_BATCH)
    # Owner rule: protected listings (data/protected_catalog_only.json, Kagi Search) stay
    # catalog_only and noindex. The build fails if one of them ever loses that flag.
    try: _prot=set(json.load(open("data/protected_catalog_only.json")).get("slugs") or [])
    except Exception: _prot=set()
    for _ps in sorted(_prot):
        if _ps in by and not by[_ps].get("catalog_only"):
            raise SystemExit(f"build_site: protected listing {_ps} must stay catalog_only and noindex")
    held=set(held)|_prot
    # Slots are today's new full pages. A promoted catalog_only row stays in the count
    # after it is enriched, so a second build the same day does not open another batch.
    slots=[s for s in slots if s in by and s not in held and not by[s].get("catalog_only") and _well_filled(by[s],rich) and not _is_thin_tool(by[s],rich)]
    noindex=[]; queued=[]; indexed=[]
    for x in sorted(tools, key=lambda z:((z.get("added") or ""), z["slug"])):
        slug=x["slug"]
        if x.get("catalog_only"):
            noindex.append(slug); continue
        enr=_has_enrichment(x,rich) and slug not in held; thin=_is_thin_tool(x,rich) or slug in held
        grandfather=admitted.get(slug,"") not in ("", today) and admitted.get(slug,"")<today
        filled=_well_filled(x, rich)
        if enr or (not thin and (grandfather or slug in slots)):
            # Pages admitted on an earlier day stay. A new full page, including one
            # promoted out of catalog_only, has to be well-filled and takes a slot.
            if not grandfather:
                if not filled:
                    noindex.append(slug)
                    if filled and not thin: queued.append(slug)
                    continue
                if slug not in slots: slots.append(slug)
            admitted.setdefault(slug, today if enr and slug not in admitted else admitted.get(slug, today))
            indexed.append(slug); continue
        if thin or not filled:
            noindex.append(slug); continue
        slots.append(slug); admitted[slug]=today; indexed.append(slug)
    state["admitted"]=admitted
    state.setdefault("slots",{})[today]=slots
    state["queued"]=queued
    json.dump(state, open(state_path,"w"), indent=1)
    B="https://agentscouthq.com/"
    drop={f"{B}tools/{s}.html" for s in noindex}
    robots='<meta name="robots" content="noindex,follow">'
    for slug in noindex:
        path=f"tools/{slug}.html"
        if not os.path.exists(path): continue
        html_s=open(path,encoding="utf-8").read()
        if 'name="robots" content="noindex' in html_s: continue
        if re.search(r'<meta name="robots" content="[^"]*">', html_s):
            html_s=re.sub(r'<meta name="robots" content="[^"]*">', robots, html_s, count=1)
        else:
            html_s=html_s.replace("<head>", "<head>\n"+robots, 1)
        open(path,"w",encoding="utf-8").write(html_s)
    for fn in os.listdir("tools"):
        if fn.endswith(".html") and 'name="robots" content="noindex' in open(f"tools/{fn}",encoding="utf-8").read(2500):
            drop.add(f"{B}tools/{fn}")
    import build_noindex_list as _nl
    _nl.apply()  # owner-approved gentle cut (Dec 2 2026): data/noindex_list.json pages stay live, noindex,follow, out of the sitemaps
    sm=open("sitemap.xml",encoding="utf-8").read(); kept=[]; skip=False
    for line in sm.splitlines(True):
        if skip:
            if "</url>" in line: skip=False
            continue
        m=re.search(r"<loc>([^<]+)</loc>", line)
        if m and m.group(1) in drop:
            if "</url>" not in line: skip=True
            continue
        kept.append(line)
    open("sitemap.xml","w",encoding="utf-8").write("".join(kept))
    urls=open("sitemap.xml",encoding="utf-8").read().count("<loc>")
    import build_counts as _bc
    _bc.refresh_pages()
    if any(_blocked_tool(x) for x in tools):
        raise SystemExit("A takedown listing is still in the catalog")
    print(f"thin-page rule: noindex {len(noindex)} tool pages ({len(queued)} queued; no daily cap); sitemap {urls} urls; indexed tools {len(indexed)}")
    # Core sitemap (Nov 18 2026, indexing hygiene): after the prune, so every core
    # URL is also in the final sitemap.xml and indexable.
    build_extras.write_core_sitemap(tools)
    return {"noindex":len(noindex),"queued":queued,"sitemap":urls,"indexed_tools":len(indexed)}
import atexit as _axq, build_extras as _bxq
def _quality_finish():
    _bxq._apply_featured()
    apply_thin_page_rule(t)
    import build_aeo as _baeo_after
    _baeo_after.write_llms_full(t)
    import build_openapi as _bapi_after
    _bapi_after.build_commerce_files(json.load(open("api/tools.json", encoding="utf-8")))
    build_tasks.sitewide(t)
    apply_thin_page_rule(t)
    build_sponsor.page(t)
    build_tasks.submit_page(t)
    import build_quality
    build_quality.inject(t)
    import build_noindex_list as _nl_end; _nl_end.apply(quiet=True)  # last: nothing after this may re-open a listed page
    _nl_bad=_nl_end.check()
    if _nl_bad: print("BUILD FAILED: noindex list pages still indexable or in a sitemap:", _nl_bad[:5]); _sys.exit(1)
    # Those two generators run after sitewide and write the pre-bump script tags.
    # Put the shared scripts and the current cache-bust back before the build exits.
    for f in ("sponsor.html", "submit.html"):
        s = open(f, encoding="utf-8").read()
        d = "../" * f.count("/")
        s = build_tasks.ensure_shared_scripts(f, s, d)
        s = re.sub(
            r"(app\.js|styles\.css|track\.js|compare-picker\.js|consent\.js|share\.js|reviews\.js|submit-turnstile\.js)\?v=\d+",
            lambda mm: mm.group(1) + "?v=" + build_tasks.ASSET_V,
            s,
        )
        # submit_page / sponsor.page run after ga4.apply_all and would otherwise
        # leave the template's older policy in place.
        s = _csp.harden(s, f)
        open(f, "w", encoding="utf-8").write(s)
    # submit and sponsor are rewritten after the footer pass, so put the Popular lists line back.
    import build_intlinks
    build_intlinks.apply_footer_line()
    # submit_page/sponsor.page run after the main nav unify and would otherwise
    # miss later chrome links (MCP test report, AI visibility check).
    import build_seo_new as _bsn_nav
    _bsn_nav.unify_all_nav_and_footer()
    # Sitemap is final here, after catalog_only pages have left it. Animation
    # frames and the cache buster have to use that page total, not the pre-thin one.
    import build_seo_new as _bsn_final
    _bsn_final.sync_animations(t)
    # Later passes rebuild compare/best rows and a few heads. Logos and charset
    # have to be last, or the predeploy gate sees the pre-fix tree.
    import build_listlogos
    build_listlogos.run(t)
    build_logocheck.listings_gate()
    _bsn_final.charset_first()
    import build_og as _bog
    _bog.stamp_share_tags()  # submit/sponsor are rewritten from the template after the image pass
    # answer_blocks runs before catalog-only URLs leave the sitemap, so the
    # "full review pages" count has to be rewritten from the final sitemap.
    _stamp_reviewed_count()
    # Count check runs after catalog-only rows leave the sitemap. Checking earlier
    # fails the build on those URLs before the thin-page rule can drop them.
    if _sp.run([_sys.executable,"scripts/check_counts.py"]).returncode:
        print("BUILD FAILED: count check (see scripts/check_counts.py)")
        _sys.exit(1)
_axq.unregister(_bxq._apply_featured)
_axq.register(_quality_finish)
# The thin-page filter is also the last step of the main process. An atexit hook that
# calls sys.exit (pagefind) must not be the only pass that drops catalog_only URLs.
apply_thin_page_rule(t)
