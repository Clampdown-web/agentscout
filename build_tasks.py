import build_extras,build_subtasks
_cap=lambda s:str(s)[:1].upper()+str(s)[1:]  # keeps acronyms (RAG, MCP, SQL, QA) intact
"""Task pages (/tasks/), submit page, and sitewide nav/footer/newsletter injection. Called from build_extras/build_site; reads tools at build time."""
import re,os,json,glob,urllib.parse
import as_boot
from build_extras import e,B,shell,card
# (slug, label, categories, use_cases, keyword regex over name+description, intro)
TASKS=[
("writing-code","writing code",{"coding"},{"write code"},r"\bcoding agent|\bwrites? code|code generation|pair program","Coding agents that write, edit and refactor code from plain-language requests, in your terminal, editor or browser."),
("reviewing-pull-requests","reviewing pull requests",set(),set(),r"pull request|\bPRs?\b|code review|review(s|ing)? code","Agents that read diffs, leave review comments and catch bugs before a pull request is merged."),
("terminal-coding","coding in the terminal",set(),set(),r"\bCLI\b|terminal|command[- ]line|shell","Agents that live in your terminal: give them a task and they read files, run commands and propose changes."),
("browsing-the-web","browsing the web",{"browser/computer use"},{"automate the browser"},r"\bbrowser\b|web navigation|headless","Agents that open pages, click, type and fill in forms in a real browser so you don't have to."),
("computer-use","controlling a computer",set(),{"control a computer"},r"computer use|computer-use|desktop agent|operate (a|your) computer","Agents that see the screen and use the mouse and keyboard to work across desktop apps."),
("web-scraping","scraping websites",set(),set(),r"scrap|crawl|extract(s|ing)? (data|content)|web data","Tools that turn websites into clean data or text an agent can use, from single pages to whole sites."),
("automating-workflows","automating workflows",{"no-code builders"},{"automate workflows"},r"workflow|automat","Platforms for chaining apps, triggers and AI steps into workflows that run on their own."),
("building-apps-without-code","building apps without code",{"app builders"},{"build apps without code"},r"no-code|without code|app builder|prompt to app","Builders that turn a description into a working app or site, no coding required."),
("building-ai-agents","building AI agents",{"frameworks"},{"build an agent"},r"framework|\bSDK\b|agent development kit","Frameworks and SDKs for developers building their own agents, with tools, state and orchestration built in."),
("multi-agent-systems","building multi-agent systems",set(),{"build multi-agent systems"},r"multi-agent|crew|swarm|subagent|orchestrat","Frameworks for teams of agents that hand work to each other, split tasks and check each other's output."),
("building-voice-agents","building voice agents",{"voice"},{"voice & phone calls"},r"\bvoice\b|speech|phone call","Platforms for agents that talk: phone lines, voice assistants and real-time speech in and out."),
("phone-calls","handling phone calls",set(),set(),r"phone|call center|inbound call|outbound call|telephon","Voice agents that answer and place phone calls, book appointments and route callers."),
("customer-support","customer support",{"customer support"},{"sales & support"},r"support|helpdesk|help desk|customer service|ticket","Agents that answer customer questions, resolve tickets and hand off to people when needed."),
("sales-outreach","sales outreach",{"sales & marketing"},set(),r"\bsales\b|outreach|\bSDR\b|lead|prospect|\bCRM\b","Agents that find leads, write outreach and keep your pipeline moving."),
("writing-emails","writing and managing email",set(),set(),r"\bemails?\b|inbox|gmail","Assistants that draft replies, sort your inbox and follow up so email takes less of your day."),
("business-automation","running business operations",{"business agents","finance & accounting","HR & recruiting","legal & compliance","e-commerce & retail","healthcare & biotech"},{"business agents"},r"enterprise|back office|operations|business process","Ready-made agents for business teams: operations, finance, HR and other repeatable work."),
("personal-assistants","personal assistance",{"personal agents"},{"personal agents"},r"personal (assistant|agent)|your (day|life)|always-on","Personal agents that run errands online, keep track of tasks and act on your behalf."),
("research","research",{"research"},{"research the web"},r"research|cited|citation|papers","Agents that search, read many sources and come back with a cited answer or report."),
("searching-the-web","web search for agents",set(),set(),r"search API|web search|search engine|retriev","Search APIs and engines built for agents, returning clean results an LLM can use directly."),
("reading-papers","reading scientific papers",set(),set(),r"papers|scientific|academic|literature","Research assistants for academic work: finding papers, summarizing them and extracting findings."),
("data-analysis","data analysis",{"data & analytics"},set(),r"\bdata\b|analytic|spreadsheet|\bSQL\b|dashboard","Agents that query, clean and chart data and explain what it shows."),
("documents","working with documents",set(),set(),r"document|\bPDF|\bRAG\b|knowledge base","Tools that let agents read, search and answer questions over your documents and files."),
("connecting-tools-mcp","connecting tools with MCP",set(),{"connect tools via MCP"},r"\bMCP\b|Model Context Protocol","MCP servers, clients and registries that give agents safe access to your apps and data."),
("building-mcp-servers","building MCP servers",set(),set(),r"MCP server|build(ing)? MCP|MCP SDK|MCP framework|registry","Tools and SDKs for building, hosting and publishing your own MCP servers."),
("agent-memory","memory for agents",set(),{"give agents memory"},r"\bmemory\b|remember|long-term|stateful","Memory layers that let agents remember users, past conversations and facts across sessions."),
("evaluating-agents","evaluating agents",{"evals & observability"},{"monitor & evaluate agents"},r"\beval|benchmark|test(s|ing)? (agents|LLM)","Evaluation tools for scoring agent outputs, catching regressions and comparing prompts and models."),
("monitoring-agents","monitoring agents in production",set(),set(),r"observab|tracing|traces|monitor|logging","Observability for agents in production: traces, costs, latency and errors in one place."),
("running-code-safely","running code safely",{"sandboxes & code execution"},{"run code safely"},r"sandbox|isolated|secure (runtime|execution)|microVM","Sandboxes that let agents run code and tools in isolation, away from your machine and data."),
("agent-security","agent security and safety",set(),set(),r"secur|safety|guardrail|permission|policy|governance","Guardrails, policies and monitoring that keep agents from doing what they shouldn't."),
("testing-apps","testing apps",{"QA & testing"},set(),r"\bQA\b|\btest(s|ing)?\b|end-to-end|\bE2E\b","Agents that write and run tests, click through your app and report what breaks."),
("making-videos","making videos",set(),set(),r"video","AI agents and tools that script, edit or generate video."),
("making-images-and-design","images and design",{"image generation","graphic design & branding","3D & concept art","photography & photo editing"},{"make diagrams","generate images","design graphics","logos & branding","UI design"},r"\bimage|design|diagram|visual","AI agents for visual work: design agents that build graphics and brand assets from a brief, image generators you can direct by chat, diagram makers, and MCP servers that let agents work in Figma, Canva and Penpot."),
("games","AI games and game makers",{"games"},set(),r"\bgames?\b|game master|dungeon|NPC|Minecraft","AI-made and AI-driven games: text adventures, AI game masters for tabletop, games against AI agents, AI NPC engines and tools that make games."),
("crypto-and-wallets","crypto and wallets",{"crypto"},set(),r"crypto|wallet|blockchain|onchain|stablecoin|x402|web3","Wallets, payment rails and tools that let agents hold funds and pay for things on their own."),
("agent-payments","agent payments",set(),set(),r"payment|pay for|checkout|billing|x40[12]","Tools that let agents pay, get paid and handle checkout without a human clicking buy."),
("deploying-agents","deploying and hosting agents",set(),set(),r"\bdeploy(s|ing)? (\w+ ){0,3}agents\b|\bagent (hosting|runtime|cloud)\b|\bhost(s|ing)? (AI )?agents\b|\bagents? in production\b|\bserverless\b","Infrastructure for running agents in production: hosting, scaling and serverless runtimes."),
("open-source-agents","open-source agents",set(),set(),r"\bopen[- ]source (\w+[- ]){0,2}(AI )?(agent|assistant)s?\b(?! (framework|platform|SDK|library|memory|infrastructure))","Open-source agents you can run yourself, inspect and extend, from coding agents to personal assistants."),
("security-testing","security testing",set(),set(),r"penetration|pentest|red[- ]team|vulnerab|bug bount|security (audit|analysis|scan|testing)","Agents that probe your app, code and smart contracts the way an attacker would: running penetration tests, red-teaming AI systems and flagging vulnerabilities with suggested fixes."),
("devops-and-incidents","site reliability and incident response",{"DevOps & cloud"},set(),r"\bSRE\b|incident|on-call|production alerts|root cause|Terraform|Kubernetes UI|(?<!inference )on Kubernetes|cloud infrastructure|pipelines, builds|failed jobs","AI SRE agents and MCP servers that investigate alerts, read dashboards and CI logs, and help manage cloud infrastructure, so incidents get a first look before anyone is paged."),
("parallel-coding-agents","running coding agents in parallel",set(),set(),r"parallel (coding )?agents|(multiple|many) coding agents|worktrees|verifies tasks in parallel|control plane for dispatching","Command centers, IDEs and CLIs for running several coding agents at once, each on its own task or Git worktree, then reviewing what they hand back."),
("agent-identity","agent identity and logins",set(),set(),r"\bidentity\b|\bauth\b(?! and storage)|credential handling|payment credentials|login layer","Identity, auth and credential tools that let agents sign in to apps, prove who they act for and use secrets without ever seeing the raw passwords or keys."),
("spreadsheets-and-slides","spreadsheets, slides and docs",set(),set(),r"spreadsheet|Excel|Google Sheets|slides|PowerPoint|office suite|Airtable|Google Workspace|Microsoft 365","AI spreadsheets, slide makers and office tools, plus MCP servers that let agents read and edit Excel, Airtable and Google Workspace files."),
("training-agents","training and fine-tuning agents",set(),set(),r"fine[- ]tun|post[- ]train|reinforcement learning|\bRL\b|train(s|ing)? (better |LLM-based )?(agents|agentic models)","Platforms and open-source libraries for fine-tuning models and training agents with reinforcement learning, so they get better at your specific tasks."),
("running-agents-locally","running agents locally",set(),set(),r"\blocal[- ]first\b|run(s|ning)? (\w+ ){0,4}locally|fully local|on your own hardware|on your (GPU|NPU)|local and hosted models","Agents, model servers and tools that run on your own computer or hardware, keeping your data local and cutting out per-call API costs where possible."),
("databases","working with databases",set(),set(),r"vector database|search database|multimodal database|\bPostgres|MySQL|MongoDB|ClickHouse|Supabase|PlanetScale|text-to-SQL|SQL engine|Toolbox for Databases|Database MCP|spreadsheet and database|gives coding agents a database","Database MCP servers, vector stores and text-to-SQL tools that let agents query, manage and store data in Postgres, MySQL, MongoDB and more."),
("trading","trading",set(),set(),r"\btrad(ing|es)\b|\bswaps?\b|\bperps\b|prediction markets|market signals","AI trading agents and copilots that research markets, turn plain-language strategies into trades and execute swaps, mostly in crypto, some across stocks and forex. Trading is risky; none of this is financial advice."),
("chat-apps","chat apps like Slack and Telegram",set(),set(),r"Telegram|WhatsApp|iMessage|\bDiscord\b|\bSlack\b(?! alerts)","Agents you can talk to, or hand work to, from the chat apps you already use: Slack, Telegram, WhatsApp, Discord and iMessage."),
("marketing","marketing",set(),set(),r"marketing|go-to-market|\bSEO\b|social media","AI agents for marketing and go-to-market work: running campaigns and outbound, handling social media and pulling SEO, ad and social data for your agents."),
("smart-contract-security","smart contract security",set(),set(),r"smart[- ]contract|contract analysis","AI auditors and agents that review smart contracts for exploitable bugs before and after deployment, plus tools that help build and check Web3 code."),
("coding-docs","feeding docs to coding agents",set(),set(),r"documentation|up-to-date docs|docs and best practices|searching docs","MCP servers that give coding agents current, version-specific documentation, so they stop guessing at outdated APIs."),
("storyboarding","storyboarding and previs",set(),{"plan & storyboard"},r"storyboard|previs|animatic|shot list|script breakdown|call sheet|screenplay|script coverage","Tools that turn a script into storyboards, shot lists, animatics and 3D previs, plus script breakdowns and coverage for pre-production."),
("rough-cuts","rough cuts and assembly edits",set(),set(),r"rough (cut|assembl)|stringout|selects|auto-edit|multicam|bad takes|silences|filler words|highlights","Assistant editors that log footage, pick selects, remove bad takes and silences and assemble a first cut you can finish in your editor."),
("subtitles","subtitles and captions",set(),{"subtitles & transcripts"},r"subtitle|caption|transcri","Transcription, captioning and translated subtitles for film, TV and online video, from editor plugins to live broadcast captions."),
("dubbing","dubbing and lip sync",set(),{"dub & localize"},r"\bdub|lip.?sync|locali[sz]|voice clon","AI dubbing: translated voices that keep the actor's sound, and visual dubbing that matches lip movement to the new language."),
("vfx","VFX and compositing",set(),set(),r"\bVFX|composit|roto|relight|clean plate|planar|object removal|motion capture|mocap|camera track|virtual production|CG scenes","AI for visual effects: rotoscoping and masks, relighting, compositing, tracking, markerless mocap and virtual production."),
("dialogue-cleanup","dialogue cleanup and repair",set(),{"clean up audio"},r"dialogue|noise|de-?reverb|reverb|repair|filler words|mouth sounds|speech enhance|Enhance Speech","Plugins and apps that remove noise, reverb, hum and clicks from dialogue and rebalance voice against background, for film, TV and podcasts."),
("scoring","scoring and soundtracks",set(),set(),r"\bscore\b|soundtrack|background music|royalty-free|compos|music generat|songs?\b","AI music for picture: generate or compose score, background tracks and songs you can license for film, TV, ads and video."),
("stem-separation","stem separation",set(),{"separate stems"},r"\bstems?\b|vocal remov|separat|splitter|unmix|isolat|\bDME\b","Split a mix into vocals, drums, bass and other stems, or dialogue, music and effects (DME), for remixing, karaoke, dubbing and clean-up."),
("video-post-production","video post-production",set(),set(),r"\bedit|rough cut|subtitle|caption|colou?r|grading|\bVFX|upscal|enhanc|lip.?sync|visual dubbing|composit|roto|footage|transcri","Picture post in one place: editing and assistant-editor agents, subtitles, color, VFX, upscaling and visual dubbing, grouped by stage."),
("audio-post-production","audio post-production",set(),set(),r"dialogue (clean|repair|isolat|level)|dialogue,|Foley|sound effects?|\bADR\b|loudness|de-?reverb|reverb|noise|echo|voice isolation|sound to picture|\bDME\b|\bdubbing\b|audio repair|audio post|sound design|clean up audio","Sound for picture, grouped by stage: dialogue cleanup, ADR and dubbing voices, Foley and sound effects, and the editors and mixing tools that tie it together."),
("music-mixing-mastering","music mixing and mastering",set(),{"mix & master"},r"\bmix|master|pitch correction|vocal (mixing|tuning)|AutoTune|level rider","Mixing and mastering assistants for music: AI mix and master services, mixing and vocal plugin suites, pitch correction and loudness tools."),
# Art, design, 3D & photo tasks (Oct 18, 2026): art-only pages (see ART_TASKS)
('open-source-image-generation','open-source image generation',set(),{'open image models'},r'open[- ](?:source|weights?)','Open models and free local apps for AI image generation: run FLUX, Stable Diffusion, Qwen-Image and more on your own computer, with no per-image fees and full control.'),
('illustration-and-concept-art','illustration and concept art',set(),{'concept art'},r'illustrat|concept art|character design|sketch(?:es)? (?:to|into)','Tools for illustrators and concept artists: style-controlled generation, sketch-to-render, painting assistants and private style models.'),
('logo-and-brand-design','logos and brand kits',set(),{'logos & branding'},r'\\blogos?\\b|brand kit|brand identity|on-brand','AI logo makers and brand tools that create a logo, colors, fonts and on-brand assets from a short brief.'),
('vectorizing-images','vectorizing images',set(),{'vectorize'},r'\\bvectors?\\b|\\bSVG\\b|vectoriz','Turn bitmaps into clean SVG, PDF or EPS vectors, or generate vector art directly.'),
('ui-design-and-mockups','UI design and mockups',set(),{'UI design'},r'\\bUI\\b|wireframe|mockup|prototyp','Prompt-to-UI tools that turn a description, sketch or screenshot into editable screens, wireframes, prototypes and front-end code.'),
('social-posts-and-ad-creatives','social posts and ad creatives',set(),{'social posts & ads'},r'social (?:media )?posts?|\\bads?\\b|ad creatives?|posters?|flyers?|campaigns?','AI design tools and agents that make social posts, ads, posters and whole campaigns from a brief, in your brand style.'),
('text-to-3d','text and image to 3D',set(),{'generate 3D'},r'\\b3D (?:models?|assets?|mesh\\w*|worlds?|objects)|text-to-3D|image-to-3D|to 3D\\b','Generate textured 3D models, scenes and worlds from a prompt or a picture, ready for games, AR, printing or product design.'),
('3d-rigging-and-animation','3D rigging and character animation',set(),{'animate characters'},r'auto-?rig|rigg(?:ed|ing)|character animation|motion capture|mocap','Auto-riggers and AI animation tools that turn a static character into one that moves, from text, video or keyframes.'),
('architecture-and-real-estate-visuals','architecture and real estate visuals',set(),{'real estate photos', 'architecture visuals'},r'architect|interior|SketchUp|Revit|real[- ]estate|virtual(?:ly)? stag','AI renderers for architects and interior designers, plus real-estate photo editing and virtual staging for listings.'),
('photo-culling','photo culling',set(),{'cull photos'},r'\\bcull','AI culling that picks the keepers from a shoot: flags blinks, focus misses and duplicates so you edit only the best frames.'),
('photo-editing-in-your-style','AI photo editing in your style',set(),{'edit in your style'},r'learns your (?:\\w+ )?(?:editing )?style|in your (?:own )?style|editing profile','AI that learns how you edit, from your past Lightroom catalogs or presets, and batch-edits new shoots the same way.'),
('portrait-retouching','portrait retouching',set(),{'retouch portraits'},r'retouch|portrait','Batch portrait retouching: skin, blemishes, eyes and lighting, with control over how natural it stays.'),
('upscaling-and-restoring-photos','upscaling and restoring photos',set(),{'upscale images', 'restore photos'},r'upscal|enlarg|restor\\w* (?:old|faces|photos)|blurry','Upscale low-resolution images and restore old, blurry or damaged photos with AI.'),
('background-removal','background removal',set(),{'remove backgrounds'},r'background remov|remove backgrounds?|cutouts?','One-click background removal and replacement for product shots, portraits and design work, with APIs for bulk jobs.'),
('product-photography','AI product photography',set(),{'product photos'},r'product photo|e-commerce|on-model|fashion (?:brands|photos)|listings?','AI product photoshoots for online sellers: studio backgrounds, lifestyle scenes and on-model fashion images from one product shot.'),
('ai-headshots','AI headshots',set(),{'headshots'},r'headshot','Professional headshots made from your own selfies. Every tool here works from photos of you that you upload yourself.'),
('organizing-photos','organizing photo libraries',set(),{'organize photos'},r'photo (?:library|libraries)|organi[sz]|face recognition|keyword','AI photo libraries and catalogers that tag, search and sort large collections, including private self-hosted options.'),
]
ORIG={T[0] for T in TASKS[:37]}  # the first 37 task pages (Oct 2026); later batches only append to their related links
MEDIA_CATS={"film & TV production","video generation","film & TV audio","music production"}
TASK_NEG={"sales-outreach":r"AI marketing department","agent-payments":r"payments (?:are |is )?disabled|real-money payments|no money moves","audio-post-production":r"upscal|deinterlace|script coverage|lip sync|footage","building-voice-agents":r"from a voice or text request","building-mcp-servers":r"hosted decision API"}  # keeps picture tools off the sound page
MEDIA_TASKS={"storyboarding","rough-cuts","subtitles","dubbing","vfx","dialogue-cleanup","scoring","stem-separation","video-post-production","audio-post-production","music-mixing-mastering"}
_MEDIA_ONLY_TASKS=MEDIA_TASKS  # these pages only list film, TV, video and music tools
ART_CATS={"image generation","graphic design & branding","3D & concept art","photography & photo editing"}
ART_TASKS={'open-source-image-generation','illustration-and-concept-art','logo-and-brand-design','vectorizing-images','ui-design-and-mockups','social-posts-and-ad-creatives','text-to-3d','3d-rigging-and-animation','architecture-and-real-estate-visuals','photo-culling','photo-editing-in-your-style','portrait-retouching','upscaling-and-restoring-photos','background-removal','product-photography','ai-headshots','organizing-photos'}
import relevance  # relevance score (Oct 18, 2026): one generic keyword is no longer enough; see relevance.py and scripts/check_relevance.py
def match(x,T):
    _,_,cats,ucs,rx,_=T
    c=x.get("category"); _m=c in MEDIA_CATS; _a=c in ART_CATS
    if T[0] in _MEDIA_ONLY_TASKS and not _m: return False
    if T[0] in ART_TASKS:  # art-only pages: art tools, plus tools explicitly tagged with the page's use case
        if not _a: return bool(set(x.get("use_cases",[]))&ucs)
        return c in cats or bool(set(x.get("use_cases",[]))&ucs) or bool(re.search(rx,x.get("description",""),re.I))
    if _m and T[0] not in MEDIA_TASKS and not x.get("agentic"): return False  # non-agentic media tools stay off the agent task pages
    if _a and not x.get("agentic"): return False  # same for art, design, 3D and photo tools
    if T[0] in x.get("tasks_exclude",[]): return False  # per-tool hand override in tools.json (Oct 23 2026)
    if T[0] in TASK_NEG and re.search(TASK_NEG[T[0]],x.get("description",""),re.I): return False
    return relevance.relevant(x,T)
REDIRECTED_TASKS={"games"}  # Oct 18 2026: same tools as categories/games (redirect in redirects.json)
def mapping(t):
    m={}
    for T in TASKS:
        if T[0] in REDIRECTED_TASKS: continue
        items=[x for x in t if match(x,T)]
        if len(items)>=3:
            items.sort(key=lambda x:(not x.get("featured"),x.get("category") not in T[2],not (set(x.get("use_cases",[]))&T[3]),-(x.get("github_stars") or 0),x["name"].lower()))
            m[T[0]]=(T,items)
    return m
def tasks_for(x,m): return [T for s,(T,items) in m.items() if x in items]
def _grid(items,task=None):
    nd=sum(1 for x in items if build_extras.is_disc(x))
    bar=(build_extras.disc_toggle()+'<p class="count">'+build_extras.disc_count_html(len(items), nd)+'</p>') if nd else ""
    r=build_subtasks.sections(items,task=task)
    slim=task in build_extras.SLIM_TASKS and len(items)>build_extras.SLIM_SSR
    if not r:
        rows=build_extras.newfirst(items)
        vis=rows[:build_extras.SLIM_SSR] if slim else rows
        grid=bar+f'<div class="grid" data-pg id="slim-all">{"".join(card(x) for x in vis)}</div>'
        if slim:
            rest=[x["slug"] for x in rows[build_extras.SLIM_SSR:]]
            grid+=build_extras.slim_more_html(len(vis), len(items))+build_extras.slim_payload("cards","../api/tools.json","../",[{"box":"slim-all","slugs":rest}],[x["slug"] for x in vis],len(items))
        return grid
    secs,other=r
    chips='<div class="badges stchips" role="navigation" aria-label="Sub-tasks" style="margin:10px 0 4px">'+"".join(f'<a class="b uc" href="#st-{sl}">{e(l[0].upper()+l[1:])} ({len(v):,})</a>' for sl,l,v in secs)+(f'<a class="b uc" href="#st-more">More tools ({len(other):,})</a>' if other else "")+('<a class="b uc" href="#repos">GitHub repos</a>' if len(build_subtasks.repo_rows(items)[0])>=3 else "")+'</div>'
    sp={(p_,sub):sl for sl,p_,sub,_ in SUBP}
    h=lambda i,l,n:f'<h2 id="st-{i}" style="font-size:18px;margin:32px 0 10px;scroll-margin-top:84px">{e(l)} <span style="color:var(--muted);font-weight:400">({n:,})</span>'+(f' <a href="{sp[(task,i)]}.html" style="font-size:14px;font-weight:500;margin-left:6px">See the full list →</a>' if (task,i) in sp else "")+'</h2>'
    if not slim:
        out=bar+chips+"".join(h(sl,l[0].upper()+l[1:],len(v))+f'<div class="grid" data-pg>{"".join(card(x) for x in build_extras.newfirst(v))}</div>' for sl,l,v in secs)
        if other: out+=h("more","More tools",len(other))+f'<div class="grid" data-pg>{"".join(card(x) for x in build_extras.newfirst(other))}</div>'
        return out
    shown=0
    shown_slugs=[]
    slim_sections=[]
    out=bar+chips
    blocks=[(sl,l[0].upper()+l[1:],build_extras.newfirst(v)) for sl,l,v in secs]
    if other: blocks.append(("more","More tools",build_extras.newfirst(other)))
    for sl,lab,rows in blocks:
        budget=max(0, build_extras.SLIM_SSR-shown)
        vis, rest=rows[:budget], rows[budget:]
        shown+=len(vis)
        shown_slugs.extend(x["slug"] for x in vis)
        box=f"slim-st-{sl}"
        out+=h(sl,lab,len(rows))+f'<div class="grid" data-pg id="{box}">{"".join(card(x) for x in vis)}</div>'
        if rest: slim_sections.append({"box":box,"slugs":[x["slug"] for x in rest]})
    if slim_sections:
        out+=build_extras.slim_more_html(shown, len(items))+build_extras.slim_payload("cards","../api/tools.json","../",slim_sections,shown_slugs,len(items))
    return out
SUBP=[]
def _existing_sets():
    out=[]
    import build_landing as _bl
    out+=_bl.absorbed_sets()
    for f in glob.glob("s/*.html")+glob.glob("best/*.html"):
        if f.endswith("index.html"): continue
        body=open(f).read().split("<main",1)[-1].split('id="nlblock"')[0]
        out.append(set(re.findall(r'tools/([a-z0-9-]+)\.html',body)))
    return [x for x in out if x]
# --- Natural <title> wording (Oct 18 2026): sentence case, no repeated words ---
_TT_LABEL={"agent-memory":"agent memory","searching-the-web":"agent web search","games":"games and game making"}
_TT_FULL={"open-source-agents":"Best open-source AI agents","storyboarding":"Best AI storyboarding and previs tools","rough-cuts":"Best AI tools for rough cuts and assembly edits",
 "subtitles":"Best AI subtitle and caption tools","dubbing":"Best AI dubbing and lip sync tools","vfx":"Best AI VFX and compositing tools","dialogue-cleanup":"Best AI dialogue cleanup and repair tools",
 "scoring":"Best AI music for scoring and soundtracks","stem-separation":"Best AI stem separation tools","video-post-production":"AI video post-production tools by stage",
 "audio-post-production":"AI audio post-production tools by stage","music-mixing-mastering":"Best AI music mixing and mastering tools",
 "open-source-image-generation":"Best open-source AI image generators","illustration-and-concept-art":"Best AI tools for illustration and concept art","logo-and-brand-design":"Best AI logo makers and brand kit tools","vectorizing-images":"Best AI tools to vectorize images","ui-design-and-mockups":"Best AI UI design and mockup tools","social-posts-and-ad-creatives":"Best AI tools for social posts and ad creatives","text-to-3d":"Best AI text and image to 3D tools","3d-rigging-and-animation":"Best AI 3D rigging and character animation tools","architecture-and-real-estate-visuals":"Best AI tools for architecture and real estate visuals","photo-culling":"Best AI photo culling tools","photo-editing-in-your-style":"Best AI photo editors that learn your style","portrait-retouching":"Best AI portrait retouching tools","upscaling-and-restoring-photos":"Best AI photo upscalers and restoration tools","background-removal":"Best AI background removal tools","product-photography":"Best AI product photography tools","ai-headshots":"Best AI headshot generators","organizing-photos":"Best AI photo library and organizing tools","making-images-and-design":"Best AI agents for images and design"}
_ART_NOTE='<p style="margin:0 0 6px;font-size:13px;color:var(--muted)">Selling AI-assisted art? Check each tool\'s license and see the short <a href="../for/artists.html#copyright">commercial-use and copyright note</a>.</p>'
_MEDIA_PTR={"making-images-and-design":'<p style="margin:0 0 6px;font-size:14px">This page lists AI agents and MCP servers that create or edit visuals for you. For every art, design, 3D and photo tool, see <a href="../categories/image-generation.html">Image generation</a>, <a href="../categories/graphic-design-branding.html">Graphic design &amp; branding</a>, <a href="../categories/3d-concept-art.html">3D &amp; concept art</a> and <a href="../categories/photography-photo-editing.html">Photography &amp; photo editing</a>.</p>',
 "illustration-and-concept-art":_ART_NOTE,"open-source-image-generation":_ART_NOTE,
 "making-videos":'<p style="margin:0 0 6px;font-size:14px">This page lists AI agents that script, edit or generate video. For every film and video tool, see <a href="../categories/film-tv-production.html">Film &amp; TV production</a>, <a href="../categories/video-generation.html">AI video generation</a>, <a href="../categories/film-tv-audio.html">Film &amp; TV audio</a> and <a href="../categories/music-production.html">Music production</a>.</p>',
 "video-post-production":'<p style="margin:0 0 6px;font-size:14px">Picture post only. For sound, see <a href="audio-post-production.html">audio post-production</a>; for music, see <a href="music-mixing-mastering.html">music mixing and mastering</a>. Every tool: <a href="../categories/film-tv-production.html">Film &amp; TV production</a>.</p>',
 "audio-post-production":'<p style="margin:0 0 6px;font-size:14px">Sound for picture only. For music, see <a href="music-mixing-mastering.html">music mixing and mastering</a>; for picture, see <a href="video-post-production.html">video post-production</a>. Every tool: <a href="../categories/film-tv-audio.html">Film &amp; TV audio</a>.</p>',
 "music-mixing-mastering":'<p style="margin:0 0 6px;font-size:14px">Music post only. For dialogue and sound for picture, see <a href="audio-post-production.html">audio post-production</a>. Every tool: <a href="../categories/music-production.html">Music production</a>.</p>'}
# Distinct angle for task pages that overlap a category (Oct 18 2026): the category page is the main
# target for the head keyword; the task page answers "how do I add X", grouped by use case.
_TASK_ANGLE={"agent-memory":{"h1":"How to add long-term memory to AI agents: tools by use case",
  "title":"Add long-term memory to AI agents: tools by use case (2026)",
  "desc":lambda n,items:f"How to add long-term memory to an AI agent: {n:,} tools grouped by use case, from RAG over documents to local memory and codebase context."[:158],
  "pointer":'<p style="margin:0 0 6px;font-size:14px">Want the ranked list of memory and RAG products? See the <a href="../categories/memory-rag.html">Memory &amp; RAG category</a>.</p>'},
 "personal-assistants":{"h1":"What a personal AI assistant can do for you: tools by use case",
  "title":"Personal AI assistants by use case: desktop, chat, local (2026)",
  "desc":lambda n,items:f"Pick a personal AI assistant by what you need it to do: {n:,} tools grouped by use case, from desktop control and chat apps to local and private setups."[:158],
  "pointer":'<p style="margin:0 0 6px;font-size:14px">Want the full ranked list? See the <a href="../categories/personal-agents.html">Personal agents category</a>.</p>'},
 "crypto-and-wallets":{"h1":"Crypto AI agents by job: trading, wallets, payments and data",
  "title":"Crypto AI agents by job: trading, wallets and payments (2026)",
  "desc":lambda n,items:f"Find a crypto AI agent by job: {n:,} tools grouped into trading agents, agent wallets, agent payments and on-chain data MCP servers. Not financial advice."[:158],
  "pointer":'<p style="margin:0 0 6px;font-size:14px">Want every crypto tool in one list? See the <a href="../categories/crypto.html">Crypto category</a>.</p>'},
 "connecting-tools-mcp":{"h1":"How to connect AI agents to your tools with MCP, by use case",
  "title":"Connect AI agents to your tools with MCP: picks by use case (2026)",
  "desc":lambda n,items:"How to connect an AI agent to apps and data with MCP: servers, gateways and tools grouped by job, from databases to browsers and auth.",
  "pointer":'<p style="margin:0 0 6px;font-size:14px">Looking for the full list of MCP servers? See the <a href="../categories/mcp-servers.html">MCP servers category</a>.</p>'}}
def task_title(s,label):
    if s in _TT_FULL: return _TT_FULL[s]
    lab=_TT_LABEL.get(s,label)
    return f"Best tools for {lab}" if "agent" in lab.lower() else f"Best AI agents for {lab}"
# parent context for sub-task titles (short noun phrase)
_SUB_CTX={"agent-memory":"agent memory","automating-workflows":"workflow automation","browsing-the-web":"web browsing agents","building-ai-agents":"building AI agents",
  "crypto-and-wallets":"crypto agents","evaluating-agents":"agent evaluation","making-images-and-design":"image and design agents","personal-assistants":"personal AI assistants",
  "research":"research agents","terminal-coding":"terminal coding","testing-apps":"app testing","writing-code":"coding agents","agent-security":"agent security",
  "searching-the-web":"agent web search","building-voice-agents":"voice agents","customer-support":"customer support","data-analysis":"data analysis"}
# sub-task noun phrase used in titles
_SUB_NOUN={"vector-rag":"RAG and document tools","images-design":"image and design tools","research-agents":"research and report agents","text-to-sql":"SQL and database tools",
  "evals":"eval and benchmark tools","no-code-apps":"no-code app builders","agent-memory":"memory tools","agent-wallets":"agent wallet tools","agent-payments":"agent payment tools",
  "guardrails":"guardrail and policy tools","agent-frameworks":"agent frameworks and SDKs","local-models":"local and self-hosted tools","multi-agent":"multi-agent orchestration tools",
  "workflow-automation":"workflow automation tools","testing-qa":"testing and QA tools","voice-phone":"voice and phone agents"}
def _stem(w): return w.lower().strip(",")[:4]
def subtask_title(parent,sub,lab,plabel,n):
    noun=_SUB_NOUN.get(sub) or (lab if lab.split()[-1] in ("agents","tools","builders","SDKs") else f"{lab} tools")
    ctx=_SUB_CTX.get(parent,plabel)
    stop={"and","for","the","with","tool","tools","agen","ai"}
    overlap={_stem(w) for w in noun.split()}&{_stem(w) for w in ctx.split()}-stop
    return f"{n:,} AI {noun}" if overlap else f"{n:,} {noun} for {ctx}"
def subtask_h1(parent,sub,lab,plabel):
    t=subtask_title(parent,sub,lab,plabel,0)[2:]
    return t[0].upper()+t[1:]
def _sublabel(sub): return build_subtasks.LABEL[sub]
def _subindex(m):
    if not SUBP: return ""
    return ('<h2 style="font-size:19px;margin:36px 0 12px">Narrower lists</h2><p class="muted" style="margin:0 0 12px">Sub-tasks with enough tools to get their own page.</p><div class="badges">'
        +"".join(f'<a class="b uc" href="{sl}.html">{e(_cap(m[p_][0][1]))}: {e(_sublabel(sub))} ({len(its)})</a>' for sl,p_,sub,its in sorted(SUBP,key=lambda z:(m[z[1]][0][1],z[2])))+'</div>')
def ai_ref_cta_html(d="../"):
    return (
        '<aside class="ai-ref-cta" aria-label="Free Cheat Sheet, Follow on X &amp; Submit a Tool">'
        '<div class="arc-body"><b>📬 Free 50-Tool AI Agent Cheat Sheet:</b> Get our weekly builder brief + 50 AI Agents &amp; 50 MCP Servers Cheat Sheet Pack every Wednesday (<a href="https://agentscout.beehiiv.com/subscribe" target="_blank" rel="noopener noreferrer" data-nl><b>Subscribe free →</b></a>) · <b>Follow on X:</b> <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> (Founder) &amp; <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a> for daily stack demos &amp; MCP drops — or list your own AI agent tool below.</div>'
        '<div class="arc-acts">'
        '<a class="btn primary" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=ai_referral_cta&amp;utm_campaign=newsletter" target="_blank" rel="noopener noreferrer" data-nl>Free 50-Tool Cheat Sheet →</a>'
        '<a class="btn" href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer">Follow @clampdown19 ↗</a>'
        '<a class="btn" href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer">Follow @AgentScoutHQ ↗</a>'
        f'<a class="btn primary pkg-cta-free" href="{d}submit.html#free-form">Submit Free ($0)</a>'
        f'<a class="btn primary pkg-cta-fast" href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer">Fast-Track ($15) →</a>'
        f'<a class="btn primary pkg-cta-vip" href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer">Homepage and newsletter sponsorship →</a>'
        f'<a class="btn" href="{d}submit.html">Listing and sponsorship</a>'
        + __import__("build_sponsor").pay_note(d) +
        '</div></aside>'
    )
def _cta_after_main(s, d):
    """Refresh the ai-ref-cta aside and move it to after </main> (Nov 18 2026, indexing content).
    The Submit Free / Fast-Track / sponsorship CTA is identical boilerplate on every list page
    and must not sit inside the main element. Pages without a </main> keep the refreshed
    aside where it is."""
    m = re.search(r'<aside class="ai-ref-cta"[^>]*>.*?</aside>', s, flags=re.S)
    if not m:
        return s
    arc = ai_ref_cta_html(d)
    if "</main>" in s:
        s = s[:m.start()] + s[m.end():]
        return s.replace("</main>", "</main>\n" + arc, 1)
    return s[:m.start()] + arc + s[m.end():]
def _subpages_write(m, only=None):
    urls=[]
    for sl,p_,sub,its in SUBP:
        if only is not None and sl not in only: continue
        T,pitems=m[p_]; plabel=T[1]; lab=_sublabel(sub); n=len(its); canon=f"{B}tasks/{sl}.html"
        its=sorted(its,key=lambda x:(not x.get("featured"),-(x.get("github_stars") or 0),x["name"].lower()))
        h1=subtask_h1(p_,sub,lab,plabel)
        title=build_extras.clip_title(f"{subtask_title(p_,sub,lab,plabel,n)} · AgentScout")
        _st=subtask_title(p_,sub,lab,plabel,n); _nm=', '.join(x['name'] for x in its[:3])
        desc=next((d for d in (f"{_st}, including {_nm}. Link-checked, with pricing as makers state it.",f"{_st}, including {_nm}. Link-checked.",f"{_st}, including {_nm}.") if len(d)<=158),f"{_st}, including {_nm}."[:158])
        starred=[x for x in its if x.get("github_stars")][:3]
        from collections import Counter
        cats=Counter(x["category"] for x in its).most_common(3)
        intro=(f"{e(build_subtasks.SUBDESC[sub])} Of the {len(pitems):,} tools on our <a href=\"{p_}.html\">{e(plabel)}</a> page, {n:,} fit this narrower job. "
               f"By pricing: {e(build_subtasks.price_line(its))}. "
               +(f"The most-starred open repos here are "+", ".join(f'<a href="../tools/{x["slug"]}.html">{e(x["name"])}</a> ({x["github_stars"]:,} stars)' for x in starred)+". " if starred else "")
               +"Most come from the "+", ".join(f'<a href="../categories/{build_extras.catslug(c)}.html">{e(c)}</a> ({k})' for c,k in cats)+" categor"+("ies." if len(cats)>1 else "y."))
        sibs=[(sl2,sub2,its2) for sl2,p2,sub2,its2 in SUBP if p2==p_ and sl2!=sl]
        sibh=('<h2 style="font-size:16px;margin:32px 0 10px">More from '+e(plabel)+'</h2><div class="badges"><a class="b uc" href="'+p_+'.html">All '+e(plabel)+f' tools ({len(pitems):,})</a>'+"".join(f'<a class="b uc" href="{sl2}.html">{e(_sublabel(sub2).capitalize())} ({len(i2):,})</a>' for sl2,sub2,i2 in sibs)+'<a class="b uc" href="./">All tasks →</a></div>')
        top=its[:3]
        faq=[(f"What are the best AI tools for {plabel} focused on {lab}?",f"We list {n:,}. The first three by GitHub stars and featured status are "+"; ".join(f"{x['name']}: {x['description']}" for x in top)),
             (f"Are there free or open-source options?",f"Yes: {build_subtasks.price_line(its)}. Pricing is as each maker states it." if any(x["pricing"] in build_subtasks.OPEN|build_subtasks.FREE for x in its) else f"Pricing breakdown: {build_subtasks.price_line(its)}.")]
        faqh='<h2 style="font-size:16px;margin:32px 0 10px">FAQ</h2>'+"".join(f'<h3 style="font-size:15px;margin:16px 0 6px">{e(q)}</h3><p style="margin:0">{e(a)}</p>' for q,a in faq)
        body=(f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Tasks</a> / <a href="{p_}.html">{e(_cap(plabel))}</a> / {e(_cap(lab))}</div><section class="calm"><h1 style="text-align:left">{e(h1)}</h1>'
              f'<p class="lede" style="margin-left:0;text-align:left">{intro}</p><div class="grid">{"".join(card(x) for x in its)}</div>{ai_ref_cta_html("../")}{build_subtasks.repo_table(its)}{faqh}{sibh}<p class="disclose">Tools are grouped by what each says it does. Missing one? <a href="../submit.html">Submit it free</a>.</p></section>')
        ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":h1,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
            {"@type":"ItemList","numberOfItems":n,"itemListElement":build_extras.itemlist_elements(its, cap=(build_extras.SLIM_ITEMLIST if n>build_extras.SLIM_ITEMLIST else n))},
            {"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq]},
            {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Tasks","item":B+"tasks/"},{"@type":"ListItem","position":3,"name":_cap(plabel),"item":f"{B}tasks/{p_}.html"},{"@type":"ListItem","position":4,"name":_cap(lab),"item":canon}]}]}
        import build_machine_schema as _machine_schema
        ld,_=_machine_schema.ensure_task_graph(ld, body, canon, its)
        open(f"tasks/{sl}.html","w").write(shell("../",title,desc,canon,body,ld)); urls.append(canon)
    return urls
def pages(t):
    build_subtasks.dump(t)
    os.makedirs("tasks",exist_ok=True); m=mapping(t); urls=[]
    global SUBP
    SUBP=build_subtasks.subpages(m,t,_existing_sets())
    keep=set(m)|{sp[0] for sp in SUBP}
    for f in glob.glob("tasks/*.html"):
        if os.path.basename(f)!="index.html" and os.path.basename(f)[:-5] not in keep: os.remove(f)
    for s,(T,items) in m.items():
        _,label,_,_,_,intro=T; n=len(items); canon=f"{B}tasks/{s}.html"
        h1=f"{task_title(s,label)} (2026)"
        title=f"{task_title(s,label)} (2026) · AgentScout"
        desc=f"Compare {n:,} AI agents and tools for {label}, including {', '.join(x['name'] for x in items[:3])}. Link-checked, with pricing as makers state it."[:158]
        _ang=_TASK_ANGLE.get(s)
        if _ang: h1,title,desc=_ang["h1"],_ang["title"]+" · AgentScout",_ang["desc"](n,items)
        rel=[(s2,T2) for s2,(T2,i2) in m.items() if s2!=s and len(set(id(a) for a in i2)&set(id(a) for a in items))>=2]
        rel=sorted(rel,key=lambda r:-len(set(id(a) for a in m[r[0]][1])&set(id(a) for a in items)))
        if s in ORIG: rel=[r for r in rel if r[0] in ORIG][:8]+[r for r in rel if r[0] not in ORIG][:3]  # original pages keep their related list; newer tasks are appended
        else: rel=rel[:8]
        relh='<h2 style="font-size:16px;margin:32px 0 10px">Related tasks</h2><div class="badges">'+"".join(f'<a class="b uc" href="{s2}.html">{e(_cap(T2[1]))} ({len(m[s2][1])})</a>' for s2,T2 in rel)+'<a class="b uc" href="./">All tasks →</a></div>'
        if s not in ORIG:  # newer task pages also link the categories their tools come from
            from collections import Counter
            cc=Counter(x["category"] for x in items).most_common()
            relh='<h2 style="font-size:16px;margin:32px 0 10px">Browse these categories</h2><div class="badges">'+"".join(f'<a class="b uc" href="../categories/{build_extras.catslug(c)}.html">{e(c)} ({k})</a>' for c,k in cc)+'</div>'+relh
        phone_extra=""
        phone_faq=[]
        if s=="phone-calls":
            import build_list_copy as _list_copy
            phone_extra, phone_faq=_list_copy.phone_calls_block()
        if s=="vfx":
            import build_list_copy as _list_copy
            phone_extra, phone_faq=_list_copy.vfx_block()
        if s=="browsing-the-web":
            import build_list_copy as _list_copy
            phone_extra, phone_faq=_list_copy.browsing_block()
        body=(f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Tasks</a> / {e(_cap(label))}</div><section class="calm"><h1 style="text-align:left">{e(h1)}</h1>{phone_extra}'
              f'<p class="lede" style="margin-left:0;text-align:left">{e(intro)} We list {n:,} tools for {e(label)} below, each with a link-checked page, pricing as the maker states it and alternatives.</p>'+(
              '<p>The list is the shelf. <a href="../guides/how-to-choose-a-browser-for-ai-agents.html">How to choose a browser for AI agents</a> covers when you need a real browser, local versus cloud, and how a browser MCP server connects.</p>' if s=="browsing-the-web" else "")+f'<p class="tcount" style="margin:0 0 6px;font-size:14px;color:var(--muted)">{n:,} tools: {e(build_subtasks.price_line(items))}.</p>'+(_ang["pointer"] if _ang else "")+_MEDIA_PTR.get(s,"")+
              f'{_grid(items,s)}{ai_ref_cta_html("../")}{build_subtasks.repo_table(items)}{relh}<p class="disclose">Tools are matched to tasks by category, use cases and what each tool says it does. Missing one? <a href="../submit.html">Submit it free</a>.</p></section>')
        ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":h1,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
            {"@type":"ItemList","numberOfItems":n,"itemListElement":build_extras.itemlist_elements(items, cap=(build_extras.SLIM_ITEMLIST if s in build_extras.SLIM_TASKS else n))},
            {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Tasks","item":B+"tasks/"},{"@type":"ListItem","position":3,"name":_cap(label),"item":canon}]}]}
        if phone_faq:
            ld["@graph"].append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in phone_faq]})
        import build_machine_schema as _machine_schema
        ld,_=_machine_schema.ensure_task_graph(ld, body, canon, items)
        open(f"tasks/{s}.html","w").write(shell("../",title,desc,canon,body,ld)); urls.append(canon)
    canon=B+"tasks/"; title=f"AI Agents by Task: {len(m)} Jobs, Best Tools for Each · AgentScout"
    desc=f"Find the best AI agents for {len(m)} tasks, from writing code and browsing the web to voice agents, research and customer support."[:158]
    tiles="".join(f'<a class="card" href="{s}.html"><div class="ct"><h3>{e(_cap(T[1]))}</h3></div><p>{len(items):,} tools · {e(", ".join(x["name"] for x in items[:3]))}</p></a>' for s,(T,items) in sorted(m.items(),key=lambda kv:kv[1][0][1]))
    body=f'<div class="crumb"><a href="../">AgentScout</a> / Tasks</div><section class="calm"><h1 style="text-align:left">AI agents by task</h1><p class="lede" style="margin-left:0;text-align:left">Start from the job you need done. {len(m)} tasks, each with the agent tools that handle it.</p><figure style="margin:18px 0 24px;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--soft)"><video autoplay loop muted playsinline preload="metadata" poster="../assets/animations/agentscout-workflow-infographic-poster.webp" style="display:block;width:100%;height:auto;max-width:100%"><source src="../assets/animations/agentscout-workflow-infographic.mp4" type="video/mp4"></video></figure><div class="grid" data-pg>{tiles}</div>{_subindex(m)}</section>'
    ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":"AI agents by task","description":desc,"url":canon},{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Tasks","item":canon}]},{"@type":"VideoObject","name":"3-Stage Autonomous AI Agent & MCP Production Pipeline","description":"Animated architecture breakdown showing how engineering teams chain MCP context servers, coding agents, and browser verification across tasks.","thumbnailUrl":B+"assets/animations/agentscout-workflow-infographic-poster.webp","contentUrl":B+"assets/animations/agentscout-workflow-infographic.mp4","uploadDate":"2026-10-26T17:00:00-07:00","duration":"PT20S"}]}
    open("tasks/index.html","w").write(shell("../",title,desc,canon,body,ld)); urls.insert(0,canon)
    urls+=_subpages_write(m)
    urls.append(submit_page(t)); urls.append(about_page(t)); urls.append(privacy_page(t)); urls.append(refunds_page()); urls.append(ad_policy_page())
    # terms.html is a published legal page. Keep it in the sitemap on every rebuild.
    if os.path.exists("terms.html"):
        urls.append(B+"terms.html")
    return urls
def write_selected(t, slugs, sub_slugs=None):
    """Rewrite only the named task pages (and optional subtask pages). Does not dump subtasks.json or touch other tasks."""
    os.makedirs("tasks",exist_ok=True)
    m=mapping(t)
    global SUBP
    SUBP=build_subtasks.subpages(m,t,_existing_sets())
    want=set(slugs)
    for s,(T,items) in m.items():
        if s not in want: continue
        _,label,_,_,_,intro=T; n=len(items); canon=f"{B}tasks/{s}.html"
        h1=f"{task_title(s,label)} (2026)"
        title=f"{task_title(s,label)} (2026) · AgentScout"
        desc=f"Compare {n:,} AI agents and tools for {label}, including {', '.join(x['name'] for x in items[:3])}. Link-checked, with pricing as makers state it."[:158]
        _ang=_TASK_ANGLE.get(s)
        if _ang: h1,title,desc=_ang["h1"],_ang["title"]+" · AgentScout",_ang["desc"](n,items)
        rel=[(s2,T2) for s2,(T2,i2) in m.items() if s2!=s and len(set(id(a) for a in i2)&set(id(a) for a in items))>=2]
        rel=sorted(rel,key=lambda r:-len(set(id(a) for a in m[r[0]][1])&set(id(a) for a in items)))
        if s in ORIG: rel=[r for r in rel if r[0] in ORIG][:8]+[r for r in rel if r[0] not in ORIG][:3]
        else: rel=rel[:8]
        relh='<h2 style="font-size:16px;margin:32px 0 10px">Related tasks</h2><div class="badges">'+"".join(f'<a class="b uc" href="{s2}.html">{e(_cap(T2[1]))} ({len(m[s2][1])})</a>' for s2,T2 in rel)+'<a class="b uc" href="./">All tasks →</a></div>'
        if s not in ORIG:
            from collections import Counter
            cc=Counter(x["category"] for x in items).most_common()
            relh='<h2 style="font-size:16px;margin:32px 0 10px">Browse these categories</h2><div class="badges">'+"".join(f'<a class="b uc" href="../categories/{build_extras.catslug(c)}.html">{e(c)} ({k})</a>' for c,k in cc)+'</div>'+relh
        phone_extra=""
        phone_faq=[]
        body=(f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Tasks</a> / {e(_cap(label))}</div><section class="calm"><h1 style="text-align:left">{e(h1)}</h1>{phone_extra}'
              f'<p class="lede" style="margin-left:0;text-align:left">{e(intro)} We list {n:,} tools for {e(label)} below, each with a link-checked page, pricing as the maker states it and alternatives.</p>'+
              f'<p class="tcount" style="margin:0 0 6px;font-size:14px;color:var(--muted)">{n:,} tools: {e(build_subtasks.price_line(items))}.</p>'+(_ang["pointer"] if _ang else "")+_MEDIA_PTR.get(s,"")+
              f'{_grid(items,s)}{ai_ref_cta_html("../")}{build_subtasks.repo_table(items)}{relh}<p class="disclose">Tools are matched to tasks by category, use cases and what each tool says it does. Missing one? <a href="../submit.html">Submit it free</a>.</p></section>')
        ld={"@context":"https://schema.org","@graph":[{"@type":"CollectionPage","name":h1,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","url":B}},
            {"@type":"ItemList","numberOfItems":n,"itemListElement":build_extras.itemlist_elements(items, cap=(build_extras.SLIM_ITEMLIST if s in build_extras.SLIM_TASKS else n))},
            {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":"Tasks","item":B+"tasks/"},{"@type":"ListItem","position":3,"name":_cap(label),"item":canon}]}]}
        if phone_faq:
            ld["@graph"].append({"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in phone_faq]})
        import build_machine_schema as _machine_schema
        ld,_=_machine_schema.ensure_task_graph(ld, body, canon, items)
        open(f"tasks/{s}.html","w").write(shell("../",title,desc,canon,body,ld))
    if sub_slugs:
        _subpages_write(m, only=set(sub_slugs))
    return m
def submit_categories(t):
    """Category <option value> list for /submit.html and /categories.json."""
    extra = [
        "data & analytics", "DevOps & cloud", "QA & testing", "finance & accounting",
        "legal & compliance", "HR & recruiting", "education & tutoring", "healthcare & biotech",
        "e-commerce & retail", "robotics & physical AI",
    ]
    names = sorted({x["category"] for x in t} | set(extra))
    if "other" not in names:
        names.append("other")
    return names


def submit_page(t):
    import build_sponsor
    m=build_sponsor.load_metrics(t)
    import build_counts
    tools_exact = f"{int(m['tools_count']):,}"
    pages_exact = f"{int(m['indexed_pages_count']):,}"
    canon=B+"submit.html"; cats=submit_categories(t); title="Submit an AI Tool or Get Featured ($0–$99) · AgentScout"
    desc="Submit your AI agent tool or MCP server to AgentScout. Free listing, $15 Fast-Track, $49 Category Pin, $59/month Side Spot, or $99 1-Week Sponsor."
    inp='style="width:100%;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box"'
    def f(id,label,typ="text",req=True,extra=""): return f'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="{id}">{label}{"" if req else " <span style=\"color:var(--faint);font-weight:400\">(optional)</span>"}</label><input id="{id}" name="{id}" type="{typ}" {"required" if req else ""} {extra} {inp}>'
    opts="".join(f'<option value="{e(c)}">{e(c)}</option>' for c in cats)
    json.dump(cats, open("categories.json", "w", encoding="utf-8"), indent=2)
    open("categories.json", "a", encoding="utf-8").write("\n")
    pkg_sel=(
        '<fieldset id="spkg-field" class="spkg-field">'
        '<legend class="spkg-legend">1. Choose your listing package</legend>'
        '<div class="spkg-grid">'
        '<label class="spkg-opt spkg-active" data-pkg-card="free">'
        '<input type="radio" name="pkg" value="free" checked>'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">Free Community Listing '+_chip("✓ 100% Free Forever")+'</span><span class="spkg-price">$0 <small>forever</small></span></span>'
        '<span class="spkg-desc">30-day review · Permanent <code style="font-size:12px">/tools/&lt;slug&gt;.html</code> page + <code style="font-size:12px">SoftwareApplication</code> schema · Listed in <code style="font-size:12px">llms.txt</code> &amp; MCP server (<code style="font-size:12px">com.agentscouthq/directory</code>)</span></span></label>'
        '<label class="spkg-opt spkg-opt-fast" data-pkg-card="fast_29">'
        '<input type="radio" name="pkg" value="fast_29">'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">Fast-Track + 7-Day Launch Boost '+_chip("⚡ FAST-TRACK LAUNCH · $15 ONE-TIME")+'</span><span class="spkg-price">$15 <small>one-time</small></span></span>'
        '<span class="spkg-desc"><b>Same-day priority review (live in the next batch)</b> · <b>7-day featured pin</b> on Latest tools (<code style="font-size:12px">/new.html</code>) + category Featured pin · Full FAQ Page + pros/cons enrichment · Launch post on <b>@AgentScoutHQ</b> and <b>@clampdown19</b> · <b>Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow.</b></span></span></label>'
        '<label class="spkg-opt spkg-opt-pop" data-pkg-card="featured_49">'
        '<input type="radio" name="pkg" value="featured_49">'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">30-Day Category Pin + Sponsored SEO/AEO Placement '+_chip("★ BEST VALUE · $49 ONE-TIME")+'</span><span class="spkg-price">$49 <small>one-time</small></span></span>'
        '<span class="spkg-desc"><b>Everything in $15 upgraded to a full 30-day top category pin</b> (4x+ longer for $34 more) · <b>A labeled Sponsored spot on related <code style="font-size:12px">/best/</code> and <code style="font-size:12px">/compare/</code> pages</b>, kept separate from our rankings · A labeled sponsored entry in our AI feeds and MCP search · Dedicated spotlight on <b>both @clampdown19 &amp; @AgentScoutHQ</b></span></span></label>'
        '<label class="spkg-opt spkg-opt-vip" data-pkg-card="sponsor_99">'
        '<input type="radio" name="pkg" value="sponsor_99">'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">1-Week Sitewide Sponsor + Newsletter Top Slot '+_chip("🔥 1 EXCLUSIVE SLOT · 7 DAYS · $99 ONE-TIME")+'</span><span class="spkg-price">$99 <small>one-time · 7 days</small></span></span>'
        f'<span class="spkg-desc"><b>Everything in $49</b> + 7 days in the exclusive sitewide top sponsor bar across all <span data-live-pages>{__import__("build_counts").exact_pages(m["indexed_pages_count"]):,}</span> pages, one Sponsored card between the hero and New today on the homepage, and the top “Sponsored by” slot in Wednesday&#39;s AgentScout Weekly newsletter</span></span></label>'
        '<label class="spkg-opt spkg-opt-rail" data-pkg-card="rail_39">'
        '<input type="radio" name="pkg" value="rail_39">'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">$39/month Sponsor Rail + Fast-Track '+_chip("MONTHLY + FAST-TRACK")+'</span><span class="spkg-price">$39 <small>recurring · cancel anytime</small></span></span>'
        '<span class="spkg-desc">$39/month Sponsor Rail + Fast-Track (recurring · cancel anytime). Sitewide rail slot on T1–T3 or B1–B3, plus the full Fast-Track launch package. The tool details below feed both the listing and the rail pill.</span></span></label>'
        '<label class="spkg-opt" data-pkg-card="sidespot_59">'
        '<input type="radio" name="pkg" value="sidespot_59">'
        '<span class="spkg-body"><span class="spkg-row"><span class="spkg-name">Side Spot + Fast-Track</span><span class="spkg-price">$59 <small>recurring · cancel anytime</small></span></span>'
        '<span class="spkg-desc">$59/month Side Spot + Fast-Track. Choose S1 or S2. Fast-Track is included once at signup.</span></span></label>'
        '</div></fieldset>'
    )
    import build_sponsor_rail
    rail_cfg = build_sponsor_rail.load()
    import build_side_spots
    side_cfg = build_side_spots.load()
    rail_fields = (
        '<div id="rail-details" hidden>'
        '<h3 style="margin:0 0 8px;font-size:15px">Sponsor Rail details</h3>'
        '<p class="muted" style="margin:0 0 8px;font-size:13.5px">These fields apply only to the $39/month Sponsor Rail + Fast-Track package. Your tool name, website, logo fallback, and category below are reused for the rail pill.</p>'
        f'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="rail_slot">Rail slot</label>'
        f'<select id="rail_slot" name="rail_slot" disabled {inp}>{build_sponsor_rail.slot_options_html(rail_cfg)}</select>'
        + f("rail_logo_url", "Logo URL", "url", False, 'placeholder="https://... (optional — defaults to your site\'s favicon)" maxlength="300" disabled')
        + f("rail_label", "Short rail label", "text", False, 'maxlength="32" placeholder="Optional 2–3 word label (defaults to your category)" disabled')
        + '</div>'
    )
    side_fields = (
        '<div id="side-details" hidden>'
        '<h3 style="margin:0 0 8px;font-size:15px">Side Spot details</h3>'
        '<p class="muted" style="margin:0 0 8px;font-size:13.5px">These fields apply only to the $59/month Side Spot + Fast-Track package. Choose an open slot.</p>'
        f'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="side_slot">Side Spot slot</label>'
        f'<select id="side_slot" name="side_slot" disabled {inp}>{build_side_spots.slot_options_html(side_cfg)}</select>'
        + '</div>'
    )
    nl_opt=(
        '<label class="sf-nl-opt" for="sf-newsletter">'
        '<input id="sf-newsletter" name="newsletter_optin" type="checkbox" value="yes">'
        '<span><b>Also send me AgentScout Weekly + the free 50 AI Agents &amp; 50 MCP Servers Cheat Sheet</b> <span style="color:var(--faint);font-weight:400">(optional · 1 email/wk, unsubscribe anytime)</span></span>'
        '</label>'
    )
    pr_fields=(
        '<div id="pr-fields" hidden>'
        +f("prtitle","Prompt title","text",False,'maxlength="80"')
        +'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="prcat">Category</label><select id="prcat" name="prcat" '+inp+'><option value="coding-agents">Coding agents</option><option value="mcp">MCP</option><option value="browser-agents">Browser agents</option></select>'
        +'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="prprompt">Your prompt</label><textarea id="prprompt" name="prprompt" maxlength="2000" rows="6" placeholder="Paste the full prompt here." style="width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box"></textarea>'
        +f("prworks","Works with (e.g. Claude, Cursor, Copilot)","text",False,'maxlength="120"')
        +'</div>'
    )
    form=(f'<form id="sf" action="javascript:void(0)" method="post" style="max-width:620px;text-align:left" novalidate>'+pkg_sel+rail_fields+side_fields+pr_fields
          +f("name","Tool name",extra='maxlength="80"')+f("website","Website","url",extra='placeholder="https://" maxlength="300"')+f("github","GitHub repo","url",False,'placeholder="https://github.com/…" maxlength="300"')
          +f'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="category">Category</label><select id="category" name="category" {inp}>{opts}</select>'
          +f'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="pricing">Pricing</label><select id="pricing" name="pricing" {inp}><option>Open source</option><option>Free</option><option>Freemium</option><option>Paid</option><option>Open source + cloud</option><option>Enterprise / contact sales</option></select>'
          +f'<label id="desclab" style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="desc">Short description</label><textarea id="desc" name="desc" required maxlength="500" rows="3" style="width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box"></textarea>'
          +f("email",'Your email (maker) <span aria-hidden="true" class="reqmark">*</span><span class="sr-only" style="position:absolute;left:-9999px">(required)</span>',"email",True,'maxlength="120" aria-required="true" autocomplete="email"')+f("x","Your X handle","text",False,'placeholder="@yourhandle" maxlength="30"')
          +'<label style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="found">How did you find us? <span aria-hidden="true" class="reqmark">*</span><span class="sr-only" style="position:absolute;left:-9999px">(required)</span></label><select id="found" name="found" required aria-required="true" style="width:100%;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box"><option value="">Choose one</option><option value="X (Twitter)">X (Twitter)</option><option value="Google search">Google search</option><option value="Another AI directory">Another AI directory</option><option value="AI assistant (Grok / ChatGPT / Claude / Perplexity)">AI assistant (Grok / ChatGPT / Claude / Perplexity)</option><option value="Newsletter">Newsletter</option><option value="Friend or colleague">Friend or colleague</option><option value="Reddit">Reddit</option><option value="Product Hunt">Product Hunt</option><option value="GitHub">GitHub</option><option value="Other">Other</option></select><div id="foundotherwrap" hidden><label id="foundotherlab" style="display:block;margin:14px 0 6px;font-weight:600;font-size:14px" for="foundother">Where did you find us? <span id="foundotherreq" aria-hidden="true" class="reqmark">*</span><span id="foundotheropt" style="color:var(--faint);font-weight:400" hidden>(optional)</span></label><input id="foundother" name="foundother" type="text" maxlength="100" aria-required="false" placeholder="Which directory, AI assistant, or X post? (optional for dropdowns, required for Other)" style="width:100%;height:44px;padding:0 12px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit;box-sizing:border-box"></div>'
          +nl_opt
          +'<input type="hidden" id="as-referrer" name="referrer" maxlength="300" value="" autocomplete="off"><div aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden"><label for="company">Company (leave empty)</label><input id="company" name="company" type="text" tabindex="-1" autocomplete="off"></div><div id="sf-turnstile" data-sitekey="0x4AAAAAAFfaxf14aQF-sky1" style="margin-top:12px;min-height:65px;max-width:100%"></div><p id="sfts" role="status" style="min-height:20px;margin:12px 0 0;font-size:14px"></p><p id="sfts-retry-wrap" hidden style="margin:8px 0 0"><button type="button" class="btn" id="sfts-retry" style="min-height:44px;height:44px">Try verification again</button> <a id="sfts-email" href="mailto:support@agentscouthq.com?subject=Tool%20submission">Email support@agentscouthq.com</a></p><p id="serr" role="alert" style="min-height:0;margin:0;font-size:14px"></p><button id="sbtn" class="btn primary" type="submit" style="height:46px;margin-top:6px">Submit for free review</button><p id="spkg-note" class="spkg-note" hidden></p><p style="margin:4px 0 0;font-size:14px">Follow <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;min-height:44px"><b>@clampdown19</b></a> (Founder) &amp; <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;min-height:44px"><b>@AgentScoutHQ</b></a> on X for daily founder stack teardowns and launch shoutouts.</p></form>'
          +'<div id="sdone" hidden style="max-width:620px;text-align:left;border:1px solid var(--accent);border-radius:12px;padding:18px;margin-top:8px"><b>Thanks, your submission is in!</b> <span id="sdone-msg">Your tool is in our 30-day review — check your inbox for your expected delivery date and confirmation details.</span> Questions? Email <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a>.<p id="sdone-pay" hidden style="margin:12px 0"><a id="sdone-pay-btn" class="btn primary" href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer">Complete Stripe Checkout →</a>'+__import__("build_sponsor").pay_note("")+'</p><p id="sdone-nl" hidden style="margin:10px 0"><a id="sdone-nl-btn" class="btn" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=submit_form_optin&amp;utm_campaign=newsletter" target="_blank" rel="noopener noreferrer">Confirm Free Newsletter &amp; 50-Tool Cheat Sheet →</a></p><div class="builder-loop" style="margin:14px 0;padding:14px 16px;border:1px solid var(--accent);border-radius:10px;background:var(--card)"><h3 style="font-size:16px;margin:0 0 6px">🚀 While your listing is in review — join the builder loop</h3><p style="margin:0 0 12px;color:var(--muted);font-size:13.8px;line-height:1.5">We post daily founder stack teardowns and launch shoutouts from both <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> (Founder) and <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a>. Follow both and tag us in your launch post so we can quote-post you, and grab the free 50-tool cheat sheet + weekly newsletter.</p><div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center"><a class="btn primary" href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer" style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3">Follow @clampdown19 (Founder) on X →</a><a class="btn primary" href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer" style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3">Follow @AgentScoutHQ on X →</a><a class="btn" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=submit_page&amp;utm_campaign=newsletter" target="_blank" rel="noopener noreferrer" data-nl style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3">Get the Free 50-Tool AI Agent Cheat Sheet + Weekly Newsletter →</a></div></div><p style="margin:10px 0 0"><b>Want same-day priority review, a Featured category pin &amp; X spotlight?</b> <a href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer">Fast-Track + 7-Day Boost ($15) →</a> · <a href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer">30-Day Category Pin + Sponsored SEO/AEO ($49 ★) →</a> · <a href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer">1-Week homepage and newsletter sponsorship →</a>.</p>'+__import__("build_sponsor").pay_note("")+'<p style="margin:10px 0 0">While you wait, grab a <a href="badges.html#featured-badge">Featured on AgentScout badge</a> for your site or README.</p></div>'          +'<div class="nlspot builder-loop" style="max-width:620px;text-align:left;border:1.5px solid var(--accent);border-radius:12px;padding:16px 18px;margin:16px 0;background:var(--card);box-shadow:var(--shadow);box-sizing:border-box"><h2 style="font-size:16px;margin:0 0 6px">🚀 While your listing is in review — join the builder loop</h2><p style="margin:0 0 12px;color:var(--muted);font-size:14px;line-height:1.5">We post daily founder stack teardowns and launch shoutouts from both <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> (Founder) and <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a> — and every approved tool is eligible for our Wednesday newsletter&#39;s Maker Spotlight. Follow both accounts on X and grab the free 50 AI Agents &amp; 50 MCP Servers Cheat Sheet Pack below.</p><div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center"><a class="btn primary" href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer" style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3;max-width:100%">Follow @clampdown19 (Founder) on X →</a><a class="btn primary" href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer" style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3;max-width:100%">Follow @AgentScoutHQ on X →</a><a class="btn" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=submit_page&amp;utm_campaign=newsletter" target="_blank" rel="noopener noreferrer" data-nl style="height:auto;min-height:40px;padding:8px 14px;white-space:normal;text-align:center;line-height:1.3;max-width:100%">Get the Free 50-Tool AI Agent Cheat Sheet + Weekly Newsletter →</a></div><p class="nlmsg muted" aria-live="polite" style="margin:10px 0 0;font-size:13.5px"></p></div>')
    js='<script src="submit-turnstile.js?v=' + ASSET_V + '"></script>' + r"""<script>var SUBMIT_URL="https://api.agentscouthq.com/submit",SUBMIT_URLS=["https://api.agentscouthq.com/submit","https://agentscout-image.agentscouthq.workers.dev/submit"];var UPD="";var TS_SITEKEY=(window.AgentScoutTurnstile&&AgentScoutTurnstile.SITEKEY)||"0x4AAAAAAFfaxf14aQF-sky1";if(window.AgentScoutTurnstile)AgentScoutTurnstile.start();function sfTs(){return window.AgentScoutTurnstile?AgentScoutTurnstile.readToken():"";}function postSub(bodyStr){return window.AgentScoutTurnstile.postJson(SUBMIT_URLS,bodyStr);}
/* as-ref-form:start */
function asOwnHost(h){h=String(h||"").toLowerCase().replace(/\.$/,"");if(!h)return true;if(h==="agentscouthq.com"||h==="www.agentscouthq.com"||h.slice(-17)===".agentscouthq.com")return true;try{var p=(location.hostname||"").toLowerCase();if(p&&h===p)return true}catch(e){}return false}
function asHttpRef(raw){var s=String(raw==null?"":raw).replace(/[\u0000-\u001f\u007f]/g,"").trim();if(!s)return"";try{var u=new URL(s);if(u.protocol!=="http:"&&u.protocol!=="https:")return"";if(asOwnHost(u.hostname))return"";u.username="";u.password="";u.hash="";var out=u.toString();if(out.length>300)out=out.slice(0,300);if(/[\r\n]/.test(out))return"";var again=new URL(out);if(again.protocol!=="http:"&&again.protocol!=="https:")return"";if(asOwnHost(again.hostname))return"";return out}catch(e){return""}}
function asExtRef(){var u="";try{if(typeof ASReferrer==="function")u=asHttpRef(ASReferrer())}catch(e){}if(!u){try{u=asHttpRef(document.referrer)}catch(e2){}}var el=document.getElementById("as-referrer");if(el)el.value=u;return u}
function asGaSubmit(url,found){try{if(typeof gtag!=="function")return;if(window["ga-disable-G-TGDXK5F13D"])return;var C=window.ASConsent;if(!C||typeof C.get!=="function")return;var s=C.get();if(!s||!s.ready||!s.analytics||(s.strict&&!s.decided))return;var host="";if(url){try{host=new URL(url).hostname}catch(e){}}gtag("event","submit_tool",{referrer_host:host,referrer_url:String(url||"").slice(0,100),found:String(found==null?"":found)})}catch(e){}}
/* as-ref-form:end */
(function(){var v=document.querySelector("[data-defer-video]");if(v&&"IntersectionObserver" in window&&!matchMedia("(prefers-reduced-motion: reduce)").matches){var vo=new IntersectionObserver(function(es){if(es.some(function(e){return e.isIntersecting})){v.setAttribute("loop","");v.play().catch(function(){});vo.disconnect()}},{rootMargin:"200px 0px"});vo.observe(v)}})();
var PKG_CFG={
  free:{btn:"Submit for free review ($0)",note:"",label:"Free Community Listing ($0)",url:""},
  fast_29:{btn:"Submit Tool & Checkout ($15 via Stripe) →",note:"Submitting saves your tool to our same-day priority queue and opens Stripe Checkout ($15). Prefer X Money? Send $15 to @clampdown19 on X after submitting. EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. Refunds: https://agentscouthq.com/refunds.html",label:"Fast-Track + 7-Day Launch Boost ($15)",url:"https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e"},
  featured_49:{btn:"Submit Tool & Checkout ($49 via Stripe) →",note:"Submitting saves your tool to our same-day priority queue and opens Stripe Checkout ($49). Prefer X Money? Send $49 to @clampdown19 on X after submitting. EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. Refunds: https://agentscouthq.com/refunds.html",label:"30-Day Category Pin + Sponsored SEO/AEO ($49)",url:"https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00"},
  sponsor_99:{btn:"Submit Tool & Checkout ($99 via Stripe) →",note:"Submitting saves your tool to our immediate priority queue and opens Stripe Checkout ($99 one-time). Prefer X Money? Send $99 to @clampdown19 on X after submitting. EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. Refunds: https://agentscouthq.com/refunds.html",label:"1-Week Sitewide Sponsor ($99)",url:"https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01"},
  rail_39:{btn:"Submit Tool & Checkout ($39/mo via Stripe) →",note:"Submitting saves your tool to our same-day priority queue and opens Stripe Checkout ($39/month). EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. Refunds: https://agentscouthq.com/refunds.html",label:"$39/month Sponsor Rail + Fast-Track",url:""},
  sidespot_59:{btn:"Submit Tool & Checkout ($59/mo via Stripe) →",note:"Submitting saves your tool to our same-day priority queue and opens Stripe Checkout ($59/month). EU and UK buyers: paying starts delivery right away, which ends the 14-day cancellation right. Refunds: https://agentscouthq.com/refunds.html",label:"Side Spot + Fast-Track ($59/month)",url:""}
};
function curPkg(){var r=document.querySelector('input[name="pkg"]:checked');return(r&&PKG_CFG[r.value])?r.value:"free"}
function railSlotCard(slot){
  if(!slot)return null;
  var cards=document.querySelectorAll(".rail-slot.open");
  for(var i=0;i<cards.length;i++){
    var idEl=cards[i].querySelector(".rail-slot-id");
    var id=idEl?String(idEl.textContent||"").split("·")[0].trim():"";
    if(id===slot)return cards[i];
  }
  return null;
}
function railCheckoutUrl(){
  var sel=document.getElementById("rail_slot"),slot=sel?String(sel.value||"").trim():"";
  var card=railSlotCard(slot);if(!card)return"";
  var btn=card.querySelector("[data-checkout-href]");
  var href=btn?btn.getAttribute("data-checkout-href"):"";
  if(href)return href;
  var base=card.getAttribute("data-checkout-url")||"";
  if(!base)return"";
  return base+(base.indexOf("?")>=0?"&":"?")+"client_reference_id=rail-"+slot.toLowerCase();
}
function sideSlotCard(slot){
  if(!slot)return null;
  var cards=document.querySelectorAll(".side-slot.open");
  for(var i=0;i<cards.length;i++){
    var idEl=cards[i].querySelector(".side-slot-id");
    var id=idEl?String(idEl.textContent||"").split("·")[0].trim():"";
    if(id===slot)return cards[i];
  }
  return null;
}
function sideCheckoutUrl(){
  var sel=document.getElementById("side_slot"),slot=sel?String(sel.value||"").trim():"";
  var card=sideSlotCard(slot);if(!card)return"";
  var btn=card.querySelector("[data-checkout-href]");
  var href=btn?btn.getAttribute("data-checkout-href"):"";
  if(href)return href;
  var base=card.getAttribute("data-checkout-url")||"";
  if(!base)return"";
  return base+(base.indexOf("?")>=0?"&":"?")+"client_reference_id=side-"+slot.toLowerCase();
}
function syncSideDetails(val){
  var box=document.getElementById("side-details");
  var on=val==="sidespot_59";
  if(box)box.hidden=!on;
  var el=document.getElementById("side_slot");
  if(el){el.disabled=!on;el.required=on;el.setAttribute("aria-required",on?"true":"false")}
}
function pickSideSlot(slot){
  syncPkg("sidespot_59");
  var sel=document.getElementById("side_slot");
  if(sel&&slot){
    var opt=[].filter.call(sel.options,function(o){return o.value===slot&&!o.disabled})[0];
    if(opt)sel.value=slot;
  }
  var details=document.getElementById("side-details");
  var fm=details||document.getElementById("free-form")||document.getElementById("sf");
  if(fm)fm.scrollIntoView({behavior:"smooth",block:"start"});
}
function syncRailDetails(val){
  var box=document.getElementById("rail-details");
  var on=val==="rail_39";
  if(box)box.hidden=!on;
  ["rail_slot","rail_logo_url","rail_label"].forEach(function(id){
    var el=document.getElementById(id);if(!el)return;
    el.disabled=!on;
    if(id==="rail_slot"){el.required=on;el.setAttribute("aria-required",on?"true":"false")}
  });
}
function pickRailSlot(slot){
  syncPkg("rail_39");
  var sel=document.getElementById("rail_slot");
  if(sel&&slot){
    var opt=[].filter.call(sel.options,function(o){return o.value===slot&&!o.disabled})[0];
    if(opt)sel.value=slot;
  }
  var details=document.getElementById("rail-details");
  var fm=details||document.getElementById("free-form")||document.getElementById("sf");
  if(fm)fm.scrollIntoView({behavior:"smooth",block:"start"});
  var focusEl=document.getElementById("rail_slot")||document.getElementById("name")||document.getElementById("sf");
  if(focusEl&&focusEl.focus)try{focusEl.focus({preventScroll:true})}catch(_f){focusEl.focus()}
}
function syncPkg(val){
  if(!PKG_CFG[val])val="free";
  var rs=document.querySelectorAll('input[name="pkg"]');
  for(var i=0;i<rs.length;i++){rs[i].checked=(rs[i].value===val)}
  var cs=document.querySelectorAll('[data-pkg-card]');
  for(var j=0;j<cs.length;j++){cs[j].classList.toggle("spkg-active",cs[j].getAttribute("data-pkg-card")===val)}
  var b=document.getElementById("sbtn"),nt=document.getElementById("spkg-note"),c=PKG_CFG[val];
  if(b&&!UPD)b.textContent=c.btn;
  if(nt){nt.textContent=c.note;nt.hidden=!c.note}
  syncRailDetails(val);
  syncSideDetails(val);
}
(function(){
  var rs=document.querySelectorAll('input[name="pkg"]');
  for(var i=0;i<rs.length;i++){rs[i].addEventListener("change",function(){syncPkg(this.value)})}
  var ps=document.querySelectorAll('[data-pick-pkg]');
  for(var k=0;k<ps.length;k++){ps[k].addEventListener("click",function(e){
    var p=this.getAttribute("data-pick-pkg");
    if(p&&PKG_CFG[p]){syncPkg(p);var fm=document.getElementById("free-form");if(fm){e.preventDefault();fm.scrollIntoView({behavior:"smooth",block:"start"})}}
  })}
  var rails=document.querySelectorAll("[data-rail-slot]");
  for(var r=0;r<rails.length;r++){rails[r].addEventListener("click",function(e){
    var slot=this.getAttribute("data-rail-slot");
    if(!slot)return;
    e.preventDefault();
    pickRailSlot(slot);
  })}
  var sides=document.querySelectorAll("[data-side-slot]");
  for(var s=0;s<sides.length;s++){sides[s].addEventListener("click",function(e){
    var slot=this.getAttribute("data-side-slot");
    if(!slot)return;
    e.preventDefault();
    pickSideSlot(slot);
  })}
  var qs=new URLSearchParams(location.search),qp=qs.get("pkg");
  if(qp&&PKG_CFG[qp])syncPkg(qp);
  else {syncRailDetails(curPkg());syncSideDetails(curPkg());}
  if(qs.get("type")!=="update"){
    ["name","website","github","category","pricing","desc","email","x","found","foundother"].forEach(function(k){
      var val=qs.get(k),el=document.getElementById(k);
      if(val&&el&&!el.value)el.value=val;
    });
  }
})();
var PRMODE=new URLSearchParams(location.search).get("type")==="prompt";
(function(){if(!PRMODE)return;
function hideF(id){var el=document.getElementById(id);if(el)el.hidden=true;var lb=document.querySelector('label[for="'+id+'"]');if(lb)lb.style.display="none"}
["name","website","github","category","pricing","desc"].forEach(hideF);
var pf=document.getElementById("spkg-field");if(pf)pf.hidden=true;
var sb=document.getElementById("spkg-block");if(sb)sb.hidden=true;
var rd=document.getElementById("rail-details");if(rd)rd.hidden=true;
var pr=document.getElementById("pr-fields");if(pr)pr.hidden=false;
var h=document.querySelector("section h1");if(h)h.textContent="Submit a prompt";
var l=document.querySelector("section .lede");if(l)l.textContent="Send us one prompt that makes a coding, MCP or browser agent do better work. Hand-written and original only - we check every prompt by hand before it goes live.";
var fh=document.getElementById("free-form");if(fh)fh.textContent="Submit your prompt";
var b=document.getElementById("sbtn");if(b)b.textContent="Submit prompt for review";
})();
(function(){var P=new URLSearchParams(location.search),tl=(P.get("tool")||"").toLowerCase();if(P.get("type")!=="update"||!/^[a-z0-9-]{1,100}$/.test(tl))return;
fetch("tools.json",{cache:"no-cache"}).then(function(r){return r.json()}).then(function(T){var x=(T||[]).filter(function(y){return y.slug===tl})[0];if(!x)return;UPD=tl;function s(id,v){var el=document.getElementById(id);if(el&&v)el.value=v}
s("name",x.name);s("website",x.website||x.url);s("github",x.github);var c=document.getElementById("category");if([].some.call(c.options,function(o){return o.text===x.category}))c.value=x.category;
var pm={"Open source":"Open source","Free":"Free","Freemium":"Freemium","Paid":"Paid","Open source + cloud":"Open source + cloud","Enterprise":"Enterprise / contact sales"};if(pm[x.pricing])document.getElementById("pricing").value=pm[x.pricing];
var h=document.querySelector("section h1");if(h)h.textContent="Suggest an edit: "+x.name;var l=document.querySelector("section .lede");if(l)l.innerHTML='Spotted something wrong or out of date on the <a></a> listing? Fix the fields below and tell us what changed. We check every suggestion before anything on the site changes. It\'s free, also for makers.';if(l){var la=l.querySelector("a");la.textContent=x.name;la.setAttribute("href","tools/"+tl+".html")}
document.getElementById("desclab").textContent="What should change? (no links here)";document.getElementById("desc").placeholder="e.g. Pricing is now $20/month; the repo moved to a new org.";var b=document.querySelector("#sf button[type=submit]");if(b)b.textContent="Send suggested edit"}).catch(function(){})})();(function(){var f=document.getElementById("sf"),er=document.getElementById("serr");function v(id){return document.getElementById(id).value.trim()}var fs=document.getElementById("found"),fo=document.getElementById("foundotherwrap"),WD={"Another AI directory":1,"AI assistant (Grok / ChatGPT / Claude / Perplexity)":1,"X (Twitter)":1,"Other":1};if(fs&&fo)fs.addEventListener("change",function(){var sh=!!WD[fs.value],isO=fs.value==="Other",inp=document.getElementById("foundother"),rq=document.getElementById("foundotherreq"),op=document.getElementById("foundotheropt");fo.hidden=!sh;if(inp){inp.required=isO;inp.setAttribute("aria-required",isO?"true":"false")}if(rq)rq.hidden=!isO;if(op)op.hidden=isO});function fnd(){var a=v("found"),o=WD[a]?v("foundother"):"",hf=a==="Other"?(o?"Other ("+o+")":"Other"):(o?a+" ("+o+")":a),wf=(a==="AI assistant (Grok / ChatGPT / Claude / Perplexity)"||o)?"Other":a,wo=a==="Other"?o:(o?a+" ("+o+")":(a==="AI assistant (Grok / ChatGPT / Claude / Perplexity)"?a:""));return{a:a,o:o,hf:hf,wf:wf,wo:wo}}
function okUrl(u,gh){try{var x=new URL(u);return(x.protocol==="https:"||x.protocol==="http:")&&(!gh||/(^|\.)github\.com$/.test(x.hostname))}catch(e){return false}}
f.addEventListener("submit",function(e){e.preventDefault();var PR=PRMODE;var n=PR?v("prtitle"):v("name"),w=PR?"":v("website"),g=PR?"":v("github"),d=PR?v("prprompt"):v("desc"),m=v("email"),x=v("x").replace(/^@/,""),pk=PR?"free":curPkg(),pc=PKG_CFG[pk]||PKG_CFG.free,nlChk=document.getElementById("sf-newsletter"),nlOpt=(nlChk&&nlChk.checked)?"yes":"no";
var railSlot=(!PR&&pk==="rail_39")?v("rail_slot"):"",railLogo=(!PR&&pk==="rail_39")?v("rail_logo_url"):"",railLabel=(!PR&&pk==="rail_39")?v("rail_label"):"";
var sideSlot=(!PR&&pk==="sidespot_59")?v("side_slot"):"";
var bad=PR?(!v("prtitle")?"Please add a title for your prompt.":!v("prprompt")?"Please paste your prompt.":!m?"Please add your maker email.":!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m)?"Please add a valid email.":""):!n?"Please add the tool name.":!okUrl(w)?"Please add a full website link starting with https://":(g&&!okUrl(g,1))?"The GitHub link should be a github.com URL.":!d?"Please add a short description.":!m?"Please add your maker email.":!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m)?"Please add a valid email.":(x&&!/^[A-Za-z0-9_]{1,15}$/.test(x))?"X handles use letters, numbers and _ only.":(pk==="rail_39"&&!railSlot)?"Please choose an open Sponsor Rail slot.":(pk==="rail_39"&&!railCheckoutUrl())?"That Sponsor Rail slot is not available.":(pk==="rail_39"&&railLogo&&!okUrl(railLogo))?"Please add a full logo link starting with https://":(pk==="sidespot_59"&&!sideSlot)?"Please choose an open Side Spot.":(pk==="sidespot_59"&&!sideCheckoutUrl())?"That Side Spot is not available.":"";
if(!bad){var F=fnd();if(!F.a){bad="Please tell us how you found us.";fs.focus()}else if(F.a==="Other"&&!F.o){bad="Please say where you found us.";document.getElementById("foundother").focus()}}er.textContent=bad;if(bad)return;var ts=sfTs();if(TS_SITEKEY&&!ts){er.textContent=window.AgentScoutTurnstile?AgentScoutTurnstile.missingTokenText():"Please complete the quick check above, then press Submit.";try{window.AgentScoutTurnstile&&AgentScoutTurnstile.reveal()}catch(_ts){}return;}
var pkTag=(pk!=="free"?"[PACKAGE: "+pc.label+"] ":"")+(nlOpt==="yes"?"[NL_OPTIN: yes] ":"");
var body=PR?"Prompt title: "+n+"\nCategory: "+v("prcat")+"\nWorks with: "+(v("prworks")||"-")+"\nPrompt:\n"+d+"\nMaker email: "+(m||"-")+"\nX: "+(x?"@"+x:"-")+"\n"+(fnd().a?"How I found you: "+fnd().a+(fnd().o?" ("+fnd().o+")":"")+"\n":""):"Package: "+pc.label+"\nNewsletter Opt-In: "+nlOpt+"\nTool name: "+n+"\nWebsite: "+w+"\nGitHub: "+(g||"-")+"\nCategory: "+v("category")+"\nPricing: "+v("pricing")+"\nDescription: "+d+"\nMaker email: "+(m||"-")+"\nX: "+(x?"@"+x:"-")+"\n"+(pk==="rail_39"?"Rail slot: "+railSlot+"\nLogo URL: "+(railLogo||"-")+"\nRail label: "+(railLabel||"-")+"\n":"")+(pk==="sidespot_59"?"Side Spot: "+sideSlot+"\n":"")+(fnd().a?"How I found you: "+fnd().a+(fnd().o?" ("+fnd().o+")":"")+"\n":"");
var mail=PR?"mailto:support@agentscouthq.com?subject="+encodeURIComponent("Prompt submission: "+n)+"&body="+encodeURIComponent(body):"mailto:support@agentscouthq.com?subject="+encodeURIComponent((pk!=="free"?"["+pc.label+"] ":"")+"Tool submission: "+n)+"&body="+encodeURIComponent(body);document.getElementById("smail").href=mail;
var btn=f.querySelector("button[type=submit]");btn.disabled=true;btn.textContent="Sending…";
var bhUrl="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&utm_medium=submit_form_optin&utm_campaign=newsletter"+(m?"&email="+encodeURIComponent(m):"");
if(nlOpt==="yes"){try{fetch(bhUrl,{mode:"no-cors",credentials:"omit"}).catch(function(){})}catch(_e){}}
var refUrl=asExtRef();postSub(JSON.stringify(PR?{name:n,website:"",github:"",category:v("prcat"),pricing:"Free",desc:(pkTag+d).slice(0,500),prompt:d.slice(0,2000),works_with:v("prworks"),email:m,x:x,newsletter_optin:nlOpt,company:v("company"),type:"prompt",tool:"",how_found:(pkTag+fnd().hf).slice(0,120),found:fnd().wf,found_other:(pkTag+fnd().wo).slice(0,100),referrer:refUrl,turnstileToken:ts}:{name:n,website:w,github:g,category:({"MCP servers":"MCP & infra","agent infra":"MCP & infra"})[v("category")]||v("category"),pricing:v("pricing"),desc:(pkTag+d).slice(0,500),email:m,x:x,newsletter_optin:nlOpt,company:v("company"),type:UPD?"update":"new",tool:UPD||"",how_found:(pkTag+fnd().hf).slice(0,120),found:fnd().wf,found_other:(pkTag+fnd().wo).slice(0,100),referrer:refUrl,turnstileToken:ts,rail_slot:railSlot,rail_logo_url:railLogo,rail_label:railLabel,side_slot:sideSlot})).then(function(j){if(true){try{asGaSubmit(refUrl,fnd().a)}catch(_ga){}f.hidden=true;var sd=document.getElementById("sdone");sd.hidden=false;if(PR){var sm2=document.getElementById("sdone-msg");if(sm2)sm2.textContent="Thanks - your prompt is in our review queue. We check every prompt by hand before it goes live.";}if(nlOpt==="yes"){var snl=document.getElementById("sdone-nl"),snb=document.getElementById("sdone-nl-btn");if(snl)snl.hidden=false;if(snb)snb.href=bhUrl;if(!pc.url&&pk!=="rail_39"&&pk!=="sidespot_59"){try{window.open(bhUrl,"_blank","noopener")}catch(_e2){}}}var payUrl=pk==="rail_39"?railCheckoutUrl():(pk==="sidespot_59"?sideCheckoutUrl():pc.url);if(payUrl){var sp=document.getElementById("sdone-pay"),sb=document.getElementById("sdone-pay-btn"),sm=document.getElementById("sdone-msg");if(pk==="fast_29"){var subKey=j&&(j.key||j.submission_key||j.submissionKey||j.id);if(subKey)payUrl=pc.url+(pc.url.indexOf("?")>=0?"&":"?")+"client_reference_id="+encodeURIComponent(String(subKey));}if(sp)sp.hidden=false;if(sb){sb.href=payUrl;sb.textContent="Continue to Stripe Checkout ("+pc.label+") →"}if(sm)sm.textContent="Your tool is in our priority same-day launch queue! Complete your "+pc.label+" checkout below:";window.open(payUrl,"_blank","noopener")}}}).catch(function(e){try{window.AgentScoutTurnstile&&AgentScoutTurnstile.invalidate()}catch(_r){}var msg=window.AgentScoutTurnstile?AgentScoutTurnstile.submitFailureText(e&&e.message):(e&&e.message&&e.message!=="Failed to fetch"?e.message:"We could not send it right now.");er.innerHTML="";er.appendChild(document.createTextNode(msg+" "));var a=document.createElement("a");a.href=mail;a.textContent="Send it by email instead";er.appendChild(a);}).finally(function(){btn.disabled=false;btn.textContent=PR?"Submit prompt for review":(UPD?"Send suggested edit":pc.btn);});})})()</script>"""+build_sponsor.live_metrics_script("", catalog=False)
    tiers=build_sponsor.packages_grid(t,m=m,on_submit=True)
    body=(f'<div class="crumb"><a href="./">AgentScout</a> / Submit a tool</div><section class="calm"><h1 style="text-align:left">Submit your AI agent tool</h1>'
          f'<p class="lede" style="margin-left:0;text-align:left"><strong>List your AI agent tool or MCP server on AgentScout.</strong> Free listings stay free forever. We review every submission, check the links, and write a plain-English description. <span data-live-tools>{tools_exact}</span> tools listed so far.</p>'
          f'<ul class="quick-answer submit-pkgs" style="margin:12px 0 0;text-align:left">'
          f'<li><a href="#tier-free"><strong>Free</strong></a>: $0, live after a 30-day review</li>'
          f'<li><a href="#tier-fast-track"><strong>Fast-Track</strong></a>: $15, same-day review plus a 7-day Launch Boost</li>'
          f'<li><a href="#tier-category-pin"><strong>Category Pin</strong></a>: $49, 30 days plus a labeled Sponsored spot on best-of and compare pages</li>'
          f'<li><a href="#rail-slots"><strong>Sponsor Rail</strong></a>: $39 a month</li>'
          f'<li><a href="#tier-sponsor"><strong>Sitewide sponsor</strong></a>: $99 for 1 week</li>'
          f'<li><a href="#tier-sidespot"><strong>Side Spot</strong></a>: $59 a month, 2 spots, Fast-Track included once</li>'
          f'</ul>'
          f'{INLINE_NL}'
          f'<div id="spkg-block"><h2 id="packages" style="font-size:19px;margin:22px 0 8px">Listing &amp; launch packages</h2>{tiers}'
          f'<figure style="margin:18px 0 24px;border-radius:14px;overflow:hidden;border:1px solid var(--line);background:var(--soft)"><video muted playsinline preload="none" data-defer-video poster="assets/animations/agentscout-sponsor-placements-poster.webp" style="display:block;width:100%;height:auto;max-width:100%"><source src="assets/animations/agentscout-sponsor-placements.mp4" type="video/mp4"></video></figure></div>'
          f'<h2 id="free-form" style="font-size:19px;margin:28px 0 6px">Submit your tool details</h2><p class="muted" style="margin:0 0 12px;font-size:14px">Select your package below and fill out your tool details. Choosing a paid boost ($15 Fast-Track, $39/mo Sponsor Rail, $49 Category Pin, $59/month Side Spot, or $99 1-Week Sponsor) saves your submission to our priority same-day queue and opens Stripe Checkout (or pay via X Money to <a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a>).</p>'
          f'{form}<p class="disclose" style="max-width:620px">Submissions go straight to the AgentScout team. Prefer email? <a id="smail" href="mailto:support@agentscouthq.com?subject=Tool%20submission">Send it from your email app instead</a>. After you&#39;re listed, add a <a href="badges.html">free AgentScout badge</a> or <a href="submit.html#packages">see pricing</a>.</p><p class="disclose" style="max-width:620px">Need a custom sponsorship or multi-month placement? Email <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a>.</p><section class="submit-faq" id="submit-faq" style="margin:22px 0 0"><h2 style="font-size:18px;margin:18px 0 8px">FAQ</h2><details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">How do I submit an AI tool to AgentScout?</summary><p style="margin:8px 0 0">Use the free form on the submit page. AgentScout reviews the listing, checks the links, and writes the description in plain words.</p></details><details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">Is a basic listing free?</summary><p style="margin:8px 0 0">Yes. A free community listing is $0, does not need a card, and goes live after a 30-day review wait.</p></details><details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">What does Fast-Track cost?</summary><p style="margin:8px 0 0">Fast-Track is $15. It is the same-day priority review with a 7-day launch boost.</p></details><details style="margin:0 0 10px"><summary style="cursor:pointer;font-weight:600">What do the paid placements cost?</summary><p style="margin:8px 0 0">Category Pin is $49. A homepage Side Spot is $59 a month, with 2 spots. A 1-week sitewide sponsor is $99. Sponsor Rail slots are $39 a month.</p></details></section></section>{build_sponsor.placement_lightbox_html()}{js}')
    ld={"@context":"https://schema.org","@type":"WebPage","name":title,"description":desc,"url":canon,"video":{"@type":"VideoObject","name":"AgentScout 6-Tier Launch & Placement Visibility Map","description":"Animated site placement guide showing where $0 Free, $15 Fast-Track, $39/mo Sponsor Rail, $49 Category Pin, $59/month Side Spot, and $99 1-Week Sitewide Sponsor tools appear across AgentScout.","thumbnailUrl":"https://agentscouthq.com/assets/animations/agentscout-sponsor-placements-poster.webp","contentUrl":"https://agentscouthq.com/assets/animations/agentscout-sponsor-placements.mp4","uploadDate":"2026-10-26T18:00:00-07:00","duration":"PT20S"},"mainEntity":{"@type":"OfferCatalog","name":"AgentScout Submission & Launch Packages","itemListElement":[{"@type":"Offer","name":"Free Community Listing","price":"0","priceCurrency":"USD","url":"https://agentscouthq.com/submit.html#free-form","description":"30-day review, permanent indexed /tools/<slug>.html page + SoftwareApplication schema, and listing in llms.txt & MCP server."},{"@type":"Offer","name":"Fast-Track + 7-Day Launch Boost","price":"15","priceCurrency":"USD","url":"https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e","description":"Same-day priority review (live in next batch), 7-day Featured pin on Latest tools (/new.html) + category Featured pin, full FAQ Page + pros/cons profile enrichment, and launch post on @AgentScoutHQ and @clampdown19 with a branded launch visual or product artwork."},{"@type":"Offer","name":"30-Day Category Pin + Sponsored SEO/AEO Placement","price":"49","priceCurrency":"USD","url":"https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00","description":"Everything in $15 Fast-Track upgraded to a full 30-day top category pin, a labeled Sponsored spot on related /best/ and /compare/ pages kept separate from our rankings, and a labeled sponsored entry in our AI feeds and MCP search, and dedicated X spotlight across @clampdown19 & @AgentScoutHQ."},{"@type":"Offer","name":"Sponsor Rail + Fast-Track","price":"39","priceCurrency":"USD","url":"https://agentscouthq.com/submit.html#rail-slots","description":"One of six sitewide Sponsor Rail slots. Fast-Track is included. $39/month recurring."},{"@type":"Offer","name":"Homepage Side Spot + Fast-Track","price":"59","priceCurrency":"USD","url":"https://agentscouthq.com/submit.html#tier-sidespot","description":"A labeled Sponsored card in the homepage right column on desktop and a full-width card in the phone feed. Two spots only, S1 and S2. Fast-Track is included once at signup. $59/month recurring."},{"@type":"Offer","name":"1-Week Sitewide Sponsor + Newsletter Top Slot","price":"99","priceCurrency":"USD","url":"https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01","description":f"Everything in $49 Category Pin plus 7 days in the exclusive sitewide top sponsor bar across all {m['indexed_pages_count']:,} pages, one Sponsored card between the homepage hero and New today, and #1 Sponsored by slot in Wednesday's AgentScout Weekly newsletter."},]}}
    page=shell("",title,desc,canon,body,ld)
    page=page.replace("</head>", '<script type="application/ld+json">'+'{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "How do I submit an AI tool to AgentScout?", "acceptedAnswer": {"@type": "Answer", "text": "Use the free form on the submit page. AgentScout reviews the listing, checks the links, and writes the description in plain words."}}, {"@type": "Question", "name": "Is a basic listing free?", "acceptedAnswer": {"@type": "Answer", "text": "Yes. A free community listing is $0, does not need a card, and goes live after a 30-day review wait."}}, {"@type": "Question", "name": "What does Fast-Track cost?", "acceptedAnswer": {"@type": "Answer", "text": "Fast-Track is $15. It is the same-day priority review with a 7-day launch boost."}}, {"@type": "Question", "name": "What do the paid placements cost?", "acceptedAnswer": {"@type": "Answer", "text": "Category Pin is $49. A homepage Side Spot is $59 a month, with 2 spots. A 1-week sitewide sponsor is $99. Sponsor Rail slots are $39 a month."}}]}'+'</script></head>', 1)
    import build_ci
    page=build_ci.place_block(page,"free",build_ci.cmp_table(),'<form id="sf"',after=False)
    page=tune_submit_paint(page)
    open("submit.html","w").write(page)
    # submit_page rewrites the whole file, so put back the rail slots, audience
    # stats, and the submit share image that later passes expect to find.
    try:
        import build_sponsor_rail
        build_sponsor_rail.refresh()
    except Exception as exc:
        print("submit rail refresh skipped:", exc)
    try:
        import build_side_spots
        build_side_spots.refresh()
    except Exception as exc:
        print("submit side spots refresh skipped:", exc)
    try:
        import build_sponsor_stats
        build_sponsor_stats.refresh_submit()
    except Exception as exc:
        print("submit stats refresh skipped:", exc)
    try:
        import build_og
        build_og.stamp_share_tags()
    except Exception as exc:
        print("submit share image skipped:", exc)
    # submit_page rewrites the file, so restore the privacy banner and the
    # consent.js / track.js tags that sitewide() normally adds.
    page = open("submit.html", encoding="utf-8").read()
    page = ensure_shared_scripts("submit.html", page, "")
    open("submit.html", "w", encoding="utf-8").write(page)
    return canon


# Head keeps the Turnstile stub and preconnect. api.js loads only after the
# visitor focuses or starts the form. Server-side Siteverify stays required.
TURNSTILE_HEAD = (
    '<link rel="preconnect" href="https://challenges.cloudflare.com">'
    '<script>window.asTsLoad=window.asTsLoad||function(){window.asTsLoaded=1};</script>'
)

def tune_submit_paint(s):
    """Keep the submit lede off the critical path of parser-blocking scripts.

    submit-turnstile.js and app.js sit at the bottom of the body with defer.
    Turnstile's api.js stays off the first load and starts when the visitor
    focuses or starts the form. The form script still calls
    AgentScoutTurnstile.start() on DOMContentLoaded to bind that listener.
    """
    s = s.replace(
        '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=asTsLoad" async defer></script>',
        "",
    )
    if 'rel="preconnect" href="https://challenges.cloudflare.com"' not in s.split("</head>", 1)[0]:
        mark = '<meta name="viewport" content="width=device-width,initial-scale=1">'
        if mark in s:
            s = s.replace(mark, mark + TURNSTILE_HEAD, 1)
        else:
            s = s.replace("</head>", TURNSTILE_HEAD + "</head>", 1)
    if '<script defer src="submit-turnstile.js' not in s:
        s=s.replace('<script src="submit-turnstile.js','<script defer src="submit-turnstile.js',1)
    if '<script defer src="app.js' not in s:
        s=s.replace('<script src="app.js','<script defer src="app.js',1)
    if 'DOMContentLoaded",function(){var SUBMIT_URL=' not in s and '<script>var SUBMIT_URL=' in s:
        s=s.replace('<script>var SUBMIT_URL=','<script>document.addEventListener("DOMContentLoaded",function(){var SUBMIT_URL=',1)
        s=s.replace('</script><script data-live-metrics>','});</script><script data-live-metrics>',1)
    boot=as_boot.NEW
    wrapped='<script>document.addEventListener("DOMContentLoaded",function(){'+boot[len("<script>"):-len("</script>")]+'});</script>'
    if boot in s and wrapped not in s:
        s=s.replace(boot, wrapped, 1)
    # Critical rules cover the first screen. styles.css stays a blocking link:
    # loading it after first paint moved the banner, the logo, and the short-viewport gutters.
    css=open("submit-critical.css",encoding="utf-8").read().replace("</","<\\/")
    start=s.find('<style id="submit-critical">')
    if start<0:
        s=s.replace("</head>", f'<style id="submit-critical">{css}</style></head>', 1)
    else:
        end=s.find("</style>", start)
        inner=s[start+len('<style id="submit-critical">'):end]
        # Rail and Side Spot rules are appended inside this same style tag.
        extra=""
        for marker in ("#tier-free,#tier-fast-track", "#tier-sidespot{", "@media(max-width:640px){.pkg-grid{margin-right:0}}"):
            at=inner.find(marker)
            if at>=0:
                extra=inner[at:]
                break
        s=s[:start]+f'<style id="submit-critical">{css}{extra}</style>'+s[end+len("</style>"):]
    s=re.sub(
        r'<noscript><link rel="stylesheet" href="(styles\.css\?v=\d+)"></noscript><script id="submit-css">.*?</script>',
        r'<link rel="stylesheet" href="\1">',
        s,
        count=1,
        flags=re.S,
    )
    # Yield after the lede so the first paint is not stuck behind the rest of the form.
    if 'id="submit-paint"' not in s:
        s=s.replace('</p><!--nl:inline-->','</p><script id="submit-paint">void 0</script><!--nl:inline-->',1)
    return s
# Inline Beehiiv signup (owner-approved Oct 30 2026). Same subscribe endpoint as the site footer form.
# UTMs: utm_source=agentscout&utm_medium=inline&utm_campaign=newsletter_push
INLINE_NL=('<!--nl:inline--><aside class="nlin" aria-label="Newsletter signup">'
    '<h2>AgentScout Weekly</h2>'
    '<p>The 5 best new AI agent tools and MCP workflows, free every Wednesday. One email. Unsubscribe anytime.</p>'
    '<form class="nlgo" action="https://agentscout.beehiiv.com/subscribe" method="get" target="_blank" rel="noopener noreferrer" data-nlform>'
    '<input type="hidden" name="utm_source" value="agentscout">'
    '<input type="hidden" name="utm_medium" value="inline">'
    '<input type="hidden" name="utm_campaign" value="newsletter_push">'
    '<label class="sr-only" for="nl-inline-email">Email</label>'
    '<input id="nl-inline-email" name="email" type="email" required autocomplete="email" maxlength="120" placeholder="you@example.com" inputmode="email">'
    '<button class="btn primary" type="submit">Subscribe free</button>'
    '</form></aside><!--/nl:inline-->')
NL=('<section id="nlblock" class="nlwrap"><div class="wrap"><div class="nlbox"><div class="nltxt"><h2>AgentScout Weekly + Free 50 AI Agents &amp; 50 MCP Servers Cheat Sheets</h2>'
    '<p>Get the 5 best new AI agent tools, copy-paste MCP workflows, and our high-res 50 AI Agents &amp; 50 MCP Servers Cheat Sheet Pack free every Wednesday — plus daily founder stack teardowns on X from <a href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> &amp; <a href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a>.</p></div>'
    '<div class="nlgo" style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">'
    '<a class="btn primary" href="https://agentscout.beehiiv.com/subscribe?utm_source=agentscout&amp;utm_medium=website&amp;utm_campaign=newsletter" data-nl>Get Free 50-Tool Cheat Sheet →</a>'
    '<a class="btn" href="https://x.com/intent/user?screen_name=clampdown19" target="_blank" rel="noopener noreferrer">Follow @clampdown19 on X ↗</a>'
    '<a class="btn" href="https://x.com/intent/user?screen_name=AgentScoutHQ" target="_blank" rel="noopener noreferrer">Follow @AgentScoutHQ ↗</a>'
    '</div>'
    '</div></div></section>')  # compact lead-magnet + X funnel card (Oct 26 2026)
ASSET_V = "202612310530"  # bump when app.js/styles.css/home-mobile.css/consent.js/pagination.js/home-critical.css change
_ASSET_FILES = r"app\.js|styles\.css|home-mobile\.css|track\.js|compare-picker\.js|consent\.js|share\.js|reviews\.js|submit-turnstile\.js|home-critical\.css|pagination\.js"
def stamp(s):
    """Put the current styles.css/app.js/home-mobile.css cache-bust on a page a generator just wrote.

    sitewide() does this at the end of a full build. News, submit, sponsor, and the
    other Phase 3 generators also stamp here so a page written after that pass still
    matches the publish audit. home-mobile.css is only linked from the homepage, and
    a stale ?v= there keeps phones on the pre-redesign sheet.
    """
    return re.sub(
        r'('+_ASSET_FILES+r')\?v=\d+',
        lambda mm: mm.group(1)+"?v="+ASSET_V,
        s,
    )
def ensure_home_nav_script(s):
    """The homepage menu needs a real app.js tag, same as every other page.

    The after-paint loader is not a click handler. Leaving app.js in that list as
    well would run the menu binder twice, so the second click handler closes what
    the first one just opened.
    """
    s = re.sub(r'(var urls=\[)"app\.js\?v=\d+",', r"\1", s, count=1)
    if not re.search(r'<script\b[^>]*\bsrc="app\.js\?v=\d+"[^>]*>\s*</script>', s, re.I):
        tag = f'<script src="app.js?v={ASSET_V}"></script>'
        m = re.search(r'<script>\(function\(\)\{function start\(\)', s)
        if m:
            s = s[:m.start()] + tag + s[m.start():]
        elif "</body>" in s:
            s = s.replace("</body>", tag + "</body>", 1)
    return s
# Responds is a sort (?sort=responds), not its own page. Same six destinations
# on every hub; only the relative prefix and the Best MCP target change.
# The best hub also links /mcp/ so that chip is not the only self-section link.
_START_HERE_LINKS = {
    "home": (
        ("mcp/status/", "MCP status"),
        ("mcp/?sort=responds", "Responds rankings"),
        ("best/best-mcp-servers-2026.html", "Best MCP"),
        ("guides/", "Guides"),
        ("guides/how-to-automate-workflows-with-ai-agents.html", "Automate workflows"),
        ("guides/how-to-crawl-websites-for-ai-agents.html", "Crawl websites"),
    ),
    "mcp": (
        ("status/", "MCP status"),
        ("?sort=responds", "Responds rankings"),
        ("../best/best-mcp-servers-2026.html", "Best MCP"),
        ("../guides/", "Guides"),
        ("../guides/how-to-automate-workflows-with-ai-agents.html", "Automate workflows"),
        ("../guides/how-to-crawl-websites-for-ai-agents.html", "Crawl websites"),
    ),
    "best": (
        ("../mcp/status/", "MCP status"),
        ("../mcp/?sort=responds", "Responds rankings"),
        ("../mcp/", "MCP by task"),
        ("best-mcp-servers-2026.html", "Best MCP"),
        ("../guides/", "Guides"),
        ("../guides/how-to-automate-workflows-with-ai-agents.html", "Automate workflows"),
        ("../guides/how-to-crawl-websites-for-ai-agents.html", "Crawl websites"),
    ),
}
_START_HERE_RE = re.compile(r"<!--start-here-->.*?<!--/start-here-->", re.S)
def start_here_html(page):
    """One compact chip row. A div, not a nav: the site's `nav` rule is sticky."""
    chips = "".join(
        f'<a href="{e(href)}">{e(label)}</a>' for href, label in _START_HERE_LINKS[page]
    )
    return (
        '<!--start-here--><div class="start-here" role="navigation" aria-labelledby="start-here-label">'
        '<h2 id="start-here-label" class="start-here-label">Start here</h2>'
        f'<div class="start-here-chips">{chips}</div>'
        "</div><!--/start-here-->"
    )
def ensure_start_here(s, page):
    """Rewrite the marked block into its slot. Homepage: after verify-slim, before </header>."""
    block = start_here_html(page)
    s = _START_HERE_RE.sub("", s)
    if page == "home":
        if "<!--/vs:home-->" in s:
            return s.replace("<!--/vs:home-->", "<!--/vs:home-->" + block, 1)
        if "</header>" in s:
            return s.replace("</header>", block + "</header>", 1)
        return s
    if page == "mcp":
        # Before the link-check card. That card is long, and the chips have to sit
        # with the lede, above the task list.
        if "<!--vs:list-->" in s:
            return s.replace("<!--vs:list-->", block + "<!--vs:list-->", 1)
        m = re.search(r'<p class="lede"[^>]*>.*?</p>', s, flags=re.S)
        if m:
            return s[:m.end()] + block + s[m.end():]
        return s
    if page == "best":
        if "<!--/qa:bestidx-->" in s:
            return s.replace("<!--/qa:bestidx-->", "<!--/qa:bestidx-->" + block, 1)
        m = re.search(r'<p class="lede"[^>]*>.*?</p>', s, flags=re.S)
        if m:
            return s[:m.end()] + block + s[m.end():]
        return s
    return s
_SERVICES_RE = re.compile(r'<section id="services" class="hsec".*?</section>', re.S)
_SVC_BACK = '<!--svc:back--><a class="svc-back" href="#services">MCP server test and AI visibility reports</a><!--/svc:back-->'
def stamp_home_service_prices(s):
    """Keep homepage report cards on the regular prices in the report JSON files."""
    mcp = _report_prices()
    vis = json.loads(open("data/ai_visibility_check.json", encoding="utf-8").read())
    mcp_price = next(p["price"] for p in mcp["products"] if p["id"] == "mcp-server-test")
    vis_price = next(p["price"] for p in vis["products"] if p["id"] == "ai-visibility")
    bundle_price = next(p["price"] for p in mcp["products"] if p["id"] == "bundle")
    s = re.sub(
        r'(<h3>MCP server test report</h3>.*?<p class="svc-price"><b>)\$\d+(</b></p>)',
        rf"\1${mcp_price}\2",
        s,
        count=1,
        flags=re.S,
    )
    s = re.sub(
        r'(<h3>AI visibility check</h3>.*?<p class="svc-price"><b>)\$\d+(</b></p>)',
        rf"\1${vis_price}\2",
        s,
        count=1,
        flags=re.S,
    )
    s = re.sub(
        r'(Both reports: <b>)\$\d+(</b>\.)',
        rf"\1${bundle_price}\2",
        s,
        count=1,
    )
    return s
def place_home_services(s):
    """Keep the Services cards directly after the hero.

    The weekly signup stays above the footer. The jump-back link sits in the MCP
    footer column with the other report links, so it does not read as a second
    signup heading under the weekly box. The homepage already has that signup,
    so the footer Newsletter link points at it.
    """
    s = stamp_home_service_prices(s)
    m = _SERVICES_RE.search(s)
    if not m:
        return s
    block = m.group(0)
    if "svc-note" not in block:
        block = block.replace(
            '<div class="svc-grid">',
            '<p class="svc-note">Written reports, separate from directory listing packages.</p><div class="svc-grid">',
            1,
        )
    s = s[:m.start()] + s[m.end():]
    mcp = s.find('<section id="mcp-home"')
    h = s.rfind("</header>", 0, mcp if mcp > 0 else len(s))
    if h < 0:
        s = block + s
    else:
        at = h + len("</header>")
        s = s[:at] + block + s[at:]
    s = re.sub(r'<!--svc:back-->.*?<!--/svc:back-->', '', s, flags=re.S)
    if 'id="nlblock"' in s:
        s = s.replace('href="#nl-foot"', 'href="#nlblock"', 1)
    marker = '>AI visibility check</a>'
    at = s.rfind(marker)
    if at > 0:
        at += len(marker)
        s = s[:at] + _SVC_BACK + s[at:]
    else:
        foot = s.find('<div class="nlfoot"')
        if foot < 0:
            foot = s.find("<footer")
        if foot > 0:
            s = s[:foot] + _SVC_BACK + s[foot:]
    return s
def calm_open(extra=""):
    """Left-aligned directory section. Spacing lives in styles.css (.calm), not inline padding."""
    cls = "calm" + ((" " + extra) if extra else "")
    return f'<section class="{cls}">'
SKIP={"og.html","outreach-tracker.html"}
# ---- Neon link pills (Oct 23 2026, owner). MCP keeps its own strongest pulsing pill (navmcp); these three get a softer static glow. ----
_SV='<svg class="npico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="{}"/></svg>'
_ICO={"ft":"M14.7 6.3a4 4 0 0 0-5.4 5.1L3 17.7 6.3 21l6.3-6.3a4 4 0 0 0 5.1-5.4l-2.6 2.6-2.4-.6-.6-2.4z",  # wrench
      "gen":"M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8zM19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z",  # sparkle
      "mcp":"M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5",  # plug (same as header MCP pill)
      "bt":"M12 2v3M8 5h8a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3zM9.5 10.5v1M14.5 10.5v1M9.5 15h5M2 10v3M22 10v3",  # robot head
      "pr":"M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",  # list (Prompt library)
      "sp":"M12 2l2.4 7.2H22l-6 4.6 2.3 7.2L12 16.5 5.7 21l2.3-7.2-6-4.6h7.6z",  # star (Get Featured / Sponsor)
      "bs":"M3 4h2l2.4 12.2a1.5 1.5 0 0 0 1.5 1.3h8.7a1.5 1.5 0 0 0 1.5-1.2L22 8H7M8 21m-1 0a1 1 0 1 0 2 0a1 1 0 1 0-2 0M18 21m-1 0a1 1 0 1 0 2 0a1 1 0 1 0-2 0",  # cart (Bot Store)
      "bolt":"M13 2L3 14h9l-1 8 10-12h-9l1-8z",
      "fast":"M13 2L3 14h9l-1 8 10-12h-9l1-8z"}  # bolt (Exclusive slot)
def _wrap(k,txt): return f'<span class="npill np{k}">'+_SV.format(_ICO[k])+txt+'</span>'
def _chip(txt): return f'<span class="pkg-chip">{txt}</span>'
def _unpill(s):
    s=re.sub(r'<a class="navft" (href="[^"]*")><span class="npill npft"><svg class="npico".*?</svg>(.*?)</span></a>',r'<a \1>\2</a>',s)
    s=re.sub(r'<span class="npill npgen"><svg class="npico".*?</svg>(.*?)</span>',r'✨ \1',s)
    s=re.sub(r'<a class="footmcp" (href="[^"]*")><span class="npill npmcp"><svg class="npico".*?</svg>(.*?)</span></a>',r'<a \1>\2</a>',s)
    s=re.sub(r'<a class="footsp" (href="[^"]*")><span class="npill npsp"><svg class="npico".*?</svg>(.*?)</span></a>',r'<a \1>\2</a>',s)
    s=re.sub(r'<a class="(?:navbs|footbs)" (href="[^"]*")><span class="npill npbs"><svg class="npico".*?</svg>(.*?)</span></a>',r'<a class="navbs" \1>\2</a>',s)
    s=re.sub(r'<span class="npill npbt"><svg class="npico".*?</svg>(.*?)</span>',r'\1',s)
    s=re.sub(r'<span class="npill nppr"><svg class="npico".*?</svg>(.*?)</span>',r'\1',s)
    return s
def _pill(s):
    s=re.sub(r'(?<!AgentScout</a> / )<a (href="[^"]*free-tools\.html")>((?:All f|F)ree tools(?: →)?)</a>',lambda mm:f'<a class="navft" {mm.group(1)}>'+_wrap("ft",mm.group(2))+'</a>',s)
    s=re.sub(r'(<a class="(?:navgen|footgen)" href="[^"]*">)✨ ([^<]*)</a>',lambda mm:mm.group(1)+_wrap("gen",mm.group(2))+'</a>',s)
    s=re.sub(r'(<a class="navbt" href="[^"]*">)([^<]*)</a>',lambda mm:mm.group(1)+_wrap("bt",mm.group(2))+'</a>',s)
    fm=re.search(r'<footer\b.*?</footer>',s,re.S)  # footer MCP & Sponsor links get neon pills
    if fm:
        f0=fm.group(0)
        f0=re.sub(r'<a (href="[^"]*mcp/connect\.html")>(MCP server)</a>',lambda mm:f'<a class="footmcp" {mm.group(1)}>'+_wrap("mcp",mm.group(2))+'</a>',f0)
        f0=re.sub(r'<a (href="[^"]*sponsor\.html")>(Sponsor / Get Featured)</a>',lambda mm:f'<a class="footsp" {mm.group(1)}>'+_wrap("sp",mm.group(2))+'</a>',f0)
        s=s[:fm.start()]+f0+s[fm.end():]
    return s
def _take_anchor(html, pat):
    """Remove every match of pat and return (html, last match without a leading separator)."""
    found=""
    def grab(mm):
        nonlocal found
        found=re.sub(r'^(?: · )+','',mm.group(0))
        return ""
    html=re.sub(pat, grab, html, flags=re.S)
    return html, found
def _bs_pill(d, label="Bot Store"):
    return f'<a class="navbs" href="{d}bot-store/">'+_wrap("bs", label)+'</a>'
def _div_end(html, start):
    """Index just after the balanced <div> that begins at start. None if it does not close."""
    m=re.match(r'<div\b[^>]*>', html[start:])
    if not m: return None
    i=start+m.end(); depth=1
    while i<len(html) and depth:
        nxt=re.search(r'</?div\b[^>]*>', html[i:])
        if not nxt: return None
        tag=nxt.group(0); i+=nxt.end()
        depth+=-1 if tag.startswith('</') else 1
    return i if depth==0 else None
def _links_bounds(s):
    """Full <div class="links">…</div>, including navscroll-text / navscroll-pills children.
    A non-greedy .*?</div> stops at navscroll-text and hides the pills."""
    m=re.search(r'<div class="links">', s)
    if not m: return None
    end=_div_end(s, m.start())
    if end is None: return None
    return m.start(), end
def _cluster_nav(s, d):
    if 'class="sitenav"' in s:
        return s
    """Plain links stay first. Header neon pills, one of each, immediately before Submit a tool.
    Order: Bot Store, Image Gen, Free tools, MCP, AI bot templates, Get Featured.
    Idempotent when .links contains .navscroll-text and .navscroll-pills (Oct 31 2026): the old
    first-</div> slice never saw the pills, so sitewide() inserted a second Free tools link and
    dropped Bot Store instead of putting it back."""
    loc=_links_bounds(s)
    if not loc: return s
    a,b=loc
    inner=s[a:b]
    inner=re.sub(r'<span class="navpills">','',inner)
    inner=re.sub(r'</span><!--/navpills-->','',inner)
    inner,bs=_take_anchor(inner, r'<a class="navbs" href="[^"]*">.*?</a>')
    inner,gen=_take_anchor(inner, r'<a class="navgen" href="[^"]*">.*?</a>')
    inner,bt=_take_anchor(inner, r'<a class="navbt" href="[^"]*">.*?</a>')
    inner,pr=_take_anchor(inner, r'<a class="navpr" href="[^"]*">.*?</a>')
    inner,ft=_take_anchor(inner, r'<a class="navft" href="[^"]*">.*?</a>')
    if not ft:
        inner,plain=_take_anchor(inner, r'<a href="[^"]*free-tools\.html">(?:All free tools(?: →)?|Free tools)</a>')
        if plain:
            href=re.search(r'href="([^"]*)"', plain)
            label=re.sub(r'<[^>]+>','',plain) or "Free tools"
            ft=f'<a class="navft" href="{href.group(1) if href else d+"free-tools.html"}">'+_wrap("ft", label)+'</a>'
    if not pr: pr=f'<a class="navpr" href="{d}prompts/">' + _wrap("pr", "Prompt library") + '</a>'
    inner,mcp=_take_anchor(inner, r'<a class="navmcp" href="[^"]*">.*?</a>')
    inner,sp=_take_anchor(inner, r'<a class="navsp" href="[^"]*">.*?</a>')
    if not gen or not bt or not ft or not mcp: return s
    if 'npill npbs' not in bs: bs=_bs_pill(d)
    if 'npill npft' not in ft:
        href=re.search(r'href="([^"]*)"', ft)
        label=re.sub(r'<[^>]+>','',ft) or "Free tools"
        ft=f'<a class="navft" href="{href.group(1) if href else d+"free-tools.html"}">'+_wrap("ft", label)+'</a>'
    if 'npill npsp' not in sp: sp=f'<a class="navsp" href="{d}submit.html">'+_wrap("sp","Get Featured")+'</a>'
    # Free tools stays directly after Image Gen. Bot Store leads: the Oct 31 build dropped it from
    # that slot (it was not the duplicate Free tools pill, which was a second free-tools link).
    cluster='<span class="navpills">'+bs+gen+ft+mcp+bt+pr+sp+'</span><!--/navpills-->'
    if 'class="navscroll-pills"' in inner:
        inner,k=re.subn(r'(<div class="navscroll-pills">\s*)(<a class="btn primary" href="[^"]*submit\.html">Submit a tool</a>)', lambda mm: mm.group(1)+cluster+mm.group(2), inner, count=1)
    else:
        inner,k=re.subn(r'(<a class="btn primary" href="[^"]*submit\.html">Submit a tool</a>)', lambda mm: cluster+mm.group(1), inner, count=1)
    if not k: inner+=cluster
    return s[:a]+inner+s[b:]
def _park_chrome(s):
    """Hold the grouped header and column footer out of the legacy link rewriter.
    sitewide() still inserts scripts, asset stamps, and JSON-LD around them.
    """
    held={}
    m=re.search(r'<nav class="sitenav"\b.*?</nav>', s, re.S)
    if m:
        held["nav"]=m.group(0)
        s=s[:m.start()]+"\x00ASNAV\x00"+s[m.end():]
    m=re.search(r'<footer\b[^>]*\bfootcols\b[^>]*>.*?</footer>', s, re.S)
    if m:
        held["foot"]=m.group(0)
        s=s[:m.start()]+"\x00ASFOOT\x00"+s[m.end():]
    return s, held
def _unpark_chrome(s, held):
    if held.get("nav"): s=s.replace("\x00ASNAV\x00", held["nav"], 1)
    if held.get("foot"): s=s.replace("\x00ASFOOT\x00", held["foot"], 1)
    return s


def ensure_terms_footer(s):
    """Company footer links Terms of Service just before Privacy choices, after the Ad Policy link."""
    def fix(m):
        foot = m.group(0)
        if "terms.html" in foot:
            return foot
        def ins(a):
            prefix = a.group(1)
            return f'<a href="{prefix}terms.html">Terms of Service</a>' + a.group(0)
        return re.sub(
            r'<a href="((?:\.\./)*|/)privacy\.html#privacy-choices"',
            ins,
            foot,
            count=1,
        )
    return re.sub(r'<footer\b.*?</footer>', fix, s, count=1, flags=re.S)

def ensure_refund_footer(s):
    """Company footer links the refund policy. Column footers are parked during the link rewrite, so this runs after they are restored."""
    def fix(m):
        foot = m.group(0)
        if "refunds.html" in foot:
            return foot
        return re.sub(
            r'(<a href="((?:\.\./)*|/)privacy\.html">Privacy</a>)',
            lambda a: a.group(1) + f'<a href="{a.group(2)}refunds.html">Refunds</a>',
            foot,
            count=1,
        )
    return re.sub(r'<footer\b.*?</footer>', fix, s, count=1, flags=re.S)
def _once_submit_menu(s):
    """Submit lists Get Featured once. Drop the star pill when the plain link is already there."""
    def fix(m):
        block = m.group(0)
        plain = re.search(r'<a href="[^"]*(?:sponsor|submit)\.html">Get Featured</a>', block)
        pill = re.search(r'<a class="navsp" href="[^"]*(?:sponsor|submit)\.html">.*?</a>', block, re.S)
        if plain and pill:
            block = block.replace(pill.group(0), '', 1)
        return block
    return re.sub(r'<details class="navgroup nav-submit">.*?</details>', fix, s, count=1, flags=re.S)
def _cluster_foot(s, d):
    """Footer neon pills share one group: Bot Store, Image Gen, AI bot templates, Free tools, MCP, Get Featured.
    A column footer (class footcols) is the canonical chrome and is left unchanged.
    """
    m=re.search(r'<footer\b.*?</footer>', s, re.S)
    if not m or 'footcols' in m.group(0): return s
    fo=m.group(0)
    fo=re.sub(r'<span class="footpills">','',fo)
    fo=re.sub(r'</span><!--/footpills-->','',fo)
    fo,gen=_take_anchor(fo, r'(?: · )?<a class="footgen" href="[^"]*">.*?</a>')
    fo,bt=_take_anchor(fo, r'(?: · )?<a class="navbt" href="[^"]*bot-templates/">.*?</a>')
    fo,ft=_take_anchor(fo, r'(?: · )?<a class="navft" href="[^"]*">.*?</a>')
    fo,mcp=_take_anchor(fo, r'(?: · )?<a class="footmcp" href="[^"]*">.*?</a>')
    fo,sp=_take_anchor(fo, r'(?: · )?<a class="footsp" href="[^"]*">.*?</a>')
    fo,bs=_take_anchor(fo, r'(?: · )?<a [^>]*href="[^"]*bot-store/"[^>]*>.*?</a>')
    if not gen or not bt or not ft or not mcp: return s
    if 'npill npbs' not in bs:
        bs=f'<a class="footbs" href="{d}bot-store/">'+_wrap("bs","Bot Store")+'</a>'
    else:
        bs=bs.replace('class="navbs"','class="footbs"',1)
    if 'npill npsp' not in sp: sp=f'<a class="footsp" href="{d}submit.html">'+_wrap("sp","Sponsor / Get Featured")+'</a>'
    parts=[bs, gen, bt, ft, mcp, sp]
    cluster='<span class="footpills">'+' · '.join(parts)+'</span><!--/footpills-->'
    fo=re.sub(r'(?: · ){2,}',' · ',fo)
    fo=re.sub(r'<p>(?: · )+','<p>',fo)
    fo=re.sub(r'</a> \(<a href="mailto:','</a> · (<a href="mailto:',fo)
    fo,k=re.subn(r'(<a href="[^"]*badges\.html">Badges for makers</a>)', lambda mm: mm.group(1)+' · '+cluster, fo, count=1)
    if not k: return s
    return s[:m.start()]+fo+s[m.end():]
def _redirect_stub(s):
    """A moved page, not a document that should load the site scripts.
    mcp/link-status.html keeps a one-line <main> plus the nav, then refreshes to /mcp/status/.
    Same rule as build_seo_new.redirect_stub.
    """
    head=s[:8000]
    return 'http-equiv="refresh"' in head or "location.replace(" in head
def _redirect_chrome(s):
    """Nav and footer to put back after sitewide edits, or None when s is not a redirect stub.

    sitewide() inserts header links on every page. On a redirect stub those
    edits used to stick, because the nav sync skipped meta-refresh pages.
    A stub that has no nav must not gain one.
    """
    if not _redirect_stub(s): return None
    nav=re.search(r'<nav\b[^>]*>.*?</nav>', s, re.S)
    foot=re.search(r'<footer\b[^>]*>.*?</footer>', s, re.S)
    return (nav.group(0) if nav else "", foot.group(0) if foot else "")
def _restore_redirect_chrome(s, held):
    if held is None: return s
    nav, foot = held
    if nav:
        if re.search(r'<nav\b', s):
            s=re.sub(r'<nav\b[^>]*>.*?</nav>', lambda _: nav, s, count=1, flags=re.S)
        elif "<body>" in s:
            s=s.replace("<body>", "<body>"+nav, 1)
    else:
        s=re.sub(r'<nav\b[^>]*>.*?</nav>', '', s, count=1, flags=re.S)
    if foot:
        if re.search(r'<footer\b', s):
            s=re.sub(r'<footer\b[^>]*>.*?</footer>', lambda _: foot, s, count=1, flags=re.S)
    else:
        s=re.sub(r'<footer\b[^>]*>.*?</footer>', '', s, count=1, flags=re.S)
    return s
def shared_scripts_exempt(f, s):
    """Pages that intentionally do not load app.js, consent.js, track.js, and share.js.
    Kept in sync with daily_deep_audit.py.
    - preview/: noindex redirects off the public site
    - r/: private noindex test reports (not the site chrome)
    - data/: email HTML and other raw fragments
    - stats.js.html: a script island, not a page
    - og.html: the 1200x630 social card (also in SKIP)
    - redirect stubs: meta refresh or location.replace (mcp/link-status.html included)
    Anything else is a production page and sitewide() inserts the missing scripts.
    """
    if f.startswith(("preview/","node_modules/","app/","data/","r/","tools/report-kit/")) or f in ("og.html","stats.js.html"): return True
    if os.path.basename(f) in SKIP and "app.js?v=" not in s: return True
    if _redirect_stub(s): return True
    low=s[:800].lower()
    if "<html" not in low and "<!doctype" not in low: return True
    return False
def _src_script(s, filename):
    """A script tag for filename?v=N. defer, async, and src may be in any order."""
    return re.search(
        r'<script\b[^>]*\bsrc="([^"]*?)' + re.escape(filename) + r'\?v=\d+"[^>]*>\s*</script>',
        s,
        re.I,
    )
def _defer_script(prefix, filename):
    return f'<script defer src="{prefix}{filename}?v={ASSET_V}"></script>'
CONSENT_BANNER = (
    '<div class="as-bar" role="region" aria-labelledby="as-bt"><p><b id="as-bt">Privacy choices:</b> '
    "we'd like to measure visits anonymously (our own cookie-free counter plus Google Analytics, which sets its own cookies) "
    "and load Beehiiv's newsletter sign-up, which may set its own cookies. Nothing optional runs until you choose. "
    '<a href="{priv}">Privacy policy</a></p><div class="as-row">'
    '<button type="button" class="btn" data-a="all">Accept all</button>'
    '<button type="button" class="btn" data-a="none">Reject all</button>'
    '<button type="button" class="btn" data-a="custom">Customize</button></div></div>'
)
def ensure_consent_banner(f, s, d):
    """Paint the privacy banner in the first HTML, the same way the homepage does.
    consent.js keeps the stats notice hidden until the visitor accepts.
    """
    if shared_scripts_exempt(f, s) or 'class="as-bar"' in s: return s
    priv = "/privacy.html" if f == "404.html" else f"{d}privacy.html"
    html = CONSENT_BANNER.format(priv=priv)
    m = re.search(r"<body\b[^>]*>", s, re.I)
    if not m: return s
    return s[:m.end()] + html + s[m.end():]
def ensure_shared_scripts(f, s, d):
    """Give a production page the same shared scripts the other pages load.
    Order matches bot-templates detail pages: app.js, consent.js (defer), track.js (defer), share.js.
    share.js on bot-templates stays without defer, the form those pages already use.
    build_share.apply() (called next) adds the deferred share.js on the directories it covers.
    Pages that already have the tags are left unchanged, including nav, footer, and copy.
    defer may sit before src. The old pattern only matched `<script src="…app.js`.
    """
    if shared_scripts_exempt(f, s): return s
    if "app.js?v=" not in s:
        tag=f'<script src="{d}app.js?v={ASSET_V}"></script>'
        m=re.search(r'<script\b[^>]*\bsrc="[^"]*?share\.js\?v=\d+"[^>]*>\s*</script>', s, re.I)
        if m: s=s[:m.start()]+tag+s[m.start():]
        elif "</body>" in s: s=s.replace("</body>", tag+"</body>", 1)
    app=_src_script(s, "app.js")
    if "track.js" not in s and app:
        s=s[:app.end()]+_defer_script(app.group(1), "track.js")+s[app.end():]
    track=_src_script(s, "track.js")
    if "consent.js" not in s and track:
        s=s[:track.start()]+_defer_script(track.group(1), "consent.js")+s[track.start():]
    # A hand-written page can already load consent.js without defer, or after track.js.
    # The audit requires deferred consent immediately before deferred track.
    consent=_src_script(s, "consent.js")
    track=_src_script(s, "track.js")
    if consent and not re.search(r"\bdefer\b", consent.group(0), re.I):
        s=s[:consent.start()]+_defer_script(consent.group(1), "consent.js")+s[consent.end():]
        consent=_src_script(s, "consent.js")
        track=_src_script(s, "track.js")
    if consent and track and consent.start()>track.start():
        tag=consent.group(0)
        s=s[:consent.start()]+s[consent.end():]
        track=_src_script(s, "track.js")
        s=s[:track.start()]+tag+s[track.start():]
    # TASK-28: shared 12-per-page pagination on listing pages only. A page
    # opts in with a bare data-pg attribute on a list container; the
    # data-pg(?!=) test keeps the homepage out (its inline pager writes
    # data-pg="..." in JS, and index.html never carries the attribute).
    if f != "index.html" and re.search(r'data-pg(?!=)', s) and "pagination.js" not in s:
        anch=_src_script(s, "track.js") or _src_script(s, "app.js")
        if anch:
            s=s[:anch.end()]+_defer_script(anch.group(1), "pagination.js")+s[anch.end():]
    # Hand-written bot template pages (github.html, codex-security.html) shipped share.js and never app.js.
    # Keep share.js in the non-defer form the rest of bot-templates/*.html uses.
    if f.startswith("bot-templates/") and "share.js?v=" not in s and "track.js?v=" in s:
        track=_src_script(s, "track.js")
        if track:
            s=s[:track.end()]+f'<script src="{d}share.js?v={ASSET_V}"></script>'+s[track.end():]
    # ad-policy.html and terms.html sit outside build_share's page list.
    # Load share.js the same way the other content pages do: deferred, after track.js.
    if f in ("ad-policy.html", "terms.html") and "share.js?v=" not in s:
        track=_src_script(s, "track.js")
        tag=f'<script src="{d}share.js?v={ASSET_V}" defer></script>'
        if track:
            s=s[:track.end()]+tag+s[track.end():]
        elif "</body>" in s:
            s=s.replace("</body>", tag+"</body>", 1)
    s=ensure_consent_banner(f, s, d)
    return s
_LINK_A=re.compile(r"<a\b[^>]*>.*?</a>", re.S)
_LINK_LABEL=re.compile(r"^(related|see also|jump to|other roles|popular searches|popular with|similar searches|by role|more|free tools|you might also like)(\b[^.]{0,60})?:?$", re.I)
def burst_link_piles(html):
    """Turn a paragraph that is only a middot run of links into spaced tap rows.
    A sentence that happens to contain a few links is left as written."""
    def repl(m):
        p=m.group(0)
        if "linkpile" in p or "guide-list" in p or "disclose" in p or "footmeta" in p or "goodfor" in p:
            return p
        anchors=_LINK_A.findall(p)
        if len(anchors)<3:
            return p
        rest=_LINK_A.sub("", p)
        rest=re.sub(r"<[^>]+>", " ", rest)
        rest=rest.replace("·", " ").replace("&middot;", " ").replace("&#183;", " ")
        rest=re.sub(r"\s+", " ", rest).strip(" :")
        if rest and not _LINK_LABEL.match(rest):
            return p
        label=f'<p class="linkpile-label">{rest}</p>' if rest else ""
        items="".join(f"<li>{a}</li>" for a in anchors)
        return label+f'<ul class="linkpile">{items}</ul>'
    return re.sub(r"<p\b[^>]*>.*?</p>", repl, html, flags=re.S)
def sitewide(t):
    m=mapping(t); bys={x["slug"]:x for x in t}
    for f in glob.glob("**/*.html",recursive=True):
        if os.path.basename(f) in SKIP or f.startswith(("node_modules","app/","preview/")): continue
        s=open(f).read(); o=s
        held=_redirect_chrome(o)
        s, chrome=_park_chrome(s)
        s=re.sub(r'<span class="navpills">(.*?)</span><!--/navpills-->',r'\1',s,flags=re.S)
        s=re.sub(r'<span class="footpills">(.*?)</span><!--/footpills-->',r'\1',s,flags=re.S)  # footer pill group, re-wrapped at the end  # header pill group is re-wrapped at the end
        s=_unpill(s)  # neon pills are re-applied at the end (_pill), so every rule below sees the plain links
        s=re.sub(r'<section class="nlband".*?</section>\n?',"",s,flags=re.S)  # dark "5 agent tools" strip removed sitewide
        d="/" if f=="404.html" else "../"*f.count("/")
        # Oct 23 2026 (owner: one search only): the /s/ hub is "Popular lists" in menus and footers, never "Searches"/"Popular searches"
        s=re.sub(r'(<a href="[^"]*s/">)(?:Searches|Popular searches)</a>',r'\1Popular lists</a>',s)
        s=re.sub(r'<a([^>]*?) href="https://github\.com/Clampdown-web/agentscout/issues/new\?[^"]*?[Ss]ubmission[^"]*"(?: target="_blank")?(?: rel="noopener(?: noreferrer)?")?',lambda mm:f'<a{mm.group(1)} href="{d}submit.html"',s)
        s=re.sub(r'(<div class="links"><a href="[^"]*categories/">Categories</a>)(?!<a href="[^"]*tasks/)',lambda mm:mm.group(1)+f'<a href="{d}tasks/">Tasks</a>',s)
        s=re.sub(r'(<p><a href="[^"]*categories/">Categories</a>)(?! · <a href="[^"]*tasks/)',lambda mm:mm.group(1)+f' · <a href="{d}tasks/">AI agents by task</a>',s)
        s=re.sub(r'<a class="navsrch" href="[^"]*">Search</a>','',s)
        s=re.sub(r'(<div class="links">)(<a href="[^"]*categories/">Categories</a>)',lambda mm:mm.group(1)+f'<a class="navsrch" href="{d}#q">Search</a>'+mm.group(2),s,count=1)
        # Nav "Best" goes to the best-of hub
        s=re.sub(r'<a href="[^"]*best/mcp-servers\.html">Best</a>',lambda mm:f'<a href="{d}best/">Best</a>',s)
        # "For you" (role hub) and "Searches" (search hub) in the main nav, right after Best (Oct 18 2026)
        s=re.sub(r'(<a href="([^"]*)best/">Best</a>)(?!<a href="[^"]*for/">For you</a>)',lambda mm:mm.group(1)+f'<a href="{mm.group(2)}for/">For you</a><a href="{mm.group(2)}s/">Popular lists</a>',s)
        s=re.sub(r'<a class="navvid" href="[^"]*videos/">[^<]*</a>','',s)
        s=re.sub(r'<a class="navbs" href="[^"]*bot-store/">.*?</a>','',s)  # Bot Store is reinserted as the first neon pill (_cluster_nav)
        s=re.sub(r'(<div class="links">.*?<a href="[^"]*news\.html">News</a>)',lambda mm:mm.group(1)+f'<a class="navvid" href="{d}videos/">🎬 Guides</a>',s,count=1,flags=re.S)
        # Strategic header CTA: neon-glow "Get Featured" pill right before "Submit a tool" (Oct 26 2026, owner directive t2906u + t2923u)
        # Homepage hero already has Submit a tool; a second submit.html button beside it is a duplicate.
        s=re.sub(r'<a class="[^"]*navsp[^"]*" href="[^"]*(?:sponsor|submit)\.html">.*?</a>','',s)
        def _featured_before_submit(mm, src=s, depth=d):
            hero=src.rfind('<div class="hero-actions">',0,mm.start())
            if hero>=0 and '</div>' not in src[hero:mm.start()]:
                return mm.group(1)
            return f'<a class="navsp" href="{depth}submit.html">'+_wrap("sp","Get Featured")+'</a>'+mm.group(1)
        s=re.sub(r'(<a class="btn primary" href="[^"]*submit\.html">Submit a tool</a>)',_featured_before_submit,s,count=1)
        # Footer links (scoped to <footer> so body "See also" lines don't satisfy the check, Oct 18 2026):
        # Newsletter archive right after Free tools; Popular searches + AI agents by role right after Free tools
        # (generate.html has no footer Free tools link: after Badges)
        # Paid listings on hold (Oct 18 2026, owner-approved): strip the footer 'Get featured' link + sponsorship mailto and the
        # 'sponsorships' JSON-LD contactType sitewide so no rebuild/daily routine brings them back. Hidden Featured machinery untouched.
        def _drop_featured(mm, src=s):
            start=src.rfind("<p", 0, mm.start())
            if start>=0 and "quiet-feature" in src[start:mm.start()] and "</p>" not in src[start:mm.start()]:
                return mm.group(0)
            return ""
        s=re.sub(r'(?: · )?<a [^>]*>Get featured(?: →)?</a>(?: \(<a href="mailto:[^"]*Sponsorship[^"]*">or email</a>\))?',_drop_featured,s)
        s=s.replace('"contactType": "sponsorships and submissions"','"contactType": "submissions and support"')
        fm=re.search(r'<footer\b.*?</footer>',s,re.S)
        if fm:
            fo=fm.group(0); fn=fo
            if 'submit.html">Submit a tool</a>' in fn and 'Get Featured</a>' not in fn:
                pass
            if 'https://x.com/clampdown19' not in fn: fn=re.sub(r'(<a href="https://x\.com/AgentScoutHQ"[^>]*>X @AgentScoutHQ</a>)',lambda mm:mm.group(1)+' · <a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer">@clampdown19</a>',fn,count=1)
            if 'newsletter.html">Newsletter archive</a>' not in fn: fn=re.sub(r'(<a href="[^"]*free-tools\.html">Free tools</a>)',lambda mm:mm.group(1)+f' · <a href="{d}newsletter.html">Newsletter archive</a>',fn,count=1)
            if 's/">Popular lists</a>' not in fn:
                fn,k=re.subn(r'(<a href="[^"]*free-tools\.html">Free tools</a>)(?= · <a href="[^"]*newsletter\.html">Newsletter archive)',lambda mm:mm.group(1)+f' · <a href="{d}s/">Popular lists</a> · <a href="{d}for/">AI agents by role</a>',fn,count=1)
                if not k: fn=re.sub(r'(<a href="[^"]*badges\.html">Badges for makers</a>)',lambda mm:mm.group(1)+f' · <a href="{d}s/">Popular lists</a> · <a href="{d}for/">AI agents by role</a>',fn,count=1)
            # New tools page (new.html) in every footer, right before Agent news (Oct 18 2026: it was only linked from the homepage)
            if 'new.html">New tools</a>' not in fn: fn=re.sub(r'(<a href="[^"]*news\.html">Agent news</a>)',lambda mm:f'<a href="{d}new.html">New tools</a> · '+mm.group(1),fn,count=1)
            if 'new.html">New tools</a>' not in fn: fn=re.sub(r'(<a href="[^"]*for/">AI agents by role</a>)',lambda mm:mm.group(1)+f' · <a href="{d}new.html">New tools</a>',fn,count=1)
            # Footers that lack the standard Free tools / Newsletter archive / Agent news links (generate.html) get them in the standard order
            if 'free-tools.html">Free tools</a>' not in fn: fn=re.sub(r'(<a href="[^"]*s/">Popular lists</a>)',lambda mm:f'<a href="{d}free-tools.html">Free tools</a> · '+mm.group(1),fn,count=1)
            if 'newsletter.html">Newsletter archive</a>' not in fn: fn=re.sub(r'(<a href="[^"]*for/">AI agents by role</a>)',lambda mm:mm.group(1)+f' · <a href="{d}newsletter.html">Newsletter archive</a>',fn,count=1)
            if 'news.html">Agent news</a>' not in fn: fn=re.sub(r'(<a href="[^"]*new\.html">New tools</a>)',lambda mm:mm.group(1)+f' · <a href="{d}news.html">Agent news</a>',fn,count=1)
            # News archive (news/) in every footer, right after Agent news (Oct 18 2026: archive was only linked from news.html and story pages)
            if 'news/">News archive</a>' not in fn: fn=re.sub(r'(<a href="[^"]*news\.html">Agent news</a>)',lambda mm:mm.group(1)+f' · <a href="{d}news/">News archive</a>',fn,count=1)
            # Image generator link in every footer, right after Badges (generate.html's own footer lacked it; audit Oct 18 2026)
            if 'class="footgen"' not in fn: fn=re.sub(r'(<a href="[^"]*badges\.html">Badges for makers</a>)',lambda mm:mm.group(1)+f' · <a class="footgen" href="{d}generate.html">✨ Free AI Image Generator</a>',fn,count=1)
            # AgentScout MCP server connect page in every footer, right after Free tools (Oct 23 2026, crawlable link for /mcp/connect.html)
            if 'mcp/connect.html">MCP server</a>' not in fn: fn=re.sub(r'(<a href="[^"]*free-tools\.html">Free tools</a>)',lambda mm:mm.group(1)+f' · <a href="{d}mcp/connect.html">MCP server</a>',fn,count=1)
            fn=re.sub(r'<a href="[^"]*videos/">(?:Video guides|How-To Video Guides \(8\)|Quick-Start Guides \(8\))</a>', lambda mm: f'<a href="{d}videos/">Quick-Start Guides (8)</a>', fn)
            if 'videos/">Quick-Start Guides (8)</a>' not in fn: fn=re.sub(r'(<a href="[^"]*newsletter\.html">Newsletter archive</a>)',lambda mm:mm.group(1)+f' · <a href="{d}videos/">Quick-Start Guides (8)</a>',fn,count=1)
            if not re.search(r'href="[^"]*bot-store/"', fn): fn=re.sub(r'(<a href="[^"]*videos/">Quick-Start Guides (8)</a>)',lambda mm:mm.group(1)+f' · <a href="{d}bot-store/">Bot Store</a>',fn,count=1)
            # Oct 23 2026 (Ops review): 66 footers (index, saved, quiz, generate, bot-templates/*, some best/*) listed Popular lists and
            # AI agents by role twice; keep the later (standard-position) link and drop the earlier copy
            for _lk in (r'<a href="[^"]*s/">Popular lists</a>',r'<a href="[^"]*for/">AI agents by role</a>'):
                while len(re.findall(_lk,fn))>1: fn=re.sub(r'(?: · )?'+_lk,'',fn,count=1)
            if fn!=fo: s=s[:fm.start()]+fn+s[fm.end():]
        # Bot templates (launched Oct 19 2026 PT, owner approved): red flame nav link left of Quiz, footer link before Free tools,
        # homepage strip after the makers strip (data/bt-strip.inc). Sponsor page stays untouched.
        if True:
            if 'class="navbt"' not in s.split("</nav>")[0]: s=re.sub(r'(<div class="links">.*?)(<a href="[^"]*quiz\.html">Quiz</a>)',lambda mm:mm.group(1)+f'<a class="navbt" href="{d}bot-templates/">AI bot templates</a>'+mm.group(2),s,count=1,flags=re.S)
            # Leaderboard (Oct 21 2026, owner-approved): one nav link right before Bot templates
            if 'class="navlb"' not in s.split("</nav>")[0]: s=re.sub(r'(<div class="links">.*?)(<a href="[^"]*quiz\.html">Quiz</a>)',lambda mm:mm.group(1)+f'<a class="navlb" href="{d}leaderboard/">Leaderboard</a>'+mm.group(2),s,count=1,flags=re.S)  # anchored on Quiz (Oct 23 2026: Bot templates moved into the pill group)
                        # Removed Oct 23 2026 (owner): one search only, on the homepage; strip the old menu link
            s=re.sub(r'<a class="navsf" href="[^"]*">Search &amp; filters</a>','',s)
            fm2=re.search(r'<footer\b.*?</footer>',s,re.S)
            if fm2 and 'class="navbt"' not in fm2.group(0):
                fn2=re.sub(r'(<a href="[^"]*free-tools\.html">Free tools</a>)',lambda mm:f'<a class="navbt" href="{d}bot-templates/">AI bot templates</a> · '+mm.group(1),fm2.group(0),count=1)
                s=s[:fm2.start()]+fn2+s[fm2.end():]
            if f.startswith("tools/") and os.path.exists("data/bt-links.json"):  # related Bot templates on matching tool pages (SEO pass Oct 19 2026)
                s=re.sub(r'<p class="btrel".*?</p>','',s,flags=re.S)
                L=__import__("json").load(open("data/bt-links.json")).get(os.path.basename(f)[:-5])
                if L: s=re.sub(r'(\n\s*</div>\s*<aside class="panel">)',lambda mm:'<p class="btrel" style="margin:0 0 28px;font-size:14px">Bot templates: '+", ".join(f'<a href="../bot-templates/{a}.html">{e(n)}</a> ({e(pl)})' for a,n,pl in L)+' · <a href="../bot-templates/">All Bot templates</a></p>'+mm.group(1),s,count=1)
            if f=="index.html" and os.path.exists("data/bt-strip.inc"):
                s=re.sub(r'<section id="bt-strip".*?</section>','',s,flags=re.S)
                s=s.replace("<!--MAKERS-END-->","<!--MAKERS-END-->"+open("data/bt-strip.inc").read(),1)
                # live template count from the built list page (Oct 21 2026: was hardcoded "See all 32")
                if os.path.exists("bot-templates/index.html"):
                    _n=__import__("build_bot_templates").live_bot_template_count()
                    if _n: s=re.sub(r'(<a href="bot-templates/">See all )\d+( →</a>)',lambda mm:mm.group(1)+str(_n)+mm.group(2),s,count=1)
        # Free-tools hub in the main nav, once, directly after Image Gen.
        # The whole <nav> is the guard. .*?</div> on .links stops inside .navscroll-text and
        # used to miss the pill in .navscroll-pills, so the 7 AM build inserted a second one.
        _navm=re.search(r'<nav\b[^>]*>.*?</nav>',s,re.S)
        if not (_navm and re.search(r'href="[^"]*free-tools\.html"', _navm.group(0))): s=re.sub(r'(<a class="navgen" href="[^"]*generate\.html">[^<]*</a>)(?!<a href="[^"]*free-tools\.html")',lambda mm:mm.group(1)+f'<a href="{d}free-tools.html">Free tools</a>',s,count=1)
        # MCP server connect page in the main nav, right after Free tools (Oct 23 2026, owner asked; SEO advised one short link)
        s=re.sub(r'<a class="navmcp" href="[^"]*">.*?</a>','',s)  # rebuild in place so markup updates apply
        if True: s=re.sub(r'(<div class="links">.*?<a href="[^"]*free-tools\.html">Free tools</a>)',lambda mm:mm.group(1)+f'<a class="navmcp" href="{d}mcp/connect.html"><span class="mcppill"><svg class="mcpico" aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="14" height="14"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5"/></svg>MCP</span></a>',s,count=1,flags=re.S)
        s=s.replace("form-action 'self'\"","form-action 'self' https://agentscout.beehiiv.com\"")
        # Phase 2 pages keep at most the header store link. No package wall.
        _phase2 = f.startswith(("tools/","categories/","mcp/")) or f == "s/best-mcp-servers.html"
        if _phase2:
            s=re.sub(r'<aside class="ai-ref-cta"[^>]*>.*?</aside>','',s,count=1,flags=re.S)
        elif 'class="ai-ref-cta"' in s:
            # Refresh the CTA and move it out of <main> (Nov 18 2026, indexing content).
            s=_cta_after_main(s,d)
        elif (f.startswith(("best/","compare/","tasks/","s/","for/","free-tools/","videos/","bot-store/")) or f in ("free-tools.html","new.html")) and "<main" in s and 'http-equiv="refresh"' not in s[:4000]:
            # List pages get the CTA after </main>, not before the disclose line inside <main>.
            s=s.replace("</main>","</main>\n"+ai_ref_cta_html(d),1)
        s=re.sub(r'<section id="nlblock".*?</section>',lambda mm:NL,s,count=1,flags=re.S)  # refresh older signup markup in place
        if 'id="nlblock"' not in s and "<footer" in s: s=s.replace("<footer",NL+"<footer",1)
        if f.startswith("tools/"):
            x=bys.get(os.path.basename(f)[:-5]); s=re.sub(r'<p class="goodfor".*?</p>','',s)
            ts=tasks_for(x,m) if x else []
            # anchor = end of the action row, with or without the Share button (build_share) inside it
            if x and x.get("good_for"): s=re.sub(r'(style="display:contents"></span>(?:<span class="sharewrap">.*?</span></span>)?</div>)',lambda mm:mm.group(1)+'<p class="goodfor" style="margin:-12px 0 24px;font-size:14px;color:var(--muted)">Good for: '+e(x["good_for"])+'</p>',s,count=1,flags=re.S); ts=[]  # hand-written line (tools.json good_for) replaces the auto task links
            if ts: s=re.sub(r'(style="display:contents"></span>(?:<span class="sharewrap">.*?</span></span>)?</div>)',lambda mm:mm.group(1)+'<p class="goodfor" style="margin:-12px 0 24px;font-size:14px;color:var(--muted)">Good for: '+", ".join(f'<a href="../tasks/{T[0]}.html">{e(T[1])}</a>' for T in ts[:8])+'</p>',s,count=1,flags=re.S)
        # Privacy pages + choices in every footer
        s=s.replace('<p><a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a> · ©',f'<p><a href="{d}about.html">About</a> · <a href="{d}privacy.html">Privacy</a> · <a href="{d}privacy.html#privacy-choices" data-consent-open>Privacy choices</a> · <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a> · ©')
        # app.js, consent.js, track.js (and share.js on bot-templates) when a page was built without them.
        # consent.js stays immediately before track.js so analytics wait for the visitor's choice.
        s=ensure_shared_scripts(f, s, d)
        s=as_boot.guard(s)
        s=__import__("build_share").apply(f,s,d,ASSET_V)  # Share button + counter (Oct 18 2026)
        s=__import__("ga4").apply(s,f)  # Google Analytics 4 tag + CSP hosts, consent-aware (ga4.py, Oct 19 2026)
        PC='<link rel="preconnect" href="https://api.agentscouthq.com" crossorigin>'
        s=s.replace('<link rel="preconnect" href="https://agentscout-image.agentscouthq.workers.dev" crossorigin>',PC)  # share counter host (Lighthouse preconnect, Oct 19 2026)
        if PC not in s and "share.js" in s and "</head>" in s: s=s.replace("</head>",PC+"</head>",1)
        # Oct 23 2026 (owner): pull AI bot templates off the text row onto Image Gen before the pill cluster.
        # Full .links block: .*?</div> stops at .navscroll-text and never sees the pill row.
        if True:
            _loc=_links_bounds(s)
            if _loc:
                _a,_b=_loc
                _L=s[_a:_b]; _bt=re.search(r'<a class="navbt" href="[^"]*">[^<]*</a>',_L)
                if _bt:
                    _L2=_L.replace(_bt.group(0),'',1)
                    _L2,_k=re.subn(r'(<a class="navgen" href="[^"]*">[^<]*</a>)',lambda mm:mm.group(1)+_bt.group(0),_L2,count=1)
                    if _k: s=s[:_a]+_L2+s[_b:]
        if True: s=_pill(s)  # Oct 23 2026 (owner): neon pills for Free tools / Image Gen / AI bot templates; sponsor page untouched
        if True:  # one of each header pill: Bot Store, Image Gen, Free tools, MCP, AI bot templates, Get Featured
            s=_cluster_nav(s, d)
            s=_cluster_foot(s, d)
        _full_same = '["https://x.com/clampdown19", "https://x.com/AgentScoutHQ", "https://agentscout.beehiiv.com/", "https://github.com/Clampdown-web/agentscout"]'
        s=s.replace('"sameAs": ["https://x.com/AgentScoutHQ"]', '"sameAs": ' + _full_same)
        s=s.replace('"sameAs":["https://x.com/AgentScoutHQ"]', '"sameAs": ' + _full_same)
        s=s.replace('"sameAs": ["https://x.com/AgentScoutHQ", "https://x.com/clampdown19"]', '"sameAs": ' + _full_same)
        s=s.replace('"sameAs":["https://x.com/AgentScoutHQ","https://x.com/clampdown19"]', '"sameAs": ' + _full_same)
        if f=="index.html":
            import build_sponsor as _bsp
            _m=_bsp.load_metrics(t)
            _hms=('<!--SPONSOR-CTA-START--><section class="wrap hm-sponsor" aria-labelledby="hm-sp-h"><div class="hms-card">'
                  f'<div class="hms-top"><div class="hms-copy">'+_wrap("sp",f'For AI Makers &amp; Founders · {__import__("build_counts").exact_tools_label(_m["tools_count"])} &amp; {__import__("build_counts").exact_mcp_label(_m["mcp_servers_count"])}')+
                  '<h2 id="hm-sp-h">Building an AI Agent or MCP Server? Get Featured on AgentScout</h2>'
                  f'<p class="hms-sub">Put your tool in front of <b data-live-pv30>{_m["pageviews_30d"]:,}+</b> monthly pageviews (<b data-live-pv7>{_m["weekly_page_views"]:,}+</b>/wk) of builders, developers, and AI buyers actively comparing agent tools. Choose a same-day <b>$15 Fast-Track Launch Boost</b>, a <b>$49 30-Day Category Pin + Sponsored SEO/AEO Placement</b>, a <b>$59/month Homepage Side Spot + Fast-Track (2 spots)</b>, or our exclusive <b>$99 1-Week Sitewide Sponsor</b> across <a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer"><b>@clampdown19</b></a> (<span data-live-x-followers>{_m["x_combined_followers"]:,}</span> combined reach) &amp; <a href="https://x.com/AgentScoutHQ" target="_blank" rel="noopener noreferrer"><b>@AgentScoutHQ</b></a>.</p></div>'
                  '<div class="hms-ctas"><a class="btn primary pkg-cta-free hms-btn-free" href="submit.html#free-form">Submit Free ($0)</a>'
                  '<a class="btn primary pkg-cta-fast" href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer">Fast-Track Boost — $15 →</a>'
                  '<a class="btn primary pkg-cta-pop hms-btn-main" href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer">30-Day Category Pin — $49 ★ →</a>'
                  '<a class="btn primary pkg-cta-vip" href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer">Sitewide Sponsor — $99 (1 week) →</a>'
                  '<a class="btn hms-btn-alt" href="submit.html">Compare All 6 Tiers ($0 / $15 / $39/mo / $49 / $59/mo / $99)</a></div></div>'
                  '<div class="hms-tiers">'
                  '<a class="hms-tier hms-tier-free" href="submit.html#free-form"><span class="hmst-top"><span class="hmst-price">$0 <small>forever</small></span>'+_wrap("ft","✓ 100% Free Forever")+'</span><span class="hmst-name">Free Community Listing</span><span class="hmst-desc">✓ 30-day review · Permanent /tools/&lt;slug&gt;.html page + SoftwareApplication schema · Listed in llms.txt &amp; MCP server</span></a>'
                  '<a class="hms-tier hms-tier-fast" href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer"><span class="hmst-top"><span class="hmst-price">$15 <small>one-time</small></span>'+_wrap("fast","⚡ Fast-Track · $15")+'</span><span class="hmst-name">Fast-Track + 7-Day Launch Boost</span><span class="hmst-desc">⚡ Same-day priority review · 7-day pin on /new.html + category New &amp; Featured row · Full FAQ Page + pros/cons · Launch post on @AgentScoutHQ and @clampdown19 · Submitted to Google via sitemap the same day, and pinged to Bing and IndexNow.</span></a>'
                  '<a class="hms-tier hms-tier-pop" href="https://buy.stripe.com/bJefZi4KT6lp9l3dPRe7m00" target="_blank" rel="noopener noreferrer"><span class="hmst-top"><span class="hmst-price">$49 <small>one-time</small></span>'+_wrap("mcp","★ Most Popular · $49")+f'</span><span class="hmst-name">30-Day Category Pin + Sponsored SEO/AEO</span><span class="hmst-desc">★ Full 30-day top category pin (4x+ longer for $34 more) · Labeled Sponsored /best/ and /compare/ spot · Labeled sponsored AI feed and MCP entry · @clampdown19 &amp; @AgentScoutHQ spotlight (<span data-live-x-followers>{_m["x_combined_followers"]:,}</span> combined reach)</span></a>'
                  f'<a class="hms-tier hms-tier-vip" href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer"><span class="hmst-top"><span class="hmst-price">$99 <small>one-time · 7 days</small></span>'+_wrap("bolt","🔥 1 Slot · 7 Days · $99 one-time")+f'</span><span class="hmst-name">1-Week Sitewide Sponsor + Newsletter Top Slot</span><span class="hmst-desc">🔥 Everything in $49 + 7 days in the exclusive sitewide top sponsor bar across <span data-live-pages>{__import__("build_counts").exact_pages(_m["indexed_pages_count"]):,}</span> pages, one Sponsored card between the homepage hero and New today, &amp; Wednesday newsletter top slot</span></a>'
                  '</div></div></section><!--SPONSOR-CTA-END-->')
            # Package boxes stay off the homepage. Get featured remains one header link.
            s=re.sub(r'<!--SPONSOR-CTA-START-->.*?<!--SPONSOR-CTA-END-->','',s,flags=re.S)
            _makers=('<!--MAKERS-START--><section id="makers" class="wrap" style="padding-top:16px;padding-bottom:8px">'
                     '<div class="panel" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px;border-color:var(--accent)">'
                     '<div style="flex:1 1 380px;min-width:0">'
                     f'<h2 style="font-size:18px;margin:0 0 6px">Built an AI agent or MCP server? Launch on AgentScout</h2>'
                     f'<p class="muted" style="margin:0;font-size:14px;line-height:1.5">List your tool alongside <b>{__import__("build_counts").exact_tools_label(_m["tools_count"])}</b> across <b data-live-pages>{__import__("build_counts").exact_pages(_m["indexed_pages_count"]):,}</b> sitemap pages: <b>$0 Free Community Listing</b>, <b>$15 Fast-Track + 7-Day Launch Boost</b>, <b>$49 30-Day Category Pin + Permanent <code style="font-size:12px">/best/</code> &amp; <code style="font-size:12px">/compare/</code> Placement</b>, or <b>$99 1-Week Exclusive Sitewide Sponsor</b>.</p>'
                     '</div>'
                     '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center">'
                     '<a class="btn primary pkg-cta-free" href="submit.html#free-form">Submit Free ($0)</a>'
                     '<a class="btn primary pkg-cta-fast" href="https://buy.stripe.com/3cIaEY6T15hlfJr135e7m0e" target="_blank" rel="noopener noreferrer">Fast-Track ($15) →</a>'
                     ''
                     '<a class="btn primary pkg-cta-vip" href="https://buy.stripe.com/6oU4gA2CL9xB2WFcLNe7m01" target="_blank" rel="noopener noreferrer">Homepage and newsletter sponsorship →</a>'
                     '<a class="btn" href="badges.html">Free README badge</a>'
                     '</div></div></section><!--MAKERS-END-->')
            s=re.sub(r'<!--MAKERS-START-->.*?Launch on AgentScout.*?</section><!--MAKERS-END-->','<!--MAKERS-START--><!--MAKERS-END-->',s,count=1,flags=re.S)
            s=re.sub(r'<script data-live-metrics>.*?</script>','',s,flags=re.S)
            s=s.replace('</body>',_bsp.live_metrics_script("", catalog=False)+'</body>',1)
        s=_unpark_chrome(s, chrome)
        s=ensure_refund_footer(s)
        s=ensure_terms_footer(s)
        s=_once_submit_menu(s)
        s=_restore_redirect_chrome(s, held)
        if f=="index.html":
            s=place_home_services(s)
            s=ensure_home_nav_script(s)
        s=stamp(s)
        s=burst_link_piles(s)
        # Indexing hygiene (Nov 18 2026, A4): no internal href may end in index.html.
        # Catches stale body crumbs on pages the builders never rewrite (kept
        # alternatives pages, bot templates) and data-driven links. Segment-aware
        # (tools/pageindex.html is a tool page) and leaves absolute URLs alone.
        s=__import__("build_extras").canonical_hrefs(s)
        if f=="index.html":
            s=ensure_start_here(s, "home")
        elif f=="mcp/index.html":
            s=ensure_start_here(s, "mcp")
        elif f=="best/index.html":
            s=ensure_start_here(s, "best")
        if s!=o: open(f,"w").write(s)
    import build_lovable; build_lovable.run()

# ---- About + Privacy pages (relative links; canonical from B, so a domain switch only changes B) ----
def _featured_href():
    m=re.search(r'<a href="(https://github\.com/Clampdown-web/agentscout/issues/new\?title=Featured[^"]*)">Get featured</a>',open("data/detail.tpl").read())
    return m.group(1) if m else "mailto:support@agentscouthq.com?subject=Sponsorship%20%2F%20featured%20listing"
H2='style="font-size:19px;margin:32px 0 8px"'
def _page(fn,crumb,title,desc,h1,lede,inner,ld_type="WebPage"):
    canon=B+fn
    _alt=["Agent Scout","AgentScoutHQ","agentscouthq.com","com.agentscouthq/directory"]
    _same=["https://x.com/clampdown19","https://x.com/AgentScoutHQ","https://agentscout.beehiiv.com/","https://github.com/Clampdown-web/agentscout","https://registry.modelcontextprotocol.io/v0/servers?search=com.agentscouthq/directory","https://glama.ai/mcp/connectors/com.agentscouthq/directory","https://mcpservers.org/servers/agentscouthq-com-mcp-connect-html","https://sourceweft.com/mcp/com.agentscouthq%2Fdirectory","https://protogrid.dev/servers/com.agentscouthq/directory","https://mcpcollection.com/server/agentscout-mcp"]
    body=(f'<div class="crumb"><a href="./">AgentScout</a> / {e(crumb)}</div><section class="calm prose">'
          f'<h1 style="text-align:left">{e(h1)}</h1><p class="lede" style="margin-left:0;text-align:left">{lede}</p>{inner}</section>')
    ld={"@context":"https://schema.org","@graph":[{"@type":ld_type,"name":title,"description":desc,"url":canon,"isPartOf":{"@type":"WebSite","name":"AgentScout","alternateName":_alt,"url":B,"sameAs":_same},**({"mainEntity":{"@type":"Organization","name":"AgentScout","alternateName":_alt,"url":B,"identifier":"com.agentscouthq/directory","sameAs":_same}} if ld_type=="AboutPage" else {})},
        {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"AgentScout","item":B},{"@type":"ListItem","position":2,"name":crumb,"item":canon}]}]}
    open(fn,"w").write(shell("",title,desc,canon,body,ld)); return canon
def about_page(t):
    import build_counts
    _c=build_counts.require(t); n=_c["tools"]; nc=_c["categories"]
    inner=(f'<p>AgentScout (agentscouthq.com) is not affiliated with other projects named AgentScout.</p><h2 {H2}>What AgentScout is</h2><p>AgentScout is a curated directory of <b>{n:,} AI agents and agent tools</b> in {nc} categories: coding agents, browser and computer use, agent frameworks, MCP servers, voice agents, research, evals, games, crypto and more. Every tool has its own page with a short description we write ourselves, pricing as the maker states it, links and alternatives. It\'s for builders who want parts to build with and for anyone looking for a ready-to-use agent. Browse the <a href="./#directory">directory</a>, <a href="categories/">categories</a> or <a href="tasks/">tasks</a>, or take the <a href="quiz.html">Agent Finder quiz</a>.</p><p><b>Entity note:</b> AgentScout (also searched as Agent Scout or AgentScoutHQ) is the independent AI agent and MCP server directory at <a href="https://agentscouthq.com">https://agentscouthq.com</a>, published in the official MCP Registry as <code>com.agentscouthq/directory</code> with SSE endpoint <code>https://mcp.agentscouthq.com/mcp</code> and Streamable HTTP endpoint <code>https://mcp.agentscouthq.com/mcp</code> (free, read-only, no API key required; unrelated to the paid x402 npm package). Machine-readable catalogs: <a href="llms.txt">llms.txt</a>, <a href="llms-full.txt">llms-full.txt</a>, and <a href="api/tools.json">api/tools.json</a>.</p>'
      f'<h2 {H2}>How tools are picked</h2><p>New tools are found every day. Our main sources are:</p><ul>'
      '<li><b>GitHub</b>: agent-related topics such as ai-agents, agent-framework, mcp-server, coding-agent and browser-agent.</li>'
      '<li><b>The official MCP registry</b>, keeping well-known publishers and popular repositories.</li>'
      '<li><b>Product Hunt</b> and <b>Hugging Face</b>, for launched products and Spaces.</li>'
      '<li><b>The wider web</b>: Hacker News Show HN launches, news, web searches and community lists.</li>'
      '<li><b>Your submissions</b> through the <a href="submit.html">submit form</a>.</li></ul>'
      '<p>We use other directories and lists only to find names. We never copy their descriptions, screenshots or ratings.</p>'
      '<p>A tool gets in when:</p><ul><li>It\'s clearly about agents: frameworks, coding agents, browser or computer use, MCP servers and gateways, agent memory, sandboxes, evals and observability, voice agents, and business or personal agents.</li>'
      '<li>Open-source projects have at least 500 GitHub stars, were updated in the last six months and aren\'t archived.</li>'
      '<li>The official website works and the tool has a real logo, not a generic placeholder.</li>'
      '<li>It isn\'t already listed under another name, domain or repository.</li></ul>'
      '<p>We leave out tutorials, courses, awesome lists, prompt collections, CAPTCHA solvers and anti-bot tools, trading bots, and general infrastructure with no agent angle. Each description is one sentence written by us after reading the official site or README, and pricing is labeled the way the maker states it.</p>'
      f'<h2 {H2}>How tools are checked</h2><p>The site is rebuilt every day. When a tool is added we confirm that the repository exists and isn\'t archived, that the website loads, and that the logo is real. After that, listings are re-checked: official links, logos and GitHub details such as stars. Every tool page shows the date its link was last checked, and the homepage shows when links were last checked across the directory. If something looks wrong, <a href="mailto:support@agentscouthq.com?subject=Listing%20correction">tell us</a>.</p>'
      f'<h2 {H2}>Submit a tool &amp; Launch Packages ($0 / $15 / $39/mo / $49 / $59/mo / $99)</h2><p>Community listing is <b>$0 free forever</b> (30-day review) via our <a href="submit.html#free-form">submit form</a>. We review every submission, check the links, and write the listing ourselves, so you don\'t need marketing copy. Makers who want same-day priority review or featured placement can choose from our optional <a href="submit.html">launch packages</a>: <b>$15 Fast-Track + 7-Day Launch Boost</b>, <b>$39/month Sponsor Rail + Fast-Track</b>, <b>$49 30-Day Category Pin + labeled Sponsored <code>/best/</code> &amp; <code>/compare/</code> spot</b>, <b>$59/month Homepage Side Spot + Fast-Track (2 spots)</b>, or <b>$99 1-Week Sitewide Sponsor + Newsletter Top Slot</b>. Refunds for a fast-track listing, a sponsorship, or a Bot Store download are on the <a href="refunds.html">refund policy</a>. Once you\'re listed you can also add a <a href="badges.html">free AgentScout badge</a>.</p>'
      f'<h2 {H2}>Newsletter</h2><p>One short email a week with new tools, launches and what\'s worth trying. Free, unsubscribe anytime. <a href="https://agentscout.beehiiv.com/" data-nl>Subscribe to the newsletter</a>. You can also follow daily <a href="news.html">agent news</a> on the site.</p>'
      f'<h2 {H2}>The app</h2><p>An AgentScout app for phones and tablets is in testing. It uses the same live directory as this site, with search, saved tools, the quiz, comparisons and the newsletter. It isn\'t in the App Store or Google Play yet; we\'ll announce it here and on X when it is.</p>'
      f'<h2 {H2}>Contact</h2><p>Email <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a> or find us on X at <a href="https://x.com/AgentScoutHQ" target="_blank" rel="noopener noreferrer">@AgentScoutHQ</a> and <a href="https://x.com/clampdown19" target="_blank" rel="noopener noreferrer">@clampdown19</a>. See our <a href="privacy.html">privacy policy</a> for how we handle data.</p>')
    return _page("about.html","About","About AgentScout: how AI agent tools are picked and checked",
        f"AgentScout is a curated directory of {n:,} AI agents and tools. How we find tools, what gets in, how listings are checked daily, and how to submit a tool.",
        "About AgentScout",f"A curated, link-checked directory of {n:,} AI agents and agent tools, updated daily. Founder-run, mostly automated with AI agents.",inner,"AboutPage")
def privacy_page(t):
    li=lambda *xs:"<ul>"+"".join(f"<li>{x}</li>" for x in xs)+"</ul>"
    inner=('<p><b>Effective date:</b> October 23, 2026</p>'
      '<p>This page explains, in plain words, what the AgentScout website and app collect and why. It describes what our code actually does. It isn\'t legal advice, and we don\'t claim certification under any particular privacy law.</p>'
      f'<h2 {H2}>The short version</h2>'+li('No accounts needed. Sponsored spots are always labeled, and we may show ads in the future. We don\'t sell your data.','Our own code sets no cookies. If you allow analytics, Google Analytics sets its own cookies (see below).','Our own analytics are anonymous counts (for example "the Cursor page was viewed 40 times today"). They contain no names, emails or device IDs.','Where privacy law requires opt-in, analytics and the newsletter form stay off until you allow them. You can change your mind anytime under <a href="#privacy-choices" data-consent-open>Privacy choices</a>.','Things you save, like favorites and your theme, stay on your device.')+
      f'<h2 id="privacy-choices" {H2}>Your privacy choices</h2><p>We sort what the site and app use into three groups:</p>'+li('<b>Necessary</b> (always on): saved tools, upvotes, light or dark theme and the image generator cooldown. These stay on your device and are never sent to us.','<b>Analytics</b>: the anonymous counts and Google Analytics usage stats described below.','<b>Embedded content</b>: the newsletter sign-up, which is run by Beehiiv and may set Beehiiv\'s own cookies.')+
      '<p>When you first visit, the site asks our server which country (and, in the US, which state) your connection comes from. Cloudflare provides this from your connection; we don\'t store it. If you\'re in the EU or EEA, the UK, Switzerland, Brazil, or a US state with a consumer privacy law (such as California), or if the location can\'t be determined, you\'ll see a banner with <b>Accept all</b>, <b>Reject all</b> and <b>Customize</b>. Nothing in Analytics or Embedded content runs until you choose. If you turn off embedded content, you\'ll see a "Load newsletter form" button in place of the sign-up form.</p>'
      '<p>Everywhere else, you\'ll see a small notice. Anonymous analytics are on by default, and you can opt out with one tap.</p>'
      '<p>Your choice is saved on your device (in your browser\'s local storage on the site, and in the app\'s local storage in the app), so we don\'t ask again. To change it, use <a href="#privacy-choices" data-consent-open>Privacy choices</a> in the footer of any page or on the app\'s About screen. Clearing your browser data resets it.</p>'
      '<p><button type="button" class="btn primary" data-consent-open>Open privacy choices</button></p>'
      f'<h2 {H2}>Anonymous analytics (website and app)</h2><p>To see which pages and tools are useful, the site and app send small event counts to our server, which runs on Cloudflare Workers. The events are: page views, app opens, searches, tool clicks, outbound link clicks (tool page and link type only), button clicks (like submit, quiz, newsletter, compare, generate), quiz completed (the goal you picked), favorites added, tool submitted and image generated.</p>'
      +li('Each event is stored without any visitor ID, cookie or IP address, so events can\'t be linked to each other or to you. We only look at them as totals, for example per day, page, tool or button.','On the website, page views also note the name of the site that linked you here, for example google.com or x.com (only the site name, never the full link), and which of our addresses you visited (agentscouthq.com or the older GitHub address). If you typed the address yourself, it\'s counted as direct.','Search terms are stored as typed text (lowercased, up to 60 characters), so we can count popular searches and see recent ones. Please don\'t type personal information into search.','No cookies and no device or user ID are sent. On the website, a note in your browser\'s session storage makes sure a page is counted once per tab; it\'s deleted when you close the tab.','Your IP address is not stored for analytics. To prevent abuse, the server makes a one-way scrambled code from your IP address, the date and a secret, and counts requests under that code for a short time (at most about 2 hours).','Analytics data is deleted automatically after about 3 to 4 months.')+
      f'<h2 id="google-analytics" {H2}>Google Analytics</h2><p>The website also uses Google Analytics to see anonymous usage stats, such as how many people visit, which pages they read and which sites sent them. It only runs if analytics are allowed under <a href="#privacy-choices" data-consent-open>Privacy choices</a>, and it sets Google Analytics cookies when it does. We turned off Google signals and ad personalization, so we don\'t use it to track you for ads, and we don\'t sell your data. Google Analytics doesn\'t log or store IP addresses. Besides Google Analytics, we keep our own anonymous counter on Cloudflare, described above. You can also block Google Analytics on every site with <a href="https://tools.google.com/dlpage/gaoptout" target="_blank" rel="noopener noreferrer">Google\'s opt-out browser add-on</a>.</p>'
      f'<h2 {H2}>The MCP server</h2><p>Our <a href="mcp/connect.html">MCP server</a> lets AI apps like Claude, Cursor or ChatGPT look up tools in AgentScout. It keeps an anonymous usage counter so we can see which of its tools are useful. For each request it counts only the day, which of its tools was used, the type of app (for example Claude or Cursor, never the full app details) and whether it was a public request or one of our own tests. It doesn\'t store IP addresses, what you searched for or any other text you send. To keep the server fair, it limits requests per IP address for about a minute, in memory only, and never saves the address.</p>'
      f'<h2 {H2}>The submit form</h2><p>When you submit a tool, we store what you enter: tool name, website, GitHub link, category, pricing, description, your email address (required, so we can contact you about the submission) and, if you give it, your X handle. We use these to review the submission and to contact you about it. We don\'t store your IP address or browser details with a submission. Submissions are kept for 90 days in Cloudflare\'s storage and then deleted automatically. To limit submissions to 5 per hour, the server keeps a count under a one-way scrambled code made from your IP address, the hour and a secret; it expires after about an hour. If you choose "send it by email instead", the message goes through your own email app to our inbox.</p>'
      f'<h2 {H2}>The image generator</h2><p>Your prompt is sent to our server and on to Cloudflare Workers AI, which creates the image. We don\'t save prompts or images. To keep the free generator fair, a counter tied to your IP address limits use to 5 images per hour and expires after about 2 hours. Your browser or app also remembers when you last generated an image, so it can show a short cooldown.</p>'
      f'<h2 id="reviews" {H2}>Ratings and reviews</h2><p>Each tool page lets you leave a 1 to 5 star rating and, if you like, a short review and a name. We store the stars, the review text, the name you give (optional), the time, and a random visitor ID that your browser creates when you first rate (kept in local storage, used only so each visitor rates a tool once). To stop abuse we also store a salted one-way hash of your IP address, not the address itself; it can\'t be turned back into your IP. Star ratings count right away. Written reviews are read by us first and appear only if approved; rejected reviews are deleted together with their rating. Approved reviews and names are public on the tool page and in our API, so please don\'t include personal details. Reviews come from site visitors and aren\'t verified. To have a rating or review removed, email <a href="mailto:support@agentscouthq.com?subject=Review%20removal">support@agentscouthq.com</a> with the tool name.</p>'
      f'<h2 {H2}>Saved tools and settings</h2><p>Favorites, upvotes and your theme are kept in your browser\'s local storage. They aren\'t sent to us. Clearing your browser data removes them. The homepage remembers your last visit time in your browser\'s local storage (no cookie) to mark new tools. Questions typed in the Ask AgentScout box are sent to our server to generate an answer. They aren\'t linked to an account, and they aren\'t sold.</p>'
      f'<h2 {H2}>Newsletter</h2><p>The newsletter is run by Beehiiv. When you subscribe, your email address goes to Beehiiv, not to our server, and Beehiiv\'s privacy policy applies. Beehiiv may set its own cookies. The sign-up form only appears if embedded content is allowed. You can unsubscribe from any issue.</p>'
      f'<h2 {H2}>The AgentScout app</h2><p>The app follows the same rules. It asks for your choice on first launch (a full choice screen in the regions listed above, a small notice elsewhere), and you can change it under Privacy choices on the About screen. It keeps these on your device only:</p>'+li('A random install code, created only if analytics are allowed. It\'s used only to tell whether this is the app\'s first open, and it\'s never sent to us. Turning analytics off deletes it.','Your privacy choice, saved tools, theme, a cached copy of the tool list and the image generator cooldown.')+
      '<p>With analytics allowed, it sends the same anonymous events as the website. The submit form and image generator work exactly as described above. The newsletter sign-up loads Beehiiv\'s page inside the app, and only if embedded content is allowed.</p>'
      f'<h2 {H2}>Hosting and other services</h2>'+li('The website is hosted on <b>GitHub Pages</b>. GitHub may log technical data such as IP addresses when it delivers pages; see GitHub\'s privacy statement.','Our server runs on <b>Cloudflare</b> (Workers, Workers AI and storage). Cloudflare handles requests, including your IP address, to deliver them; see Cloudflare\'s privacy policy.','Website fonts load from <b>Google Fonts</b>, so Google receives your IP address when a page loads.','Links to tools take you to other websites, which have their own policies.')+
      f'<h2 {H2}>Your rights and questions</h2><p>To ask about your data, or to have a submission deleted before it expires, email <a href="mailto:support@agentscouthq.com?subject=Privacy%20question">support@agentscouthq.com</a>. Our own analytics can\'t be linked back to you, so there\'s nothing personal there to look up or delete. Google Analytics only shows us combined, anonymous reports. AgentScout isn\'t aimed at children.</p>'
      f'<h2 {H2}>Payments and refunds</h2><p>Paid listings, sponsorships, and Bot Store downloads are covered by our <a href="refunds.html">refund policy</a>. To ask for a refund, email <a href="mailto:support@agentscouthq.com?subject=Refund%20request">support@agentscouthq.com</a>. We don\'t store card numbers. Stripe or X Money handles the payment.</p>'
      f'<h2 {H2}>Changes</h2><p>If what we collect changes, we\'ll update this page and the effective date at the top. See also <a href="about.html">About AgentScout</a> and the <a href="refunds.html">refund policy</a>.</p>')
    return _page("privacy.html","Privacy","Privacy policy · AgentScout","How AgentScout handles data: anonymous analytics (consent where required), no cookies of our own, the submit form, image generator, newsletter and your choices.",
        "Privacy policy","What the AgentScout website and app collect, why, and how to change your choices.",inner)
def _report_prices():
    return json.loads(open("data/mcp_test_report.json", encoding="utf-8").read())
def _report_refunds_html(h):
    doc = _report_prices()
    parts = []
    for product in doc["products"]:
        parts.append(f'{product["name"]} is ${product["price"]}')
    offered = ". ".join(parts) + "."
    return (
      f'<h2 {h}>MCP server test reports and AI visibility checks</h2>'
      f'<p>{offered}</p>'
      '<ul>'
      '<li>You get a full refund if you ask before testing starts.</li>'
      '<li>You get a full refund if we cannot run the test at all, for example when the MCP server or site cannot be reached and you cannot fix access.</li>'
      '<li>Once a report is delivered, there is no refund. You get one free retest or fix check of the same server or site within 30 days.</li>'
      '</ul>'
      '<p>Email <a href="mailto:support@agentscouthq.com?subject=Report%20refund">support@agentscouthq.com</a>. The offers are on the <a href="mcp-test-report.html">MCP server test report</a> page and the <a href="ai-visibility-check.html">AI visibility check</a> page.</p>'
    )
def refunds_inner():
    h=H2
    return (
      '<p><b>Effective date:</b> November 11, 2026</p>'
      '<p>This page is the refund policy for payments you make to AgentScout. It is written in plain words. It is not legal advice. Card payments are taken by Stripe. You can also pay the same products with X Money to @clampdown19. The same rules apply either way.</p>'
      f'<h2 {h}>The short version</h2><ul>'
      '<li>The $15 Fast-Track + 7-Day Launch Boost is fully refunded if we decline the tool, or if it is not listed within 2 days of payment. Once the listing is live, that fee is not refunded.</li>'
      '<li>A $49 30-Day Category Pin or a $99/week Featured Sponsor is fully refunded if you cancel before the slot starts. After it starts, the refund is prorated for the time left, or there is no refund if the placement has already run.</li>'
      '<li>Bot Store packs are downloads. There is no refund after you download a pack, unless the pack is broken or not as described and you report that within 7 days.</li>'
      '<li>Directory submissions bought before this change follow the sponsorship refund. If you paid for those submissions on their own before this change, you get a full refund if you ask before we start. After we start, the refund is prorated, or there is no refund once the work is delivered.</li><li><b>$39/month recurring Sponsor Rail Slots</b> (T1–T3 top rail, B1–B3 bottom rail) and $59/month recurring Homepage Side Spots (S1–S2) follow a different rule: you can cancel anytime before your next renewal through the Stripe Customer Portal or by emailing <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a>, and your slot stays live through the end of your current paid billing period. Once a billing cycle starts and your slot goes live, there are no partial-month or prorated refunds. You get a 100% full refund only if the AgentScout Team declines your submission during pre-launch policy review before your slot goes live, or if a technical outage on AgentScout prevents us from delivering your slot as promised. See the <a href="ad-policy.html">Sponsor Rail Ad Policy</a>. The Sponsor Rail Ad Policy also applies to Side Spots.</li>'
      '<li>An MCP server test report, an AI visibility check, or the bundle of both is fully refunded if you ask before testing starts, or if we cannot run the test at all. Once the report is delivered, there is no refund, and you get one free retest or fix check of the same server or site within 30 days.</li>'
      '</ul>'
      f'<h2 {h}>$15 Fast-Track + 7-Day Launch Boost</h2><p>Fast-Track is a one-time $15 fee to skip the 30-day review. It pins the listing on Latest tools (<a href="new.html">/new.html</a>) and the category page for 7 days. You get a full refund if we decline the tool, or if the tool is not listed within 2 days of payment. Once the listing is live on AgentScout, the $15 fee is not refunded.</p>'
      f'<h2 {h}>Sponsorships</h2><p>Sponsorships are the paid placement slots: the $49 30-Day Category Pin + Featured block below the New today feed, and the $99/week Featured Sponsor with the exclusive sitewide top bar. You get a full refund if you cancel before the slot starts. After the slot starts, we refund the unused time (a prorated refund), or none of it if the placement has already run.</p><p><b>$39/month recurring Sponsor Rail Slots and $59/month recurring Homepage Side Spots (S1–S2):</b> you can cancel anytime before your next renewal through the Stripe Customer Portal (linked in your receipt email) or by emailing <a href="mailto:support@agentscouthq.com">support@agentscouthq.com</a>. When you cancel, your slot stays live through the end of your current paid billing period and will not renew. Once a billing cycle starts and your slot goes live, we do not issue partial-month or prorated refunds. You receive a 100% full refund only if the AgentScout Team declines your submission during pre-launch policy review before your slot goes live, or a technical outage on AgentScout prevents us from delivering your slot as promised. If a live slot is removed after launch for violating the policy, no refund is issued for the active billing period. Full terms: <a href="ad-policy.html">Sponsor Rail Ad Policy</a>. The Sponsor Rail Ad Policy also applies to Side Spots.</p>'
      f'<h2 {h}>Bot Store packs</h2><p>Bot Store packs and the flagship bots are downloads. There is no refund after you download the pack. If the pack is broken or not as described, email us within 7 days of the purchase and we will refund it.</p>'
      f'<h2 {h}>Directory submissions</h2><p>Directory submissions bought before this change follow the sponsorship refund. If you paid for directory submissions on their own before this change, you get a full refund if you ask before we start. After we start, the refund is prorated, or there is no refund once the work is delivered.</p>'
      + _report_refunds_html(h) +
      f'<h2 {h}>EU and UK buyers</h2><p>By the pay buttons, you agree that delivery starts right away. If you are in the EU or the UK, that agreement ends the 14-day right to cancel. The refund rules above still apply: if we decline a Fast-Track listing or if it is not listed within 2 days of payment, if a sponsorship slot has not started, or if a download is broken or not as described.</p>'
      f'<h2 {h}>How to ask for a refund</h2><p>Email <a href="mailto:support@agentscouthq.com?subject=Refund%20request">support@agentscouthq.com</a>. Include the product, the date you paid, and the email address on the receipt. We reply to that address.</p>'
      '<p>See also <a href="privacy.html">Privacy</a> and <a href="submit.html">Pricing and submissions</a>.</p>'
    )
def refunds_page():
    title="Refund policy · AgentScout"
    desc="Refunds for the $15 Fast-Track + 7-Day Launch Boost, sponsorships, Bot Store downloads, and paid reports. Email support@agentscouthq.com to ask."
    prices=_report_prices()
    named="; ".join(f'{p["name"]} ${p["price"]}' for p in prices["products"])
    faqs=[
        ("What is the refund for the $15 Fast-Track + 7-Day Launch Boost?","You get a full refund if we decline the tool, or if it is not listed within 2 days of payment. Once the listing is live, the $15 fee is not refunded."),
        ("What is the refund for a sponsorship?","You get a full refund if you cancel before the slot starts. After it starts, the refund is prorated for the time left, or there is no refund if the placement has already run."),
        ("What is the refund for a Bot Store pack?","There is no refund after you download a pack, unless the pack is broken or not as described and you report that within 7 days."),
        ("What is the refund for an MCP server test report, an AI visibility check, or the bundle?","You get a full refund if you ask before testing starts, or if we cannot run the test at all (for example the MCP server or site cannot be reached and you cannot fix access). Once a report is delivered, there is no refund, and you get one free retest or fix check of the same server or site within 30 days. The priced products are: "+named+". Email support@agentscouthq.com."),
        ("How do I ask for a refund?","Email support@agentscouthq.com with the product, the date you paid, and the email on the receipt."),
    ]
    canon=_page("refunds.html","Refunds",title,desc,"Refund policy","When a paid listing, sponsorship, Bot Store download, or paid report can be refunded, and how to ask.",refunds_inner())
    faq={"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]}
    s=open("refunds.html",encoding="utf-8").read()
    def _add_faq(m):
        raw=m.group(1).replace("<\\/","</")
        try:
            data=json.loads(raw)
        except json.JSONDecodeError:
            return m.group(0)
        graph=data.get("@graph") if isinstance(data, dict) else None
        if not graph:
            return m.group(0)
        existing = next((item for item in graph if item.get("@type")=="FAQPage"), None)
        if existing:
            named = {q.get("name"): q for q in existing.get("mainEntity") or []}
            for question_row in faq["mainEntity"]:
                current = named.get(question_row["name"])
                if current:
                    current["acceptedAnswer"] = question_row["acceptedAnswer"]
                else:
                    existing.setdefault("mainEntity", []).insert(-1, question_row)
        else:
            if not any(item.get("@type")=="BreadcrumbList" for item in graph):
                return m.group(0)
            graph.append(faq)
        blob=json.dumps(data, ensure_ascii=False).replace("</","<\\/")
        return '<script type="application/ld+json">'+blob+'</script>'
    s2=re.sub(r'<script type="application/ld\+json">(.*?)</script>', _add_faq, s, flags=re.S)
    if s2!=s:
        open("refunds.html","w",encoding="utf-8").write(s2)
    return canon
def ad_policy_page():
    """Dedicated Sponsor Rail Ad Policy page. Same chrome as privacy.html / refunds.html."""
    import build_sponsor_rail
    prev = open("ad-policy.html", encoding="utf-8").read() if os.path.exists("ad-policy.html") else ""
    prev_day = re.search(r'data-pagefind-sort="date:([^"]+)"', prev)
    title = "Sponsor Rail Ad Policy · AgentScout"
    desc = "What AgentScout approves, rejects, and how billing works for Sponsor Rail slots ($39/month, six slots) and Homepage Side Spots ($59/month, two spots)."
    inner = build_sponsor_rail.disclosure_html() + "\n" + build_sponsor_rail.policy_html()
    css = (
        "<style>"
        ".rail-policy{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:4px 18px 14px;margin:18px 0}"
        ".rail-policy h3{font-size:clamp(19px,3vw,24px);margin:26px 0 8px;color:var(--text)}"
        ".rail-policy h4{font-size:17px;margin:20px 0 6px;color:var(--text)}"
        ".rail-policy ul,.rail-policy ol{padding-left:20px;margin:6px 0 10px}"
        ".rail-policy li{margin:0 0 6px}"
        ".rail-policy code{font-size:.92em;color:var(--text)}"
        "</style>"
    )
    canon = _page(
        "ad-policy.html",
        "Ad Policy",
        title,
        desc,
        "Sponsor Rail Ad Policy",
        "Rules, prohibited content, and billing terms for Sponsor Rail slots ($39/month, six slots) and Homepage Side Spots ($59/month, two spots).",
        inner,
    )
    s = open("ad-policy.html", encoding="utf-8").read()
    if css not in s and "</head>" in s:
        s = s.replace("</head>", css + "</head>", 1)
    s = ensure_consent_banner("ad-policy.html", s, "")
    s = ensure_shared_scripts("ad-policy.html", s, "")
    s = stamp(s)
    try:
        import build_seo_new
        s = build_seo_new.apply_canonical_chrome(s, "")
    except Exception:
        pass
    s = __import__("ga4").apply(s, "ad-policy.html")
    s = s.replace('<main class="wrap">', '<main class="wrap" data-pagefind-body>', 1)
    s = s.replace(
        '<h1 style="text-align:left">Sponsor Rail Ad Policy</h1>',
        '<h1 style="text-align:left" data-pagefind-weight="10">Sponsor Rail <span class="hl">Ad Policy</span></h1>',
        1,
    )
    s = s.replace(
        '<h1 style="text-align:left" data-pagefind-weight="10">Sponsor Rail Ad Policy</h1>',
        '<h1 style="text-align:left" data-pagefind-weight="10">Sponsor Rail <span class="hl">Ad Policy</span></h1>',
        1,
    )
    preconnect = '<link rel="preconnect" href="https://api.agentscouthq.com" crossorigin>'
    if preconnect not in s and "</head>" in s:
        s = s.replace("</head>", preconnect + "</head>", 1)
    if 'id="pfm"' not in s:
        s = s.replace(
            "</main>",
            '<span id="pfm" hidden><span data-pagefind-filter="type:Pages"></span>'
            '<span data-pagefind-sort="date:2026-12-28"></span>'
            '<span data-pagefind-meta="type:Pages"></span></span></main>',
            1,
        )
    if prev_day:
        s = re.sub(r'data-pagefind-sort="date:[^"]+"', 'data-pagefind-sort="date:'+prev_day.group(1)+'"', s, count=1)
    open("ad-policy.html", "w", encoding="utf-8").write(s)
    return canon
