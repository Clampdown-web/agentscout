"""Generates use-case tags, slugs and static detail pages from tools.json."""
import subprocess as _sp,sys as _sys; _sp.run([_sys.executable,'scripts/update_latest_issue.py'])  # newsletter Latest issue (Oct 20 2026)
import os
# Pricing lives on submit.html. sponsor.html is not published. The exit hook
# refreshes saved audience stats, the submit rail, and the homepage/menu cards.
import atexit as _atx_sp
def _restore_sponsor():
    try:
        import build_sponsor_stats; build_sponsor_stats.refresh()
    except Exception as _e:
        print("sponsor stats refresh skipped:", _e)
    try:  # TASK-66: submit.html #rail-slots section from data/sponsor_rail.json
        import build_sponsor_rail; build_sponsor_rail.refresh()
    except Exception as _e:
        print("sponsor rail refresh skipped:", _e)
    try:  # CG-211 follow-up: submit.html compact stats + Menu drawer line, same saved numbers (runs last)
        import build_sponsor_stats
        build_sponsor_stats.refresh_submit()
        build_sponsor_stats.refresh_menu()
        build_sponsor_stats.refresh_home()
    except Exception as _e:
        print("submit/menu stats refresh skipped:", _e)
_atx_sp.register(_restore_sponsor)
import json,re,html,os,build_extras,build_rich,build_related
t=json.load(open("tools.json"))
_sys.path.insert(0,"scripts")
from takedown_blocklist import blocked_tool as _blocked_tool
from declined_tools import declined_tool as _declined_tool, drop_declined as _drop_declined, log_line as _declined_log
from maker_flag import check as _maker_check, badge_html as _maker_badge
_maker_check(t)  # submit-form sources must already carry maker_submitted + submitted
_kept=[]; _dropped=0
for _x in t:
    if _blocked_tool(_x): _dropped+=1
    else: _kept.append(_x)
if _dropped:
    print(f"takedown blocklist dropped {_dropped} listing(s) before build")
t=_kept
# Declined maker submissions (data/declined_tools.json). Append a row there to decline
# a future tool. A slug, name, or website-domain match is skipped and logged.
def _reject_declined(rows, when):
    kept, dropped = _drop_declined(rows)
    for item in dropped:
        print(_declined_log(item))
    if dropped:
        print(f"declined list dropped {len(dropped)} listing(s) {when}")
    return kept
t=_reject_declined(t, "before build")
# Fast-Track auto-publish (TASK-25 draft): paid Fast-Track submissions in
# data/fasttrack-paid.json that clear the same validation free listings get
# are appended to the catalog here, so this build writes their pages. The
# sweep is a no-op when the records file is absent and never fails the
# build: a held or failed record is reported, not raised. Hold switch:
# data/fast_track_hold.json ("paused": true pauses). See
# scripts/fasttrack_autopublish.py and docs/fasttrack-auto-publish.md.
try:
    import fasttrack_autopublish as _fta
    _fta.run_morning_sweep(t)
except Exception as _fta_exc:  # never fail the morning build on auto-publish
    print(f"fasttrack auto-publish sweep skipped ({_fta_exc})")
t=_reject_declined(t, "after fast-track sweep")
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
UC_SET={"opik":["monitor & evaluate agents"],  # Dec 3 2026: "LLM calls" matched voice. Opik traces and scores agents.
"storybook":["connect tools via MCP"],  # Dec 3 2026: "the site calls Storybook" matched voice, and "repository" matched write code.
"kandev":["write code"],  # Dec 3 2026: "does not phone home" matched voice. It is a board for coding agents.
"sozoro":["write code"],  # Dec 3 2026: "the phone is a first-class screen" matched voice. It is a coding-agent workspace.
"disconfirmai":["research the web"],  # Nov 14 2026: maker correction. "account" in the approved description matched sales & support; this is a research workspace, not sales or support.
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
"reason-network":["write code","build multi-agent systems"],
# Dec 9 2026 maker listings. Keyword rules mis-tag these: "Secure" and "iPhone", "record"/"account", "MCP" plus "coding".
"fragcut":["edit video","subtitles & transcripts"],
"imideo":["generate video","edit video"],
"srutam-mcp":["connect tools via MCP","voice & phone calls"],
"ai-minecraft-skin-generator":["games"],
"noveltoscreenplay":["plan & storyboard"],
"private-transcribe":["voice & phone calls"],
"secure-ai":["personal agents"],
"expose-ai":["computer vision"],
"jiuyao-yinzhan":["personal agents"],
"astrovellum":["personal agents"]}  # MailVeri MCP: email/list verification; kept off customer support (not a support desk); the keyword guess would add "write code"  # CEOFans: the keyword guess would tag it "write code" (it mentions Codex) and "control a computer" ("desktop")
# Dec 8 2026 catch-up: these maker listings name a product fact ("account", "call", "code", "website") that the keyword guess would retag.
UC_SET.update({
"karma-domains":["research the web"],
"octuo":["personal agents","automate workflows"],
"tip-toeing-in-my-jordans-meme-generator":["generate video"],
"vibepico":["generate images"],
"watermarkremovervideo":["edit video"],
"magic-dock":["personal agents"],
"reportark":["automate workflows"],
"stand-atlas-jojo-stand-creator":["generate images"],
"scifig":["design graphics"],
"veinreader-agent-port":["games"],
"xshots":["design graphics"],
"sealedrun":["monitor & evaluate agents"],
"orelon":["generate video"],
"widejoin":["connect tools via MCP"],
"colorpagemaker":["generate images"],
"rmbg-video":["edit video"],
"foreclosure-data-hub-mcp":["connect tools via MCP"],
"13f-chat":["research the web"],
"try-on-up":["edit photos"],
"claudbar":["personal agents"],
"herascrape":["research the web"],
"virtual-influ":["generate video"],
"unblur-image":["upscale images","edit photos"],
"ai-hairstyle":["retouch portraits"],
"ai-weight-loss-simulator":["retouch portraits"],
"melies-ai":["generate video"],
"autotouch-ai":["sales & support","voice & phone calls"],
"apiko":["build an agent"],
"ghost-mannequin-tool":["product photos"],
"h3img":["generate images"],
"chatway":["sales & support"],
"opus-55-video":["generate video"],
"iquota-hotels":["connect tools via MCP"],
"hexby":["write code"],
"myzia":["research the web"],
"msg-ai":["sales & support"],
"polydraft":["build apps without code"],
"8791-digital-sanctuary":["personal agents"],
"robthumbnail":["design graphics"],
"uyo":["generate images","headshots","product photos"],
"getyoutubetranscript":["research the web"],
"avio":["personal agents","voice & phone calls"],
"ledgo-crm":["sales & support"],
"super-agent-team":["build multi-agent systems"],
"roomrearrange":["generate images"],
"lovevoice":["voice & phone calls"],
# Dec 9 2026 morning: keyword guess tagged "write code" from prompt/product/printed and "voice" from "call".
"tohuman":["connect tools via MCP"],
"openlegion":["build an agent","connect tools via MCP"],
"chippo":["control a computer"],
"hinge-mcp":["connect tools via MCP"],
"audiointotext":["voice & phone calls"],
"aisa-shopping":["research the web"],
"aivideowatch":["connect tools via MCP"],
"wezzet":["give agents memory","connect tools via MCP","monitor & evaluate agents"],
"embarko":["automate workflows"],
"docstar":["connect tools via MCP"],
"viasocket":["automate workflows","connect tools via MCP"],
"unblurpic":["edit photos","upscale images"],
"imagetolatex":["research the web"],
"kalyvox":["voice & phone calls"],
"askgsc":["connect tools via MCP","research the web"],
"texttranscript":["subtitles & transcripts"],
"folkbench-switch":["write code"],
"getkg-ai-summarizer":["research the web"],
"testmu-embody":["control a computer","run code safely","connect tools via MCP"],  # Dec 21 2026: "iPhones" and "Android phones" matched voice & phone calls. This is an agent machine sandbox, not a calling product.
"octocheck":["research the web"],
"carioapp":["design graphics","generate images"],
})
import datetime as _dt
from zoneinfo import ZoneInfo as _Z
_c=(_dt.datetime.now(_Z("America/Los_Angeles")).date()-_dt.timedelta(days=13)).isoformat()
# Slugs that must not follow the display name (Nov 8 2026): MagenticLite keeps its indexed magentic-ui URL (PR #70 renamed the tool);
# names with accents keep a readable ASCII slug.
SLUG_PIN={"Grok Build (formerly Cursor)":"cursor","MagenticLite":"magentic-ui","Está no Ir for Bots":"esta-no-ir-for-bots","Sandstorm (formerly forkd)":"forkd","MachGTM":"mach","MausBot (OpenMausBot)":"openmausbot","1Lookup MCP":"1lookup","NWO Robotics MCP Server":"srv-d7aoqmh5pdvs7391dcqg","Super Agent":"super-agent-team","G.A.I.nMark™ by PPEPLUS LTD":"aia-mcp-by-ppeplus-ltd","Altus Café":"altus-cafe"}  # Nov 15 2026: keep /tools/openmausbot.html after the MausBot rename. Nov 19 2026: 1Lookup MCP keeps /tools/1lookup.html. Nov 30 2026: Grok Build (formerly Cursor) keeps /tools/cursor.html. Dec 2 2026: NWO Robotics keeps its indexed slug and logo (PR #279). Dec 8 2026: Super Agent keeps super-agent-team so it does not collide with Superagent. Dec 30 2026: G.A.I.nMark keeps /tools/aia-mcp-by-ppeplus-ltd.html. Dec 31 2026: Altus Café keeps /tools/altus-cafe.html.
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
import link_health as _lh
_LH=_lh.load()
for x in t:
    rel=[y for y in REL[x["slug"]] if not _lh.is_hidden_row(_lh.tool_row(y["slug"], _LH))]
    relh="".join(f'<a class="card" href="{y["slug"]}.html"><div class="ct">{build_extras.ico(y,"../","sm")}<h3 style="flex:1">{e(y["name"])}</h3></div><p>{e(y["description"])}</p></a>' for y in rel)
    facts=[("Category",x["category"]+(" · "+", ".join(x["tags"]) if x.get("tags") else "")),("Audience","For builders" if x["audience"]=="builders" else "Ready to use"),("Pricing",(x.get("pricing_detail") or x["pricing"])),("Maturity",x["maturity"])]
    if x.get("github_stars") is not None: facts.append(("GitHub stars",f'{x["github_stars"]:,} (as of {x.get("stars_checked") or x["verified"]})'))
    if x.get("added"): facts.append(("Added",x["added"]))
    _checked=_lh.checked_day(x, _LH)
    facts.append(("Link checked",_checked))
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
    # link_status "dead" keeps the stored URL so one field can bring the button back,
    # and stops this build from publishing that URL. An empty or non-http target does too.
    # Link health (Dec 9 2026) uses the same treatment when the check classified the
    # site as dead, and when the listing is hidden. With no health row this is the
    # manual flag alone, so the page stays as it was.
    _hrow=_lh.tool_row(x["slug"], _LH)
    _manual_dead=str(x.get("link_status") or "").strip().lower()=="dead"
    _health_dead=bool(_hrow and _hrow.get("classification")=="dead" and _hrow.get("unavailable_since") and not _hrow.get("resolved_on"))
    _hide=_lh.is_hidden_row(_hrow)
    _unavail=_lh.is_unavailable_row(_hrow)
    _dead=_manual_dead or _health_dead
    _link="" if _dead or _hide or _unavail or not str(prim).startswith("http") else prim
    host=re.sub(r"^https?://(www\.)?","",prim).split("/")[0]
    gh=build_extras.su(x.get("github","")) if x.get("github") else ""
    ghb=f' <a class="btn" href="{e(gh)}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>' if gh and gh!=prim else ""
    # maker-requested setup/docs link (tools.json "docs_url" + optional "docs_label"); no button when empty
    if x.get("docs_url"): ghb+=f' <a class="btn" href="{e(x["docs_url"])}" target="_blank" rel="noopener noreferrer">{e(x.get("docs_label") or "Docs")} ↗</a>'
    aud="builders" if x["audience"]=="builders" else "people who want a ready-to-use product"
    about=f'<h2 style="font-size:16px;margin-bottom:10px">About {e(x["name"])}</h2><p style="margin:0 0 28px">{e(x["name"])} is listed in our {e(x["category"])} category and is aimed at {aud}. {e(x["description"])} Pricing, as the maker states it: {e((x.get("pricing_detail") or x["pricing"]))}. Maturity: {e(x["maturity"])}. We last checked the official link on {e(_checked)}.</p>'
    maker_cta='<p class="quiet-feature"><a href="../submit.html">Get featured</a></p>'
    botstore=""
    _meta=build_extras.meta(x)
    out=tpl.replace("{{META}}",e(_meta)).replace('<meta property="og:description" content="{{DESC}}">',f'<meta property="og:description" content="{e(_meta)}">').replace("{{MAKER_CTA}}",maker_cta).replace("{{ABOUT}}",about).replace("{{BOTSTORE}}",botstore).replace("{{CATSLUG}}",build_extras.catslug(x["category"]))
    for k,v in {"ICO":build_extras.ico(x,"../","lg"),"NAME":e(x["name"]),"DESC":e(x["description"]),"URL":e(build_extras.utm(x.get("visit_url") or prim,x)) if _link else "","HOST":e(host) if _link else "","GHBTN":ghb,"FACTS":fh,"UC":uc,"REL":relh,"SLUG":x["slug"],"CAT":e(x["category"]),"PRICE":e(x["pricing"]),"BADGE":build_extras.badge_html(x),"MCPCHECK":build_extras.mcp_check_html(x),"CMP":build_extras.cmp_links(x,t),"NEW":(('<span class="b new">New</span>' if x["new"] else "")+(f'<span class="b added">Added {_dt.date.fromisoformat(x["added"]).strftime("%b %-d, %Y")}</span>' if x.get("added") else ""))}.items():
        out=out.replace("{{"+k+"}}",v)
    if not _link:
        out=re.sub(r'<a class="btn primary" href="[^"]*" target="_blank" rel="[^"]*">Visit [^<]*↗</a>','',out,count=1)
    # Archived GitHub repo label (tools.json "repo_archived": true, owner-approved Oct 22 2026)
    if x.get("repo_archived"):
        out=out.replace('<div class="badges">','<div class="badges"><span class="b warn" title="The GitHub repository is archived (read-only) and no longer updated.">Archived repo</span>',1)
    # Visible status note for archived or stale listings (tools.json "status_note", owner-approved Oct 18 2026).
    # A dead link_status shows one plain sentence and hides that note again when the field is cleared.
    # Maker text stays escaped with e(); the dead-link sentence is escaped the same way.
    _raw_note=x.get("status_note") or ""
    _note=e(x["status_note"]) if _raw_note else ""
    if _hide:
        _note=""
    elif _dead or _unavail:
        # Keep a specific discontinued or dead note already on the listing.
        # The generic unreachable sentence is only for pages that have no note.
        if _raw_note:
            _note=e(_raw_note)
        else:
            _raw=str(x.get("checked") or (_hrow or {}).get("last_checked") or "")[:10]
            try: _when=_dt.date.fromisoformat(_raw).strftime("%b %-d, %Y")
            except Exception: _when="Dec 2, 2026"
            _note=e("Site currently unreachable." if _unavail and not _dead else f"The maker's site is no longer reachable (last checked {_when}).")
    elif re.fullmatch(r"The maker's site is no longer reachable \(last checked [^)]+\)\.", _raw_note):
        _note=""
    if _note:
        _arch=x.get("maturity","").lower().startswith(("archived","discontinued"))
        if _arch or (not x.get("repo_archived") and not _dead):
            out=out.replace('<div class="badges">','<div class="badges"><span class="b warn">'+(("Discontinued" if "discontinued" in x.get("maturity","").lower() else "Archived") if _arch else "No recent updates")+'</span>',1)
        out=out.replace('<p class="lede">'+e(x["description"])+'</p>','<p class="lede">'+e(x["description"])+'</p><p class="statusnote" role="note" style="margin:-6px 0 16px;padding:10px 14px;border:1px solid #b45309;border-radius:10px;font-size:14px">⚠️ '+_note+'</p>',1)
    if _unavail:
        out=out.replace('<div class="badges">','<div class="badges">'+_lh.unavailable_badge(),1)
    if _hide:
        _alts=[y for y in t if y.get("category")==x.get("category") and y.get("slug")!=x["slug"] and not _lh.is_hidden_row(_lh.tool_row(y["slug"], _LH))][:3]
        _alt_html=("<p>Similar tools in this category: "+", ".join(f'<a href="{e(y["slug"])}.html">{e(y["name"])}</a>' for y in _alts)+".</p>") if _alts else ""
        _block='<p class="statusnote" role="note" style="margin:-6px 0 16px;padding:10px 14px;border:1px solid #b45309;border-radius:10px;font-size:14px">⚠️ This tool appears to be unavailable.</p>'+_alt_html
        out=out.replace('<p class="lede">'+e(x["description"])+'</p>','<p class="lede">'+e(x["description"])+'</p>'+_block,1)
        out=build_extras.add_noindex(out)
    # Paid placement (Dec 5 2026, category/tool PR): a tool with an active paid Fast-Track or
    # Category Pin shows the same Sponsored badge it gets in the Featured block. The badge follows
    # featured.json paid entries that have not expired, so it drops when the entry expires.
    # Unpaid featured tools get no badge. The sponsored rel on outbound links already follows
    # paid placements via build_extras.paid_rel_slugs (sponsored_rel pass below).
    if x["slug"] in build_extras.paid_featured_slugs():
        out=re.sub(r'(<div class="badges">.*?)(</div>\s*<h1 class="icoh")',lambda m:m.group(1)+build_extras.paid_badge(x["slug"])+m.group(2),out,count=1,flags=re.S)
    # Maker-submitted listings (tools.json "maker_submitted": true + "submitted": YYYY-MM-DD, Pacific): small badge by the name (standing perk, Oct 18 2026)
    if x.get("maker_submitted"):
        out=re.sub(r'(<div class="badges">.*?)(</div>\s*<h1 class="icoh")',lambda m:m.group(1)+_maker_badge(x)+m.group(2),out,count=1,flags=re.S)
    # Moves funds label (Oct 21 2026, owner-approved): tools that can sign or send transactions from a wallet
    if x.get("moves_funds"):
        out=re.sub(r'(<div class="badges">.*?)(</div>\s*<h1 class="icoh">)',lambda m:m.group(1)+'<span class="b funds" title="Can move money: this tool can sign or send crypto transactions from a connected wallet. Use spend limits, a separate wallet and human approval for large amounts.">⚠ Moves funds</span>'+m.group(2),out,count=1,flags=re.S)
        out=out.replace('<p class="lede">'+e(x["description"])+'</p>','<p class="lede">'+e(x["description"])+'</p><p class="fundsnote" role="note"><b>⚠ Moves funds.</b> This tool can sign or send crypto transactions from a connected wallet. Give it a separate wallet with only what it needs, set spend limits, and keep human approval on for large amounts. Not financial advice.</p>',1)
    out=out.replace('<h2 style="font-size:16px;margin-bottom:10px">Use cases</h2>',soc_row(x)+demo_row(x)+'<h2 style="font-size:16px;margin-bottom:10px">Use cases</h2>',1)
    B="https://agentscouthq.com/";pg=f"{B}tools/{x['slug']}.html"
    out,_rich=build_rich.apply(out,x,t,build_extras.catslug,_link,B)
    if _rich: out=out.replace(about,(about+_rich[0]) if _rich[4:]==("lite",) else _rich[0],1)  # lite entries keep the About paragraph (additive)
    ld={"@context":"https://schema.org","@graph":[{"@type":"WebPage","@id":pg,"url":pg,"name":f"{x['name']}: what it does, pricing and alternatives","dateModified":x["verified"],"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B},
        "about":{"@type":"SoftwareApplication","name":x["name"],"description":x["description"],**({"url":_link} if _link else {}),**({"sameAs":([gh] if gh and gh!=prim else [])+[u for u in x.get("socials") or [] if soc_lab(u)]} if (gh and gh!=prim) or x.get("socials") else {}),"applicationCategory":APP_CAT.get(x["slug"],"DeveloperApplication" if x["audience"]=="builders" else "BusinessApplication"),"keywords":", ".join(dict.fromkeys([x["category"]]+x["use_cases"]+LD_KW.get(x["slug"],[])))}},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":x["category"],"item":f"{B}categories/{build_extras.catslug(x['category'])}.html"},{"@type":"ListItem","position":3,"name":x["name"],"item":pg}]}]}
    if _rich:
        ld["@graph"][0]["name"]=_rich[3]; ld["@graph"][0]["about"]={**ld["@graph"][0]["about"],**_rich[1]}; ld["@graph"].append(_rich[2])
    import build_api as _ba
    _ab=ld["@graph"][0]["about"]
    if not str(_ab.get("url") or "").startswith("http"): _ab.pop("url", None)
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
    import build_machine_schema as _machine_schema
    ld,_= _machine_schema.ensure_tool_graph(ld,x,out)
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
    try:
        n = int(_j.load(open("data/site_counts.json")).get("tools") or 0)
    except Exception:
        n = 0
    if not n:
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
    try:
        _fol = int((_j.load(open("data/site_counts.json")).get("followers") or {}).get("combined") or 0)
    except Exception:
        _fol = 0
    if _fol:
        s = re.sub(
            r'(<a href="https://x.com/clampdown19"[^>]*><b>)\d[\d,]*',
            lambda m: m.group(1) + f"{_fol:,}",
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
    # Homepage VideoObject / poster alt: exact catalog totals from site_counts.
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
    """Homepage 'full review pages' uses the tool URLs in the final sitemap."""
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

def _sync_toolkit_counts():
    """TASK-71: toolkit.html counts/date refresh with the morning build, like index."""
    import re, json as _j, datetime as _dt, os as _os
    if not _os.path.exists("toolkit.html"):
        return
    try:
        counts = _j.load(open("data/site_counts.json"))
        n = int(counts.get("tools") or 0); mcp = int(counts.get("mcp_servers") or 0)
    except Exception:
        return
    if not n:
        return
    try:
        _api = _j.load(open("api/tools.json"))
        _y, _m, _d = map(int, str(_api.get("last_checked", "")).split("-"))
        _lc = _dt.date(_y, _m, _d).strftime("%b %-d, %Y")
    except Exception:
        _lc = _dt.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date().strftime("%b %-d, %Y")
    live = 0
    try:
        live = int((_j.load(open("status.json")).get("catalog") or {}).get("live") or 0)
    except Exception:
        live = 0
    s = open("toolkit.html").read()
    s = re.sub(r'(data-tk-tools>)[\d,]+', lambda m: m.group(1) + f"{n:,}", s)
    if mcp:
        s = re.sub(r'(data-tk-mcp>)[\d,]+', lambda m: m.group(1) + f"{mcp:,}", s)
    if live:
        s = re.sub(r'(data-tk-live>)[\d,]+', lambda m: m.group(1) + f"{live:,}", s)
    s = re.sub(r'(data-tk-date>)[^<]+', lambda m: m.group(1) + _lc, s)
    open("toolkit.html", "w").write(s)
_sync_index_counts()
_sync_toolkit_counts()
import build_recent
build_recent.build(t)

import build_sponsor
build_sponsor.page(t)  # refresh api/metrics.json; pricing cards are written on submit.html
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
# best/mcp-server-directories.html and best/best-mcp-servers-2026.html read status.json.
# They are first written in build_extras.build(), before this status pass, so rebuild them now.
import build_best as _bb_late
_bb_late.mcp_2026_page(t)
import build_mcp_directories as _bmd_late
_bmd_late.page()
import build_seo_trim; build_seo_trim.run(t)  # title<=60 / desc<=156 trims, /best/ index Quick answer, Verification card on every listing (owner-approved Oct 29 2026)
import build_alt; build_alt.run(t)  # descriptive alt text on tool logos (Search Console playbook, Nov 17 2026)
import build_title_brand; build_title_brand.run()  # every page <title> keeps ' · AgentScout'; over-cap titles lose description words, never the brand. Fails the build if any title lacks it (owner rule Dec 2 2026)
import restore_protected_terms; restore_protected_terms.restore()  # keep guardrail protected terms that length trims would drop
# Relevance check (Oct 18, 2026): flag any tasks/, s/, for/ or best/ page with >10% off-topic tools; the build exits 1 so nothing gets committed
import subprocess as _sp, sys as _sys
import build_counts as _bcounts
_bcounts.refresh_pages()  # sitemap.xml is final; rewrite the page total and the files that quote it
import build_aeo as _baeo_counts
_baeo_counts.write_llms_full(t)
import build_openapi as _bapi_counts
_bapi_counts.build_commerce_files(json.load(open("api/tools.json", encoding="utf-8")))
build_sponsor.page(t)
build_tasks.sitewide(t)  # submit.html was just rewritten; put the shared scripts back
if _sp.run([_sys.executable,"scripts/check_relevance.py","--strict","--write"]).returncode: print("BUILD FAILED: relevance check (see data/relevance_report.json)"); _sys.exit(1)

# Tool pages stay indexable. Kagi Search (tool id 5699) stays noindex,follow
# and out of the sitemap. The Nov 4 thin-page rule, the daily new-page cap,
# and data/index_hold.json / data/index_admit.json are not applied. The Dec 2
# noindex list is not applied. Sponsor and other non-tool pages are untouched.
def publish_indexable_tools(tools):
    """Index every tool page except Kagi Search. See build_extras.publish_tool_pages."""
    result = build_extras.publish_tool_pages(tools)
    if any(_blocked_tool(x) for x in tools):
        raise SystemExit("A takedown listing is still in the catalog")
    if any(_declined_tool(x) for x in tools):
        raise SystemExit("A declined listing is still in the catalog")
    return result
import atexit as _axq, build_extras as _bxq
def _quality_finish():
    # Verified facts sit in their own marker. List-page answer copy stays in build_list_copy.py.
    import build_verified_facts
    build_verified_facts.run(t)
    _bxq._apply_featured()
    publish_indexable_tools(t)
    import build_aeo as _baeo_after
    _baeo_after.write_llms_full(t)
    import build_openapi as _bapi_after
    _bapi_after.build_commerce_files(json.load(open("api/tools.json", encoding="utf-8")))
    build_tasks.sitewide(t)
    publish_indexable_tools(t)
    # Heavy lists are final only after the status dashboard and tool publish.
    # Split them before the sitemap is sealed so every follow-on page is listed.
    import build_page_split
    build_page_split.run()
    # Sitemap split (list job 3, Dec 10 2026): sitemap.xml becomes an index over
    # per-section files (no overlap files, TASK-78). Runs last among the sitemap
    # writers -- after build_lastmod fixed the dates and the final tool publish
    # -- so the sections carry the final URL set and the honest lastmod dates.
    # scripts/build_sitemaps.py runs this same function standalone.
    build_extras.split_sitemap_sections()
    # Follow-on pages change the sitemap total, so rewrite quoted page counts.
    import build_counts as _bcounts_split
    _bcounts_split.refresh_pages()
    import build_openapi as _bapi_split
    _bapi_split.build_commerce_files(json.load(open("api/tools.json", encoding="utf-8")))
    build_sponsor.page(t)
    build_tasks.submit_page(t)
    import build_quality
    build_quality.inject(t)
    # Those two generators run after sitewide and write the pre-bump script tags.
    # Put the shared scripts and the current cache-bust back before the build exits.
    for f in ("submit.html",):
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
    # submit is rewritten after the footer pass, so put the Popular lists line back.
    import build_intlinks
    build_intlinks.apply_footer_line()
    # submit_page/sponsor.page run after the main nav unify and would otherwise
    # miss later chrome links (MCP test report, AI visibility check).
    import build_seo_new as _bsn_nav
    _bsn_nav.unify_all_nav_and_footer()
    # Sitemap is final here, with catalog tool pages included. Animation
    # frames and the cache buster have to use that page total.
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
    # Homepage-style main page titles (owner-approved Dec 29 2026): gradient span on each
    # main h1's last phrase, bot templates flame removed. Runs last so no later pass undoes it.
    import build_page_titles
    build_page_titles.run()
    # answer_blocks runs before the final sitemap, so the
    # "full review pages" count has to be rewritten from the final sitemap.
    _stamp_reviewed_count()
    # Count check runs after tool pages are in the sitemap.
    if _sp.run([_sys.executable,"scripts/check_counts.py"]).returncode:
        print("BUILD FAILED: count check (see scripts/check_counts.py)")
        _sys.exit(1)
_axq.unregister(_bxq._apply_featured)
_axq.register(_quality_finish)
# Index tool pages in the main process as well as the atexit hook. An atexit hook that
# calls sys.exit (pagefind) must not be the only pass that lists them.
publish_indexable_tools(t)
# Weekly launch boards are generated from tools.json. The morning build used to
# restyle launches/*.html without rewriting the tool list, so a week froze at
# the tools present when apply_growth last ran. Rebuild the boards here so every
# tool added in the Pacific week is on the page before the pill and title passes.
import build_growth
build_growth.launches(t)
# Last HTML pass: plain link-navigation lists become the standard chip pills.
import build_link_pills
build_link_pills.run()
