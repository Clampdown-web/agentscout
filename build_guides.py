"""How-to guides in guides/. Called from build_extras.build() so the next rebuild keeps the pages.

Guides come from the GUIDES list below: one entry per guide, each with its own
metadata, body and JSON-LD builders, and contextual-link notes. The workflow
guide keeps the output it had when it shipped; a new guide adds one entry.

Facts in the workflow guide were checked against vendor docs and pricing pages on 2026-11-16.
Facts in the crawl guide were checked against vendor docs and pricing pages on 2026-11-18.
Facts in the business guide were copied from AgentScout listings on 2026-12-02.
Facts in the browser guide were copied from AgentScout listings on 2026-12-03.
A claim that could not be checked is left out of the page. A price that is not in a listing is left out too.
"""
import json, os, re
import build_extras as X
B = X.B
e = X.e
GUIDE = "guides/how-to-automate-workflows-with-ai-agents.html"
HUB = "guides/index.html"
CANON = B + GUIDE
HUB_CANON = B + "guides/"
QUERY = "how to automate workflows with AI agents"
TITLE = "How to automate workflows with AI agents · AgentScout"
DESC = "How to automate workflows with AI agents: choose the tool type, keep a person on irreversible steps, and test on real past cases."
H1 = "How to automate workflows with AI agents"
CHECKED = "2026-11-16"
CHECKED_LABEL = "November 16, 2026"
HREF = "../" + GUIDE
SLUG = "how-to-automate-workflows-with-ai-agents"

CRAWL_GUIDE = "guides/how-to-crawl-websites-for-ai-agents.html"
CRAWL_SLUG = "how-to-crawl-websites-for-ai-agents"
CRAWL_CANON = B + CRAWL_GUIDE
CRAWL_QUERY = "how to crawl websites for AI agents"
# 64 chars: over the 60-char guard, kept verbatim from the brief because it leads
# with the top Search Console query ("ai web crawler", 15 impressions Oct 21-Nov 17)
# and still shows the full target query. The per-guide cap is set in GUIDES.
CRAWL_TITLE = "AI web crawler: how to crawl websites for AI agents · AgentScout"
CRAWL_DESC = "How to crawl websites for AI agents: pick the right tool for clean Markdown, JS pages or structured JSON, respect robots.txt, and feed agents safely."
CRAWL_H1 = "How to crawl websites for AI agents (and pick an AI web crawler)"
CRAWL_CHECKED = "2026-11-18"
CRAWL_CHECKED_LABEL = "November 18, 2026"
CRAWL_HREF = "../" + CRAWL_GUIDE

STEPS = [
    ("Pick one workflow",
     "Name the trigger, the finish line, and what done means. Keep it to one workflow. A support queue and a lead inbox are two workflows."),
    ("Map the current process",
     "Write the steps a person does today, in order, including the waits. Use tickets or leads you already closed, not a blank diagram."),
    ("Mark agent steps and rule steps",
     "A rule step has one right action, such as routing an enterprise-plan customer to the enterprise queue or sending the password-reset link you already use. An agent step is the one where a person reads and decides, such as which category a ticket is or what the reply should say. Leave the rule steps as rules."),
    ("Choose the tool type",
     "Use the table below. A no-code automator fits a trigger plus app steps. An agent builder fits when you are designing the agent. A code framework fits when the agent needs your own tools and saved state. A durable engine fits when a step waits hours, retries, or must still be there after a restart."),
    ("Connect tools with the smallest permission that still works",
     "Give the agent a credential that can do the job and nothing adjacent. A help-desk token that can read tickets and create drafts is a different token from one that can refund or close accounts. n8n MCP and Zapier MCP are two ways to expose those tools. Zapier's help center says each successful Zapier MCP tool call uses 2 tasks."),
    ("Add an approval gate before anything irreversible",
     "Sending the reply, issuing a refund, deleting a record, and posting in a customer channel wait for a named person. A sentence in the prompt is not the gate. The table lists how each tool actually pauses."),
    ("Test on 20 to 50 real past cases",
     "Replay closed tickets or leads. Compare the agent's category and draft with what a person did. Count the ones you would not have sent. Fix the rules and the tools before you let it act."),
    ("Monitor and iterate",
     "Log the trigger, the tool the agent wanted, the approval decision, and the result. Turn the agent step off without turning off the rules. Widen what the agent is allowed to do only after the misses on new cases are ones you can accept."),
]
FAQ = [
    ("Can AI agents automate workflows without code?",
     "Yes. Zapier, Make, n8n, Activepieces, Dify, Flowise, and Langflow let you build the flow on a canvas. You still write the outcome, the trigger, and which steps a person must approve. LangGraph, CrewAI, and Mastra are the path when the agent needs your own runtime."),
    ("What is the difference between workflow automation and an AI agent?",
     "A workflow runs steps you already specified: when this happens, do that. An AI agent chooses a next action from the tools you gave it. Most production setups use both. Rules handle the steps that should never vary. The agent handles only the step that needs judgment."),
    ("Is n8n better than Zapier for AI agents?",
     "Neither is better for every workflow. n8n can self-host under its Sustainable Use License, bills n8n Cloud per workflow execution, and can require a person to approve an AI Agent tool before it runs. Zapier is hosted, bills per successful task, and its Human in the Loop step pauses a Zap on paid accounts. Pick n8n when you want self-hosting or one charge for a whole run. Pick Zapier when the work is a short chain across apps you already connect there."),
    ("Are there free AI workflow automation tools?",
     "Yes. n8n's Community edition is free to self-host under the Sustainable Use License. Activepieces' MIT core is free to self-host and has no credit meter. Dify's Community edition is free to self-host. Trigger.dev, Windmill's Community Edition, Kestra, and Dagu also publish a free self-host option. Hosted plans often have a limited free start, and the model API is usually a separate bill. Check the vendor page before you rely on a free tier."),
    ("How do I keep a human in the loop?",
     "Put a person on the step that sends, pays, deletes, or changes a customer record. n8n can pause before an AI Agent tool runs. Zapier's Human in the Loop step pauses a Zap until someone approves, declines, or changes the data, and Zapier says that step needs a paid account. Dify, Langflow, and Flowise pause on a human-input step. LangGraph's interrupt() and Mastra's suspend() pause code until you resume it. Inngest waits for an approval event without holding the process open. Do not use a sentence in the prompt as the only gate."),
    ("How much does AI workflow automation cost?",
     "It depends on the meter. Zapier charges per successful task. Make charges credits, and most actions use 1 credit. n8n Cloud charges per workflow execution, one run of the whole workflow. Inngest counts the function run plus each step as executions. Trigger.dev charges compute-seconds while a task is executing, plus $0.000025 per run, and does not bill a checkpointed wait as compute. Lindy bills credits per active user, from $29.99 a month. Self-hosting n8n, Activepieces, Dify, Windmill Community Edition, Kestra, or Dagu removes that vendor meter. You still pay for the machine and, where the tool calls one, the model."),
]

CRAWL_STEPS = [
    ("Decide the output",
     "Markdown for RAG or agent context, typed JSON for a database, or actions for a browser agent. The output decides the tool: a Markdown crawler will not give you a typed schema, and a browser agent is slow, expensive bulk crawling."),
    ("Scope the crawl",
     "List seed URLs or a sitemap, include-patterns, a depth cap, and a page cap. Then check robots.txt and the site's terms before you fetch anything."),
    ("Pick the fetch layer",
     "Plain HTTP is enough for static pages. Reach for a headless browser only when the content needs JavaScript to appear."),
    ("Pick the tool",
     "Use the table below. A hosted API fits when you want reliability without running browsers. A local library fits when the crawl is free and yours to run. A browser agent fits only for logged-in or interactive pages."),
    ("Clean and chunk",
     "Strip navigation, ads, and boilerplate. Chunk by headings. Keep the URL, the page title, the crawl date, and a content hash with every chunk, so you can trace an answer back to its source."),
    ("Treat crawled text as untrusted input",
     "Page text can carry prompt injection: instructions hidden in a page that try to make your agent act. Restrict the seeds you crawl, and never let page text trigger tool calls on its own."),
    ("Give it to an agent",
     "Expose the crawler through an MCP server: Firecrawl MCP, ScrapeGraph MCP, or Playwright MCP. Use a search API such as Tavily or Exa when the agent needs to find pages rather than crawl a known site."),
    ("Recrawl incrementally and spot-check",
     "Compare content hashes and re-embed only the pages that changed. Then spot-check five pages against their source: a clean-looking crawl can still drop a table or merge two sections."),
]
CRAWL_FAQ = [
    ("What is an AI web crawler?",
     "An AI web crawler fetches pages, renders JavaScript when needed, and returns clean Markdown or JSON a model can read. It is the step between a website and an agent: the crawler turns pages into text the model can use as context or store for retrieval."),
    ("Is there a free or open-source AI web crawler?",
     "Yes. Crawl4AI (Apache-2.0), ScrapeGraphAI (MIT), Scrapling (BSD-3-Clause), and Spider (MIT) are free to run on your own machine. Firecrawl's core is open source under AGPL-3.0 and self-hostable, and its hosted plan starts with 1,000 free credits a month."),
    ("Is Firecrawl free?",
     "Firecrawl's hosted Free plan gives you 1,000 credits a month, about 1,000 pages, with no card required. Hobby is $19 a month for 5,000 credits and Standard is $99 a month for 100,000. A scrape or crawl costs 1 credit per page, and the JSON format adds 4 credits per page. Credits do not roll over below the Scale plan."),
    ("Firecrawl vs Crawl4AI: which should I use?",
     "Use Firecrawl when you want a hosted API and do not want to run browsers yourself. Use Crawl4AI when you want a free local crawl under the permissive Apache-2.0 license and are happy running Python and Playwright. If you self-host Firecrawl's core and build a closed service on it, read the AGPL-3.0 copyleft terms first."),
    ("How do I scrape a website with AI?",
     "Decide the output first: Markdown for reading, typed JSON for a database. Then scope the crawl, check robots.txt and the site's terms, and pick the tool from the table below. Clean and chunk the result, keep the source URL and crawl date, and treat the crawled text as untrusted input before you hand it to an agent."),
    ("Can an AI agent scrape websites through MCP?",
     "Yes. Firecrawl MCP, ScrapeGraph MCP, and Playwright MCP expose scrape, crawl, and browser tools to any MCP client, so the agent can fetch a page without you writing the crawler. Use a search API such as Tavily or Exa instead when the agent needs to find pages it does not already know."),
    ("Is web scraping legal?",
     "There is no single answer, and this is not legal advice. Scraping public data is the usual starting point, but you should respect robots.txt and the site's terms, and rules on personal data vary by country. When in doubt, check the rules where you operate or ask a lawyer."),
]


def _tool_link(slug, name):
    """Logo sits in the link so the listing logo gate accepts table cells and link rows."""
    icon = X.ico({"name": name, "slug": slug, "logo": f"assets/logos/{slug}.png"}, "../", "sm")
    icon = icon.replace('width="40" height="40"', 'width="24" height="24"')
    return f'<a class="icol" href="../tools/{slug}.html">{icon}{e(name)}</a>'


def _links(pairs):
    return "<br>".join(_tool_link(slug, name) for slug, name in pairs)


# tool type, example pairs, best for, approval, pricing, self-host. Checked 2026-11-16.
ROWS = [
    ("No-code automators",
     [("zapier-agents", "Zapier Agents"), ("make", "Make"), ("n8n", "n8n"), ("activepieces", "Activepieces")],
     "A trigger plus app steps, with an agent only where a step needs judgment.",
     "Zapier pauses a Zap on its Human in the Loop step, and its help center says that step needs a paid account. Make's Human in the Loop app is on the Enterprise plan and in closed beta for invited customers. n8n can require approval before an AI Agent tool runs. Activepieces publishes an Approval (Legacy) piece that pauses a flow until someone approves or disapproves.",
     "Zapier charges per successful task. Make charges credits. Credits replaced operations, and most actions use 1 credit. n8n Cloud charges per workflow execution: one run of the whole workflow, however many steps it has. Activepieces hosted plans use credits. The MIT Community Edition has no credit meter.",
     "n8n yes, under the Sustainable Use License. Activepieces yes, MIT core. Zapier and Make: no self-host plan on the pricing pages checked."),
    ("Agent builders",
     [("dify", "Dify"), ("flowise", "Flowise"), ("langflow", "Langflow"), ("lindy", "Lindy"), ("relevance-ai", "Relevance AI")],
     "Designing the agent on a canvas, then connecting the apps it should touch.",
     "Dify's Human Input node pauses for a form by web app or email. Flowise's published Human Input node has Proceed and Reject outputs. Langflow's Human Input component pauses until a person picks an action, and an agent tool can require approval. Lindy's pricing page says anything with outside impact, such as sending an email or updating a ticket, waits for approval. Relevance AI's public pricing page does not describe an approval step.",
     "Dify Cloud is billed per workspace and includes message credits. Community self-host is free. Lindy bills credits per active user, from $29.99 a month for 3,000 credits, with a $50 credit start that lasts 7 days. Relevance AI's public pricing page lists Enterprise with custom Actions and Vendor Credits. A current hosted price for Flowise or Langflow was not on the docs checked.",
     "Dify, Flowise, and Langflow yes. Lindy no. No self-host plan for Relevance AI on the pricing page checked."),
    ("Code frameworks",
     [("langgraph", "LangGraph"), ("crewai", "CrewAI"), ("mastra", "Mastra")],
     "The agent needs your own code, tools, and saved state.",
     "LangGraph's interrupt() pauses a node until you resume it, and the docs say this needs a checkpointer. CrewAI's human_input flag has a person review the task's final answer. It defaults to off. Mastra's suspend and resume pauses a step for human input and stores a snapshot.",
     "You run the libraries yourself. LangSmith, the hosted product next to LangGraph, bills seats and usage. Mastra Platform bills compute, egress, and observability, and lists a free plan. CrewAI's task docs do not list a price.",
     "Yes. You run the framework in your own process. Mastra also sells a hosted platform."),
    ("Durable workflow engines",
     [("inngest", "Inngest"), ("trigger-dev", "Trigger.dev"), ("windmill", "Windmill"), ("kestra", "Kestra"), ("dagu", "Dagu")],
     "A step that waits, retries, or must still be there after a process restart.",
     "Inngest's step.waitForEvent() pauses until an approval event or a timeout, and the docs say the function is suspended while it waits. Trigger.dev checkpoints a wait longer than 5 seconds. Windmill's docs say approval steps are in the open-source Community Edition: the flow suspends until someone approves, rejects, or the timeout passes. Dagu's API treats a waiting step as human approval and has an approve endpoint. Kestra's FAQ does not describe an approval step.",
     "Inngest Cloud counts an execution as the function run plus each step. Trigger.dev charges compute-seconds while a task is executing, plus $0.000025 per run, and does not bill a checkpointed wait as compute. Windmill's paid plans bill seats and compute units. Kestra is free to self-host. Dagu's community self-host needs no license key.",
     "Yes for all five. Inngest documents a self-hosted server. Trigger.dev is Apache 2.0. Windmill's Community Edition is free and open source. Kestra is Apache 2.0. Dagu is GPL-3.0."),
]


def _cta(heading):
    return (
        f'<h2 style="font-size:18px;margin:28px 0 8px">{e(heading)}</h2>'
        '<ul class="guide-list">'
        '<li><a href="../s/free-ai-workflow-automation-tools.html">Free AI workflow automation tools</a></li>'
        '<li><a href="../s/open-source-workflow-automation-tools.html">Open-source workflow automation tools</a></li>'
        '<li><a href="../submit.html">Submit a tool</a></li>'
        '<li><a href="../newsletter.html">Newsletter, every Wednesday</a></li>'
        "</ul>"
    )


def _table():
    body = []
    for kind, tools, best, approval, price, host in ROWS:
        body.append(
            "<tr>"
            f'<th scope="row">{e(kind)}</th>'
            f"<td>{_links(tools)}</td>"
            f"<td>{e(best)}</td>"
            f"<td>{e(approval)}</td>"
            f"<td>{e(price)}</td>"
            f"<td>{e(host)}</td>"
            "</tr>"
        )
    return (
        '<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">Checked <time datetime="{CHECKED}">{CHECKED_LABEL}</time>. Pricing models are what each vendor described that day.</caption>'
        "<thead><tr>"
        '<th scope="col">Tool type</th><th scope="col">Examples</th><th scope="col">Best for</th>'
        '<th scope="col">Human approval</th><th scope="col">Pricing model</th><th scope="col">Self-host</th>'
        "</tr></thead><tbody>"
        + "".join(body) + "</tbody></table></div></div>"
    )


def _body():
    answer = (
        "<p class=\"lede\" style=\"margin-left:0;text-align:left;max-width:68ch\">"
        "How to automate workflows with AI agents comes down to one split: rules for the steps that should never vary, and an agent only where a step needs judgment. "
        "A person approves anything that sends, pays, deletes, or changes a customer record. "
        "The tool type follows the work: a no-code automator for app-to-app steps, an agent builder when you are designing the agent, a code framework when the agent needs your own runtime, or a durable engine when a step can wait for hours or must survive a restart."
        "</p>"
    )
    steps = "<ol style=\"margin:0 0 8px;padding-left:1.3em;line-height:1.55;max-width:68ch\">" + "".join(
        f'<li style="margin:0 0 12px"><strong>{e(name)}.</strong> {e(text)}</li>' for name, text in STEPS
    ) + "</ol>"
    example = (
        '<h2 id="example" style="font-size:18px;margin:28px 0 8px">Worked example: support-ticket triage</h2>'
        '<p style="margin:0 0 12px;max-width:68ch">This is a pattern for the eight steps, not a measured result.</p>'
        '<ul style="margin:0 0 8px;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        "<li style=\"margin:0 0 8px\"><strong>Trigger.</strong> A new ticket arrives.</li>"
        "<li style=\"margin:0 0 8px\"><strong>Rules.</strong> Enterprise-plan customers go to the enterprise queue. Password-reset tickets get the reset link you already send. Those two never go to the agent.</li>"
        "<li style=\"margin:0 0 8px\"><strong>Agent.</strong> Read the ticket and the help-center articles you allow, pick a category, and draft a reply.</li>"
        "<li style=\"margin:0 0 8px\"><strong>Approval.</strong> A person approves the draft before it is sent. A refund or an account change is a second gate, or it stays manual.</li>"
        "<li style=\"margin:0 0 8px\"><strong>Tool type.</strong> A no-code automator fits when the help desk and the mail tool already connect and the draft is the only judgment. A durable engine fits when the approval can sit overnight and the run has to resume after a restart. A code framework fits when the agent needs a scratch workspace, not just a prompt and a few app actions.</li>"
        "<li style=\"margin:0 0 8px\"><strong>Test.</strong> Replay 20 to 50 closed tickets. A wrong category, or a draft that invents a policy, is a miss.</li>"
        "</ul>"
    )
    checklist = (
        '<h2 id="checklist" style="font-size:18px;margin:28px 0 8px">Checklist</h2>'
        '<ul style="margin:0;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        "<li style=\"margin:0 0 8px\">One workflow, one outcome, one trigger.</li>"
        "<li style=\"margin:0 0 8px\">Every step marked rule or agent.</li>"
        "<li style=\"margin:0 0 8px\">Irreversible steps have a named approver.</li>"
        "<li style=\"margin:0 0 8px\">Each tool uses a scoped credential, not an admin key.</li>"
        "<li style=\"margin:0 0 8px\">20 to 50 real past cases, compared with what a person did.</li>"
        "<li style=\"margin:0 0 8px\">A log of the agent's proposed action, and a way to turn that step off.</li>"
        "</ul>"
    )
    faq = '<h2 id="faq" style="font-size:18px;margin:28px 0 8px">FAQ</h2>' + "".join(
        f'<details style="margin:0 0 10px;max-width:68ch"><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">{e(q)}</summary>'
        f'<p style="margin:8px 0 0">{e(a)}</p></details>' for q, a in FAQ
    )
    more = (
        '<h2 style="font-size:18px;margin:28px 0 8px">Related reading</h2>'
        '<ul class="guide-list">'
        '<li><a href="../compare/n8n-vs-make.html">n8n vs Make</a></li>'
        '<li><a href="../compare/n8n-vs-zapier-agents.html">n8n vs Zapier Agents</a></li>'
        '<li><a href="../compare/dify-vs-flowise.html">Dify vs Flowise</a></li>'
        '<li><a href="../best/no-code-ai-agent-builders.html">Best no-code AI agent builders</a></li>'
        '<li><a href="../best/n8n-alternatives.html">n8n alternatives</a></li>'
        f'<li>{_tool_link("n8n", "n8n")}</li>'
        f'<li>{_tool_link("n8n-mcp", "n8n MCP")}</li>'
        f'<li>{_tool_link("zapier-mcp", "Zapier MCP")}</li>'
        "</ul>"
    )
    return (
        f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Guides</a> / {e(H1)}</div>'
        '<section class="calm">'
        f'<h1 style="text-align:left">{e(H1)}</h1>'
        + answer
        + '<h2 style="font-size:18px;margin:8px 0">Steps</h2>'
        + steps + example
        + '<h2 id="which-tool" style="font-size:18px;margin:28px 0 8px">Which tool type fits</h2>'
        + '<p style="margin:0 0 12px;max-width:68ch">Same workflow, four kinds of tool. Human approval, the pricing meter, and whether you can run it yourself are what the usual six-step guides leave out.</p>'
        + _table()
        + '<p style="margin:0;max-width:68ch">Model API fees are separate wherever the tool calls a model you pay for.</p>'
        + _cta("Browse, submit, or subscribe")
        + checklist + faq + more
        + _cta("When you are ready")
        + f'<p class="disclose">Feature details were checked on each vendor\'s docs or pricing page on <time datetime="{CHECKED}">{CHECKED_LABEL}</time>. Prices change. Read the vendor page before you buy. No vendor paid for a mention.</p>'
        + "</section>"
    )


def _ld():
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "HowTo",
                "name": H1,
                "description": DESC,
                "url": CANON,
                "datePublished": CHECKED,
                "dateModified": CHECKED,
                "step": [
                    {"@type": "HowToStep", "position": i, "name": name, "text": text}
                    for i, (name, text) in enumerate(STEPS, 1)
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in FAQ
                ],
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": HUB_CANON},
                    {"@type": "ListItem", "position": 3, "name": H1, "item": CANON},
                ],
            },
        ],
    }


# tool pairs, best for, runs where, JS rendering, license or pricing model, agent hookup.
# Checked 2026-11-18. Firecrawl prices re-checked against firecrawl.dev/pricing that day.
CRAWL_ROWS = [
    ([("firecrawl", "Firecrawl")],
     "Hosted scraping and crawling that returns clean Markdown or JSON, without running browsers.",
     "Hosted API, or self-host the core with Docker.",
     "Yes, headless browser rendering.",
     "Core AGPL-3.0. Hosted Free plan 1,000 credits a month (about 1,000 pages, no card); Hobby $19 a month for 5,000 credits; Standard $99 a month for 100,000. Scrape and crawl cost 1 credit per page; the JSON format adds 4 per page. Credits do not roll over below Scale.",
     "Firecrawl MCP server, plus SDKs and a REST API."),
    ([("crawl4ai", "Crawl4AI")],
     "Free local crawls that turn sites into Markdown for RAG or agent context.",
     "Your machine, as a Python library or a Docker API.",
     "Yes, Playwright rendering.",
     "Apache-2.0. Free to run; you pay only for your machine and, where you use one, the model.",
     "Import it in Python, or call the Docker API from any runtime."),
    ([("scrapegraphai", "ScrapeGraphAI"), ("scrapegraph-mcp", "ScrapeGraph MCP")],
     "LLM-driven extraction to structured output from a prompt or a schema.",
     "Your machine, as a Python library.",
     "Yes, through Playwright.",
     "MIT. Free to run; the model you call is a separate bill.",
     "ScrapeGraph MCP for agents."),
    ([("scrapling", "Scrapling")],
     "Python crawling where pages change markup and selectors keep breaking.",
     "Your machine, as a Python library.",
     "Yes, browser fetchers alongside the HTTP fetcher.",
     "BSD-3-Clause. Free to run.",
     "Import it in Python; pair it with your own agent code."),
    ([("spider", "Spider")],
     "High-speed crawling of many pages.",
     "Your machine, as a Rust library or binary.",
     "Yes, optional headless Chrome.",
     "MIT. Free to run.",
     "Call it from Rust, or drive it from your agent's code."),
    ([("browser-use", "Browser Use"), ("stagehand", "Stagehand"), ("playwright-mcp", "Playwright MCP"), ("browserbase", "Browserbase"), ("steel", "Steel")],
     "Logged-in or interactive pages, where a crawl cannot go. Not bulk crawling.",
     "Your machine for the libraries; hosted browsers from Browserbase or Steel.",
     "Yes. That is the point: a real browser.",
     "Browser Use MIT, Stagehand MIT, Playwright MCP Apache-2.0, Steel Browser Apache-2.0. You pay for the model and, where you use one, the hosted browser.",
     "Playwright MCP plugs a browser into any MCP client; Browser Use and Stagehand are libraries your agent code calls."),
    ([("tavily", "Tavily"), ("exa", "Exa")],
     "Finding pages when the agent does not already know the URL.",
     "Hosted APIs.",
     "No. They search and return results; they do not render pages.",
     "Hosted, freemium. Check the vendor page for the current free allowance.",
     "REST APIs, and MCP servers for agent clients."),
]


def _crawl_table():
    body = []
    for tools, best, runs, js, price, hookup in CRAWL_ROWS:
        body.append(
            "<tr>"
            f"<td>{_links(tools)}</td>"
            f"<td>{e(best)}</td>"
            f"<td>{e(runs)}</td>"
            f"<td>{e(js)}</td>"
            f"<td>{e(price)}</td>"
            f"<td>{e(hookup)}</td>"
            "</tr>"
        )
    return (
        '<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">Checked <time datetime="{CRAWL_CHECKED}">{CRAWL_CHECKED_LABEL}</time>. Pricing models are what each vendor described that day.</caption>'
        "<thead><tr>"
        '<th scope="col">Tool</th><th scope="col">Best for</th><th scope="col">Runs where</th>'
        '<th scope="col">JS rendering</th><th scope="col">License or pricing</th><th scope="col">Agent hookup</th>'
        "</tr></thead><tbody>"
        + "".join(body) + "</tbody></table></div></div>"
    )


def _crawl_cta(heading):
    return (
        f'<h2 style="font-size:18px;margin:28px 0 8px">{e(heading)}</h2>'
        '<ul class="guide-list">'
        '<li><a href="../tasks/web-scraping.html">Browse every web scraping tool</a></li>'
        '<li><a href="../newsletter.html">Newsletter, every Wednesday</a></li>'
        '<li><a href="../submit.html">Submit your scraper</a></li>'
        "</ul>"
    )


def _crawl_body():
    answer = (
        "<p class=\"lede\" style=\"margin-left:0;text-align:left;max-width:68ch\">"
        "An AI web crawler fetches pages, renders JavaScript when needed, and returns clean Markdown or JSON a model can read. "
        "Pick by job: an open-source library like Crawl4AI for free local crawls, a hosted API like Firecrawl when you want reliability without running browsers, "
        "and a browser agent like Browser Use or Stagehand only for logged-in or interactive pages."
        "</p>"
    )
    steps = "<ol style=\"margin:0 0 8px;padding-left:1.3em;line-height:1.55;max-width:68ch\">" + "".join(
        f'<li style="margin:0 0 12px"><strong>{e(name)}.</strong> {e(text)}</li>' for name, text in CRAWL_STEPS
    ) + "</ol>"
    checklist = (
        '<h2 id="checklist" style="font-size:18px;margin:28px 0 8px">Checklist</h2>'
        '<ul style="margin:0;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        "<li style=\"margin:0 0 8px\">Output format chosen: Markdown, typed JSON, or actions.</li>"
        "<li style=\"margin:0 0 8px\">Scope set: seed URLs or sitemap, include-patterns, depth and page caps.</li>"
        "<li style=\"margin:0 0 8px\">robots.txt and the site's terms checked.</li>"
        "<li style=\"margin:0 0 8px\">JavaScript rendering only where the content needs it.</li>"
        "<li style=\"margin:0 0 8px\">Every chunk keeps its URL, title, crawl date, and content hash.</li>"
        "<li style=\"margin:0 0 8px\">Crawled text treated as untrusted: no tool calls from page text.</li>"
        "<li style=\"margin:0 0 8px\">Agent hookup chosen: an MCP server, or a search API for finding pages.</li>"
        "<li style=\"margin:0 0 8px\">Recrawl plan set, and five pages spot-checked against their source.</li>"
        "</ul>"
    )
    faq = '<h2 id="faq" style="font-size:18px;margin:28px 0 8px">FAQ</h2>' + "".join(
        f'<details style="margin:0 0 10px;max-width:68ch"><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">{e(q)}</summary>'
        f'<p style="margin:8px 0 0">{e(a)}</p></details>' for q, a in CRAWL_FAQ
    )
    more = (
        '<h2 style="font-size:18px;margin:28px 0 8px">Related reading</h2>'
        '<ul class="guide-list">'
        '<li><a href="../tasks/browsing-the-web-web-scraping.html">Scraping and crawling tools for web browsing agents</a></li>'
        '<li><a href="../s/free-ai-web-scraping-tools.html">Free AI web scraping tools</a></li>'
        '<li><a href="../mcp/web-search-and-scraping-mcp-servers.html">Best MCP servers for web search and scraping</a></li>'
        '<li><a href="../guides/how-to-automate-workflows-with-ai-agents.html">How to automate workflows with AI agents</a></li>'
        '<li><a href="../guides/how-to-choose-a-browser-for-ai-agents.html">How to choose a browser for AI agents</a></li>'
        f'<li>{_tool_link("scout-outcrawl", "Scout (Outcrawl)")}</li>'
        f'<li>{_tool_link("n8n", "n8n")}</li>'
        "</ul>"
    )
    return (
        f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Guides</a> / {e(CRAWL_H1)}</div>'
        '<section class="calm">'
        f'<h1 style="text-align:left">{e(CRAWL_H1)}</h1>'
        + answer
        + '<h2 style="font-size:18px;margin:8px 0">Steps</h2>'
        + steps
        + '<h2 id="which-tool" style="font-size:18px;margin:28px 0 8px">Which tool fits the job</h2>'
        + '<p style="margin:0 0 12px;max-width:68ch">Most top results for this query are single-tool tutorials: a Crawl4AI quickstart, or a cloud walkthrough. This guide is the tool-agnostic version: pick by the job, the license and cost model, and the safety rules, then hook the result into an agent.</p>'
        + _crawl_table()
        + '<p style="margin:0;max-width:68ch">Model API fees are separate wherever the tool calls a model you pay for.</p>'
        + _crawl_cta("Browse, submit, or subscribe")
        + checklist + faq + more
        + _crawl_cta("When you are ready")
        + f'<p class="disclose">Feature details were checked on each vendor\'s docs or pricing page on <time datetime="{CRAWL_CHECKED}">{CRAWL_CHECKED_LABEL}</time>. Prices change. Read the vendor page before you buy. No vendor paid for a mention.</p>'
        + "</section>"
    )


def _crawl_ld():
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "HowTo",
                "name": CRAWL_H1,
                "description": CRAWL_DESC,
                "url": CRAWL_CANON,
                "datePublished": CRAWL_CHECKED,
                "dateModified": CRAWL_CHECKED,
                "step": [
                    {"@type": "HowToStep", "position": i, "name": name, "text": text}
                    for i, (name, text) in enumerate(CRAWL_STEPS, 1)
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in CRAWL_FAQ
                ],
            },
            {
                "@type": "Article",
                "headline": CRAWL_H1,
                "description": CRAWL_DESC,
                "url": CRAWL_CANON,
                "datePublished": CRAWL_CHECKED,
                "dateModified": CRAWL_CHECKED,
                "author": {"@type": "Organization", "name": "AgentScout", "url": B},
                "publisher": {"@type": "Organization", "name": "AgentScout", "url": B},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": HUB_CANON},
                    {"@type": "ListItem", "position": 3, "name": CRAWL_H1, "item": CRAWL_CANON},
                ],
            },
        ],
    }


BIZ_GUIDE = "guides/how-to-choose-ai-agents-for-your-business.html"
BIZ_SLUG = "how-to-choose-ai-agents-for-your-business"
BIZ_CANON = B + BIZ_GUIDE
BIZ_QUERY = "ai agents for your business"
# 54 chars with the site brand. The owner rule (Dec 1 2026) keeps " · AgentScout".
BIZ_TITLE = "How to Choose AI Agents for Your Business · AgentScout"
BIZ_DESC = "A plain guide to picking AI agents for your business: which jobs to hand off first, what they cost, and how to test one safely before you commit."
BIZ_H1 = "How to choose AI agents for your business"
BIZ_CHECKED = "2026-12-02"
BIZ_CHECKED_LABEL = "December 2, 2026"
BIZ_HREF = "../" + BIZ_GUIDE
HUB_DESC = "How-to guides from AgentScout: choosing a browser for AI agents, choosing AI agents for your business, automating workflows, and crawling websites."


def _a(slug, name):
    """Tool name in a sentence. The local logo sits in the link, same mark as a listing row."""
    link = _tool_link(slug, name)
    # Listing rows are 44px tall. In a sentence the mark stays the 24px logo and aligns with the text.
    return link.replace(
        'class="icol"',
        'class="icol" style="min-height:0;vertical-align:-6px;gap:5px"',
        1,
    )


def _ol(items):
    """items are (name, plain text, optional HTML that follows the plain text)."""
    lis = []
    for name, text, extra in items:
        lis.append(
            f'<li style="margin:0 0 12px"><strong>{e(name)}.</strong> {e(text)}{extra}</li>'
        )
    return '<ol style="margin:0 0 8px;padding-left:1.3em;line-height:1.55;max-width:68ch">' + "".join(lis) + "</ol>"


# Plain step text is what the HowTo schema repeats. Tool links sit in the extra HTML
# so the schema sentence stays contiguous in the page. Prices are copied from listings.
BIZ_JOBS = [
    ("Support",
     "Hand off the questions you already answer the same way every week. The agent drafts the reply from your help articles and passes the ticket to a person when the answer is not there.",
     " For example, " + _a("aichat-md", "aichat.md") + " answers customer messages on a website and on chat channels, and the listing says the Pro plan adds handover to a person."),
    ("Sales",
     "Hand off the follow-up you would write the same way for every new lead. The agent drafts the email and waits for you to send it.",
     " " + _a("openoutreach", "OpenOutreach") + " finds people who match your market and emails them from your own mailbox. Start with one mailbox."),
    ("Operations",
     "Hand off inbox triage and scheduling, where the rules are stable and a wrong draft is easy to catch.",
     " " + _a("kiwi", "KIWI") + " includes an assistant on the free plan that triages email, schedules calendar events, and updates a built-in CRM. The listing says outbound email, quotes, and posts wait for a person."),
    ("Marketing",
     "Hand off the first draft of posts you already publish on a schedule. Nothing goes live until you approve it.",
     " " + _a("kwern", "Kwern") + " drafts posts, replies, and ads for one product, and the listing says nothing publishes until you approve it."),
    ("Finance",
     "Hand off the paperwork you repeat: time logs, invoice drafts, and payment reminders. A person still sends the invoice and moves the money.",
     " " + _a("accordio-ai", "Accordio") + " adds time tracking, contracts, invoices, and payments, and the listing includes a free plan."),
]
BIZ_CHOOSE = [
    ("Pricing model",
     "Read the meter before the feature list. Listings show free tiers, per-seat plans, monthly plans sized by conversations or credits, minute bundles, and per-lead fees. The model is often a separate bill.",
     ""),
    ("Integrations",
     "The agent has to reach the apps the job already uses. Look for a CRM, email, a calendar, and MCP support when you want another assistant to call the tool. A tool that cannot see the record will invent one.",
     " " + _a("kiwi", "KIWI") + " covers CRM, email, and calendar on the free plan. " + _a("accordio-ai", "Accordio") + " is an MCP connector for time tracking and invoices."),
    ("Data handling",
     "Ask where customer data is stored, who can delete it, and whether the vendor trains on it. If the listing does not say, treat that as an open question.",
     " " + _a("kiwi", "KIWI") + " says client names and contact details are pseudonymized before a model call."),
    ("Human review",
     "A person approves anything that sends, pays, deletes, or changes a customer record. A sentence in the instructions is not the gate.",
     " " + _a("kiwi", "KIWI") + " waits on outbound email, quotes, and posts. " + _a("aichat-md", "aichat.md") + " adds handover to a person on the Pro plan."),
    ("Setup time",
     "Some tools are a free account the same day. Others take a day or two of setup. Plan the trial around the real setup, not around a demo.",
     " " + _a("aichat-md", "aichat.md") + " says setup takes 24 to 48 hours."),
]
BIZ_TRIAL = [
    ("One job",
     "Pick a single job you already do every week. Drafting replies to the ten questions that repeat, or booking the calls that come in after hours, is one job. Support and sales follow-up are two.",
     ""),
    ("One success measure",
     "Write one number before you start. Of 20 drafts, how many would you send with no rewrite. Or, of the missed calls that week, how many got a booked time without you.",
     ""),
    ("A review step",
     "Put a named person on the calendar for day 7. Keep the agent on that job only if the misses are ones you can accept. Turn that job off if it invented a policy, emailed the wrong person, or booked a time you would not have offered.",
     ""),
]
BIZ_FAQ = [
    ("What is an AI agent for business?",
     "An AI agent for business takes a job you name, decides the next step from the tools you allow, and stops for a person when the step sends, pays, deletes, or changes a customer record. A chatbot mostly answers in a conversation. An automation tool runs a sequence you already wrote."),
    ("How much do AI agents for business cost?",
     "It depends on the meter, and these figures are what the AgentScout listings record. KIWI has a free plan at $0 a month, with 30 credits plus CRM, email, and calendar, and Premium at $35 a month. Lindy shows a free start with $50 in credits and paid plans from $49.99 per user a month. aichat.md lists Starter at $49 a month, Pro at $150, and Scale at $490. CallEez Essential is £19 a month and includes 50 minutes. OpenOutreach hosted service is 10 leads free, then $2 a lead. The model is often a separate bill. Prices change, so read the tool page and the vendor page before you buy."),
    ("Are AI agents safe with customer data?",
     "Not by default. Ask where the data is stored, who can delete it, and whether the vendor trains on it. KIWI says client names and contact details are pseudonymized before a model call. Give the agent a login that can do the job and nothing adjacent, and keep a person on anything that sends or changes a customer record."),
    ("Can a small business use an AI agent without a developer?",
     "Yes. KIWI, Kwern, aichat.md, CallEez, and no-code tools such as Zapier Agents, Lindy, and n8n are built for people who are not writing an agent from scratch. You still have to name the job, connect the apps, and review the work. A code framework is the path only when the agent needs your own runtime."),
    ("What is the difference between an AI agent and a chatbot?",
     "A chatbot answers inside a conversation, usually from a script or a knowledge base. An AI agent chooses a next action and can use other tools, such as email, a CRM, or a calendar. Many products do both. Botpress is a platform for chatbots and agents. Use a chatbot when the job is answering the same questions. Use an agent when the job continues in another app. Use an automation tool when the steps should never vary."),
]
BIZ_STEPS = [(n, t) for n, t, _x in BIZ_JOBS + BIZ_CHOOSE + BIZ_TRIAL]


def _biz_table():
    rows = [
        ("What it does",
         "Works toward a job you name, and chooses the next action from tools you allow.",
         "Answers a person in a chat, usually from articles or a script.",
         "Runs a fixed sequence when a trigger fires."),
        ("Who picks the next step",
         "The agent, inside rules you set.",
         "The conversation path you designed.",
         "You, when you built the flow."),
        ("A person still needed",
         "Before anything that sends, pays, deletes, or changes a customer record.",
         "When the question is outside the articles.",
         "When a step is irreversible."),
        ("Good first job",
         "Repeat work with a few judgment calls, and a low cost if the draft is wrong.",
         "The same questions, over and over.",
         "A trigger plus the same app steps every time."),
        ("How listings tend to charge",
         "Free tier, per seat, per month, per minute, or per lead.",
         "Often per conversation or per seat.",
         "Often per run or per task, or free to run yourself."),
    ]
    body = "".join(
        "<tr>"
        f'<th scope="row">{e(label)}</th>'
        f"<td>{e(agent)}</td><td>{e(chat)}</td><td>{e(auto)}</td>"
        "</tr>"
        for label, agent, chat, auto in rows
    )
    return (
        '<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">Three kinds of tool. Pricing shapes are the ones AgentScout listings use, as of <time datetime="{BIZ_CHECKED}">{BIZ_CHECKED_LABEL}</time>.</caption>'
        "<thead><tr>"
        '<th scope="col">Compare</th><th scope="col">AI agent</th><th scope="col">Chatbot</th><th scope="col">Automation tool</th>'
        "</tr></thead><tbody>"
        + body + "</tbody></table></div></div>"
    )


def _biz_cta(heading):
    return (
        f'<h2 style="font-size:18px;margin:28px 0 8px">{e(heading)}</h2>'
        '<ul class="guide-list">'
        '<li><a href="../categories/business-agents.html">Browse the business agents category</a></li>'
        '<li><a href="../best/ai-business-agents.html">Best AI agents for business teams</a></li>'
        '<li><a href="../submit.html">Submit a tool</a></li>'
        '<li><a href="../newsletter.html">Newsletter, every Wednesday</a></li>'
        "</ul>"
    )


def _biz_body():
    answer = (
        '<p class="lede" style="margin-left:0;text-align:left;max-width:68ch">'
        "AI agents for business take one repetitive job and carry it through: they read the input, pick the next step, and use the tools you connect. "
        "Before you pick one, name the job, name what a person still has to approve, and name the number that will tell you the week worked."
        "</p>"
    )
    costs = (
        '<h2 id="cost" style="font-size:18px;margin:28px 0 8px">What you should expect to pay</h2>'
        '<p style="margin:0 0 12px;max-width:68ch">These figures are copied from AgentScout listings, not from a fresh visit to each vendor. Prices change. Read the tool page, then the vendor page, before you buy.</p>'
        '<ul style="margin:0 0 8px;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        f'<li style="margin:0 0 8px"><strong>Free tier.</strong> {_a("kiwi", "KIWI")} lists a $0 plan with 30 credits a month, plus CRM, email, and calendar, and Premium at $35 a month. {_a("merrows", "Merrows")} lists 100 web chat and email conversations at $0.</li>'
        f'<li style="margin:0 0 8px"><strong>Per seat.</strong> {_a("lindy", "Lindy")} shows a free start with $50 in credits, then paid plans from $49.99 per user a month.</li>'
        f'<li style="margin:0 0 8px"><strong>Per month, by volume.</strong> {_a("aichat-md", "aichat.md")} lists Starter at $49 a month, Pro at $150, and Scale at $490.</li>'
        f'<li style="margin:0 0 8px"><strong>Per minute.</strong> {_a("calleez", "CallEez")} Essential is £19 a month and includes 50 minutes. Pro is £99 a month for 250 minutes.</li>'
        f'<li style="margin:0 0 8px"><strong>Per lead.</strong> {_a("openoutreach", "OpenOutreach")} hosted service is 10 leads free, then $2 a lead. The self-hosted tool is open source.</li>'
        f'<li style="margin:0 0 8px"><strong>Self-host, or a separate model bill.</strong> {_a("n8n", "n8n")} says self-hosting is free, with paid cloud plans at $20 a month and $50 a month, billed annually. {_a("kwern", "Kwern")} runs on your own model key, so the model is billed by that provider. {_a("zapier-agents", "Zapier Agents")} lists a free plan and paid account plans from $19.99 a month.</li>'
        "</ul>"
    )
    checklist = (
        '<h2 id="checklist" style="font-size:18px;margin:28px 0 8px">Checklist</h2>'
        '<ul style="margin:0;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        "<li style=\"margin:0 0 8px\">One job, and it is repetitive, rules-based, and low risk.</li>"
        "<li style=\"margin:0 0 8px\">One success measure, written down before the trial.</li>"
        "<li style=\"margin:0 0 8px\">Anything that sends, pays, deletes, or changes a customer record waits for a named person.</li>"
        "<li style=\"margin:0 0 8px\">Each connected app uses a limited login, not an admin key.</li>"
        "<li style=\"margin:0 0 8px\">You know where customer data goes, and how to delete it, or you have written that down as an open question.</li>"
        "<li style=\"margin:0 0 8px\">A review is on the calendar for day 7.</li>"
        "</ul>"
    )
    faq = '<h2 id="faq" style="font-size:18px;margin:28px 0 8px">FAQ</h2>' + "".join(
        f'<details style="margin:0 0 10px;max-width:68ch"><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">{e(q)}</summary>'
        f'<p style="margin:8px 0 0">{e(a)}</p></details>' for q, a in BIZ_FAQ
    )
    more = (
        '<h2 style="font-size:18px;margin:28px 0 8px">Where to browse</h2>'
        '<ul class="guide-list">'
        '<li><a href="../for/founders.html">AI agents for founders and small businesses</a></li>'
        '<li><a href="../categories/customer-support.html">Customer support category</a></li>'
        '<li><a href="../best/ai-customer-support-agents.html">Best AI customer support agents</a></li>'
        '<li><a href="../tasks/customer-support.html">Customer support tools by task</a></li>'
        '<li><a href="../best/ai-voice-agent-platforms.html">Best AI voice agent platforms</a></li>'
        '<li><a href="../categories/sales-marketing.html">Sales and marketing category</a></li>'
        '<li><a href="../categories/finance-accounting.html">Finance and accounting category</a></li>'
        '<li><a href="../guides/how-to-automate-workflows-with-ai-agents.html">How to automate workflows with AI agents</a></li>'
        f'<li>{_tool_link("kiwi", "KIWI")}</li>'
        f'<li>{_tool_link("aichat-md", "aichat.md")}</li>'
        f'<li>{_tool_link("calleez", "CallEez")}</li>'
        f'<li>{_tool_link("botpress", "Botpress")}</li>'
        "</ul>"
    )
    phone = (
        '<p style="margin:0 0 12px;max-width:68ch">Phone calls fit the same test when the job is repetitive. '
        + _a("calleez", "CallEez")
        + ' answers missed calls and can book a job, and the listing prices it as a bundle of minutes. See the '
        '<a href="../best/ai-voice-agent-platforms.html">voice agent platforms list</a> for more.</p>'
    )
    return (
        f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Guides</a> / {e(BIZ_H1)}</div>'
        '<section class="calm">'
        f'<h1 style="text-align:left" data-pagefind-weight="10">{e(BIZ_H1)}</h1>'
        + answer
        + '<h2 style="font-size:18px;margin:8px 0">Which jobs to hand off first</h2>'
        + '<p style="margin:0 0 12px;max-width:68ch">Start with work that is repetitive, rules-based, and low risk. A wrong draft is annoying. A wrong payment is not.</p>'
        + _ol(BIZ_JOBS)
        + phone
        + '<h2 id="compare" style="font-size:18px;margin:28px 0 8px">Agent, chatbot, or automation tool</h2>'
        + '<p style="margin:0 0 12px;max-width:68ch">The names get used for each other. The split that matters is who picks the next step.</p>'
        + _biz_table()
        + '<h2 style="font-size:18px;margin:28px 0 8px">How to choose</h2>'
        + _ol(BIZ_CHOOSE)
        + costs
        + '<h2 style="font-size:18px;margin:28px 0 8px">Try one job for a week</h2>'
        + _ol(BIZ_TRIAL)
        + _biz_cta("Browse, submit, or subscribe")
        + checklist + faq + more
        + _biz_cta("When you are ready")
        + f'<p class="disclose">Prices and product details were copied from AgentScout listings on <time datetime="{BIZ_CHECKED}">{BIZ_CHECKED_LABEL}</time>. The date on each tool page is when that price was recorded. No vendor paid for a mention.</p>'
        + "</section>"
        + '<span id="pfm" hidden><span data-pagefind-filter="type:Pages"></span>'
        + f'<span data-pagefind-sort="date:{BIZ_CHECKED}"></span><span data-pagefind-meta="type:Pages"></span></span>'
    )


def _biz_ld():
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "HowTo",
                "name": BIZ_H1,
                "description": BIZ_DESC,
                "url": BIZ_CANON,
                "datePublished": BIZ_CHECKED,
                "dateModified": BIZ_CHECKED,
                "step": [
                    {"@type": "HowToStep", "position": i, "name": name, "text": text}
                    for i, (name, text) in enumerate(BIZ_STEPS, 1)
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in BIZ_FAQ
                ],
            },
            {
                "@type": "Article",
                "headline": BIZ_H1,
                "description": BIZ_DESC,
                "url": BIZ_CANON,
                "datePublished": BIZ_CHECKED,
                "dateModified": BIZ_CHECKED,
                "author": {"@type": "Organization", "name": "AgentScout", "url": B},
                "publisher": {"@type": "Organization", "name": "AgentScout", "url": B},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": HUB_CANON},
                    {"@type": "ListItem", "position": 3, "name": BIZ_H1, "item": BIZ_CANON},
                ],
            },
        ],
    }


def _biz_link_existing():
    note_cat = (
        '<p>The cards are the shelf. '
        f'<a href="{BIZ_HREF}">How to choose AI agents for your business</a> '
        "covers which job to hand off first, what the pricing models look like, and how to test one for a week.</p>"
    )
    note_support = (
        "<p>Answering repeat tickets is the usual first job for an agent. "
        f'<a href="{BIZ_HREF}">How to choose AI agents for your business</a> '
        "walks through that choice, the cost, and a one-week test.</p>"
    )
    note_founders = (
        "<p>Before you open every card, read "
        f'<a href="{BIZ_HREF}">how to choose AI agents for your business</a>: '
        "one job, one number for success, and a person on anything that sends or pays.</p>"
    )
    li = f'<li><a href="{BIZ_HREF}">How to choose AI agents for your business</a></li>'
    _ensure(
        "best/ai-business-agents.html",
        li,
        '<li><a href="../categories/sales-marketing.html">Sales &amp; marketing category</a></li>',
        BIZ_SLUG,
    )
    _ensure(
        "best/ai-customer-support-agents.html",
        li,
        '<li><a href="ai-business-agents.html">AI agents for business teams</a></li>',
        BIZ_SLUG,
    )
    _ensure(
        "categories/business-agents.html",
        note_cat,
        '<p class="updated">Updated <time datetime="2026-12-02">December 2, 2026</time></p>',
        BIZ_SLUG,
    )
    _ensure(
        "categories/customer-support.html",
        note_support,
        '<p class="updated">Updated <time datetime="2026-12-01">December 1, 2026</time></p>',
        BIZ_SLUG,
    )
    _ensure(
        "for/founders.html",
        note_founders,
        "27 of them free or with a free tier.</p>",
        BIZ_SLUG,
    )


BR_GUIDE = "guides/how-to-choose-a-browser-for-ai-agents.html"
BR_SLUG = "how-to-choose-a-browser-for-ai-agents"
BR_CANON = B + BR_GUIDE
BR_QUERY = "browser for ai agents"
# 53 chars with the site brand. The owner rule (Dec 1 2026) keeps " · AgentScout".
BR_TITLE = "How to Choose a Browser for AI Agents · AgentScout"
BR_DESC = "A plain guide to a browser for AI agents: when you need one, local versus cloud, browser MCP servers, what they cost, and how to keep logins safe."
BR_H1 = "How to choose a browser for AI agents"
BR_CHECKED = "2026-12-03"
BR_CHECKED_LABEL = "December 3, 2026"
BR_HREF = "../" + BR_GUIDE

# Plain step text is what the HowTo schema repeats. Prices are copied from listings.
BR_NEED = [
    ("Browser, crawler, or API",
     "Use a browser when the page needs a click, a login, or a script to show the content. Use a crawler when you want clean text from pages you already know. Use the site's own API when it offers one.",
     " The crawl guide covers the text path. This page is the live-browser path."),
]
BR_RUN = [
    ("Where it runs",
     "A local browser is the one on your machine. A cloud browser is a hosted session you rent by the hour, by a monthly plan plus extra hours, or by credits. Local is faster to start and keeps logins on your computer. Cloud is how you run many sessions at once.",
     ""),
]
BR_CONNECT = [
    ("Browser MCP server",
     "A browser MCP server is a small program an assistant such as Claude Code or Cursor can call. It opens a browser, clicks, and reads the page. You do not write the browser code yourself.",
     " " + _a("playwright-mcp", "Playwright MCP") + " and " + _a("chrome-devtools-mcp", "Chrome DevTools MCP") + " are two listings that work this way."),
    ("Agent framework",
     "An agent framework is a library your own program uses to drive a browser. The agent decides the next click. You still choose whether that browser is local or hosted.",
     " " + _a("browser-use", "Browser Use") + " and " + _a("stagehand", "Stagehand") + " are the two frameworks this page uses as examples."),
    ("Computer-use agent",
     "A computer-use agent looks at the screen and uses the mouse and keyboard, the way a person would. It can drive a browser, a desktop app, or both. Watch it, because it can click anything it can see.",
     " " + _a("skyvern", "Skyvern") + " is a browser workflow tool that uses computer vision. " + _a("magentic-ui", "MagenticLite") + " is a local agent that checks in before a critical action."),
]
BR_CHOOSE = [
    ("Pricing model",
     "Read the meter before the feature list. Listings show a free self-hosted library, a free hour, a monthly plan plus extra browser hours, or a credit pack. The model is often a separate bill.",
     ""),
    ("Stealth and proxies",
     "A normal browser is enough for sites you are allowed to use while signed in. Reach for a stealth browser or a proxy only when the listing says the tool provides one, and only for work the site allows.",
     " " + _a("browser-use", "Browser Use") + " Cloud's listing mentions stealth browsers, captcha handling, and residential proxies. " + _a("skyvern", "Skyvern") + "'s hosted listing mentions proxies, captcha solving, and two-factor handling."),
    ("Session recording",
     "You need a way to see what the agent did. Some tools let you watch the tab live or replay it. If the listing does not mention a recording, plan to watch the first runs yourself.",
     " " + _a("browseros", "BrowserOS") + " says you can watch agents in parallel tabs live or on a replay."),
    ("Logins",
     "Prefer a browser that is already signed in, or a saved session for one account, over pasting a password into a prompt. Keep that login scoped to the job.",
     " " + _a("playwriter", "Playwriter") + " connects to the Chrome you already use, so the logins are the ones in that browser. " + _a("browseros", "BrowserOS") + " says you can import Chrome logins."),
]
BR_SAFE = [
    ("Review before it acts",
     "A person looks at the screen before a purchase, a send, a post, or a delete. A sentence in the instructions is not the review.",
     " " + _a("magentic-ui", "MagenticLite") + " says it checks in before critical actions, and that the browser session runs in a sandbox. The same listing calls it a research prototype."),
]
BR_FAQ = [
    ("What is the best browser for AI agents?",
     "There is no single best browser for AI agents. Use a local browser such as BrowserOS, Playwright MCP, or Chrome DevTools MCP when the work is on your machine and you want to watch it. Use a cloud browser such as Browserbase, Steel, or Browser Use Cloud when you need many sessions, a proxy, or captcha handling. Use a crawler instead when you only need the text of public pages."),
    ("Do AI agents need a browser?",
     "Not for every job. An agent needs a browser when the page requires a click, a login, or a script before the content appears. A crawler or a site's own API is the better tool when you want text or structured data and the page does not depend on a live session."),
    ("What is a browser MCP server?",
     "A browser MCP server lets an assistant such as Claude Code or Cursor open a browser, click, type, and read the page. Playwright MCP and Chrome DevTools MCP are two listings that do this. The server is the connection. The browser can still be the one on your computer or a hosted session."),
    ("Is a cloud browser better than running one locally?",
     "It is better only when you need scale, a fresh machine for each run, or the proxies and captcha handling a hosted plan lists. A local browser is faster to start, keeps logins on your computer, and has no browser-hour meter. You still pay for the model either way."),
    ("Is browser automation with AI safe?",
     "Not by default. Keep the login scoped to the job, put a person on anything that buys, sends, posts, or deletes, and follow the site's rules. MagenticLite's listing says it checks in before critical actions and runs the browser session in a sandbox. A sentence in the instructions is not that check."),
    ("What is the best cloud browser for AI agents?",
     "Browserbase, Steel and Browser Use Cloud are the cloud browsers in this guide. Browserbase and Steel are pay-as-you-go hosted browsers. Browser Use Cloud starts at $0.02 per browser-hour. Pick the one whose plan matches how many sessions you run."),
    ("What is a cloud browser for AI agents?",
     "A cloud browser for AI agents is a hosted browser an agent rents by the hour, by plan or by credits, instead of running one on your own machine. It is the pick when you need many sessions, a proxy or captcha handling."),
    ("What are the best browser tools for AI agents?",
     "Playwright MCP and Chrome DevTools MCP are the browser MCP servers in this guide. Browser Use, Stagehand and Skyvern are agent libraries and frameworks. BrowserOS is a free open-source browser that runs on your machine. The best one depends on whether the browser runs locally or in the cloud."),
    ("What are the top browser automation tools that reduce costs?",
     "Local tools reduce costs: Playwright MCP, Chrome DevTools MCP and BrowserOS run on your own machine with no browser-hour meter. A cloud browser charges by the hour, by plan or by credits. You still pay for the model either way."),
    ("What are the top browser automation services that scale?",
     "Browserbase, Steel and Browser Use Cloud are the cloud browsers in this guide. They are the pick when you need many sessions, a proxy or captcha handling. A local browser is faster to start and keeps logins on your computer."),
    ("What are the best MCP servers for browser automations for AI agents?",
     "Playwright MCP and Chrome DevTools MCP are the browser MCP servers in this guide. Playwright MCP drives a local browser through structured accessibility snapshots. Chrome DevTools MCP lets a coding agent control and inspect the Chrome already on your computer. See the browser automation MCP servers page for the full list."),
    ("What is an AI agent for browser automation?",
     "An AI agent for browser automation is software that opens a browser, clicks, types and reads the page for you. Browser Use, Stagehand, Skyvern and BrowserOS are the agent tools in this guide. Playwright MCP and Chrome DevTools MCP connect an assistant to a browser instead."),
    ("Where can I find AI tool web browser lists?",
     "The lists are the browsing the web task page, the best AI browser agents page, the free and open-source browser agents page, and the browser and computer-use category. This guide links all four under Where to browse."),
]
BR_STEPS = [(n, t) for n, t, _x in BR_NEED + BR_RUN + BR_CONNECT + BR_CHOOSE + BR_SAFE]


def _br_compare():
    rows = [
        ("What it does",
         "Clicks, types, and signs in on a live page, including pages that stay blank until a script runs.",
         "Fetches pages and returns clean text or structured data for an agent to read.",
         "Returns the data the site already publishes for programs."),
        ("When to pick it",
         "Logins, forms, and pages that need a click before the content appears.",
         "Many public pages you already know, turned into text.",
         "The site offers a documented feed or data interface."),
        ("Speed and cost",
         "Slowest, and a hosted browser often bills hours or credits. A local browser still uses your machine and the model.",
         "Faster and cheaper for bulk reading. A headless browser is the exception, not the default.",
         "Usually the cheapest path, with a rate limit the site sets."),
        ("What you watch",
         "The screen, before anything is bought, sent, or posted.",
         "The text that comes back, because page text can try to instruct the agent.",
         "The fields you asked for, and nothing the interface did not return."),
    ]
    body = "".join(
        "<tr>"
        f'<th scope="row">{e(label)}</th>'
        f"<td>{e(browser)}</td><td>{e(crawler)}</td><td>{e(api)}</td>"
        "</tr>"
        for label, browser, crawler, api in rows
    )
    return (
        '<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">Three ways to read the web. As of <time datetime="{BR_CHECKED}">{BR_CHECKED_LABEL}</time>.</caption>'
        "<thead><tr>"
        '<th scope="col">Compare</th><th scope="col">Browser</th><th scope="col">Crawler</th><th scope="col">API</th>'
        "</tr></thead><tbody>"
        + body + "</tbody></table></div></div>"
    )


def _br_tools():
    # Price and license cells are copied from AgentScout tool pages. A dollar figure
    # that is not on that page is left out.
    rows = [
        ([("browser-use", "Browser Use")],
         "Local library, or a hosted cloud.",
         "Agent library. The cloud listing adds stealth browsers.",
         "The open-source library is free. Cloud browsers from about $0.02 per browser-hour.",
         "MIT."),
        ([("browserbase", "Browserbase")],
         "Cloud.",
         "Hosted browsers for agents.",
         "Free is $0 a month for 1 browser hour, with 15-minute sessions. Developer is $20 a month, then $0.12 per extra browser hour. Startup is $99 a month, then $0.10 per extra browser hour.",
         "Hosted. The listing does not call it open source."),
        ([("steel", "Steel")],
         "Your own machine, or a hosted cloud.",
         "Browser API for agents.",
         "Launch is $0 a month plus usage, with $30 of one-time credits and 10 concurrent sessions. Scale is $250 a month plus usage, with $100 of credits a month and 100 concurrent sessions.",
         "Open source, plus a hosted cloud. The listing does not name the license."),
        ([("skyvern", "Skyvern")],
         "Your own machine, or a hosted cloud.",
         "Workflow agent that uses computer vision.",
         "Free is $0 a month for 5,000 credits. Hobby is $29 a month for 30,000 credits. Pro is $149 a month for 150,000 credits.",
         "AGPL-3.0. The listing says the open-source version can be self-hosted."),
        ([("stagehand", "Stagehand")],
         "Local browser, or Browserbase's cloud.",
         "Agent framework.",
         "Open source. The listing does not state a dollar price.",
         "MIT."),
        ([("playwright-mcp", "Playwright MCP")],
         "Local browser.",
         "Browser MCP server.",
         "Open source. The listing does not state a dollar price.",
         "Apache-2.0."),
        ([("browseros", "BrowserOS")],
         "On your machine.",
         "Agentic browser, plus MCP.",
         "Open source. The listing prices it as free to run locally.",
         "Open source. The listing does not name the license."),
        ([("chrome-devtools-mcp", "Chrome DevTools MCP")],
         "Your live Chrome.",
         "Browser MCP server.",
         "Open source. The listing does not state a dollar price.",
         "Open source. The listing does not name the license."),
    ]
    body = "".join(
        "<tr>"
        f"<th scope=\"row\">{_links(tools)}</th>"
        f"<td>{e(where)}</td><td>{e(how)}</td><td>{e(price)}</td><td>{e(lic)}</td>"
        "</tr>"
        for tools, where, how, price, lic in rows
    )
    return (
        '<div class="cmpwrap"><div class="cmpscroll"><table class="cmptbl">'
        f'<caption class="muted" style="caption-side:bottom;text-align:left;padding:8px 10px;font-size:12.5px">Copied from AgentScout listings on <time datetime="{BR_CHECKED}">{BR_CHECKED_LABEL}</time>. Browserbase, Steel, and Skyvern record an official pricing page checked October 18, 2026. Browser Use states the cloud rate in its price line.</caption>'
        "<thead><tr>"
        '<th scope="col">Tool</th><th scope="col">Where it runs</th><th scope="col">How you connect</th>'
        '<th scope="col">Price the listing records</th><th scope="col">License</th>'
        "</tr></thead><tbody>"
        + body + "</tbody></table></div></div>"
    )


def _br_cta(heading):
    return (
        f'<h2 style="font-size:18px;margin:28px 0 8px">{e(heading)}</h2>'
        '<ul class="guide-list">'
        '<li><a href="../tasks/browsing-the-web.html">Browse the browser automation task page</a></li>'
        '<li><a href="../best/open-source-browser-automation-agents.html">Open-source browser automation agents</a></li>'
        '<li><a href="../submit.html">Submit a tool</a></li>'
        '<li><a href="../newsletter.html">Newsletter, every Wednesday</a></li>'
        "</ul>"
    )


def _br_body():
    answer = (
        '<p class="lede" style="margin-left:0;text-align:left;max-width:68ch">'
        "A browser for AI agents is a real browser the agent can open, click, type, and sign in with, when a plain fetch or a crawl would miss the page. "
        "Three questions decide the pick: where that browser runs, how the agent connects to it, and how you watch what it does before it sends, pays, or posts. "
        "A cloud browser for ai agents is a hosted browser you rent by the hour or by plan, instead of running one on your own machine."
        "</p>"
    )
    need_more = (
        '<p style="margin:0 0 12px;max-width:68ch">Most pages an agent is asked to read do not need a browser. '
        "A product page, a docs site, or a blog can be fetched and turned into text. "
        "That is a crawl. "
        '<a href="../guides/how-to-crawl-websites-for-ai-agents.html">How to crawl websites for AI agents</a> '
        "is the guide for that job, and the "
        '<a href="../tasks/web-scraping.html">web scraping task page</a> '
        "is the list. A browser is the slow, expensive tool you pick when the crawl comes back empty, or when the task is to do something on the page rather than read it.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">Use the site\'s own API when one exists. An order, a ticket, or a search result that the company already publishes for programs should not be clicked through a window. '
        "The browser is for the gap: a login wall, a form, a date picker, a page that stays blank until a script runs, or a checkout you still want a person to confirm.</p>"
    )
    local = (
        '<p style="margin:0 0 12px;max-width:68ch">Start local when you are the only person running the agent, the sites are ones you already use, and you want to see the tab. '
        + _a("browseros", "BrowserOS")
        + " is a free open-source browser that runs on your machine. The listing says you can import Chrome logins, connect Claude Code, Codex, or any MCP agent, and watch agents in parallel tabs live or on a replay. "
        + _a("playwright-mcp", "Playwright MCP")
        + " is Microsoft's Apache-2.0 MCP server. It drives a local browser through structured accessibility snapshots, so a vision model is not required, and the listing says it connects to Claude, Cursor, VS Code, and Codex. "
        + _a("chrome-devtools-mcp", "Chrome DevTools MCP")
        + " lets a coding agent control and inspect the Chrome already on your computer, which fits debugging more than a long unattended run. "
        + _a("playwriter", "Playwriter")
        + " is MIT-licensed and attaches to the Chrome you already have open, so the logins, extensions, and cookies are the ones in that browser.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">'
        + _a("lightpanda", "Lightpanda")
        + " is a different kind of local browser: an AGPL-3.0 headless browser written for agents, not a Chromium fork. The listing says existing Playwright and Puppeteer scripts can connect, quotes the maker's benchmark of lower peak memory than headless Chrome, and also lists a hosted cloud. That cloud has no dollar price on the listing, so none is repeated here. "
        "A local browser is cheap to start because there is no browser-hour bill. You still pay for the computer, and for the model whenever the agent calls one. "
        "It does not grow by itself. Ten parallel checkouts means ten browsers on a machine you operate.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">Move to a cloud browser when the job is many sessions, a fresh machine each time, or a network that is not your home connection. '
        + _a("browserbase", "Browserbase")
        + " is hosted headless browsers for agents. The listing's pricing table, checked October 18, 2026, shows Free at $0 a month for 1 browser hour with 15-minute sessions, Developer at $20 a month and then $0.12 per extra browser hour, and Startup at $99 a month and then $0.10 per extra browser hour. "
        + _a("steel", "Steel")
        + " is an open-source browser API with a hosted cloud. Its table from the same day shows Launch at $0 a month plus usage, with $30 of one-time credits and 10 concurrent sessions, and Scale at $250 a month plus usage, with $100 of credits a month and 100 concurrent sessions. "
        + _a("browser-use", "Browser Use")
        + " can run the library on your machine, or use its cloud. The price line says the library is free and cloud browsers start at about $0.02 per browser-hour. The same listing says the cloud adds stealth browsers, captcha handling, and residential proxies.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">Captchas and proxies are a cloud feature only when the listing says so. Do not assume every hosted browser includes them. '
        "Sessions are the other split. A local browser can keep the login you already have. A cloud session often starts blank, and the free Browserbase plan caps a session at 15 minutes, so a long task has to save state or sign in again. "
        "Scale follows the meter: Steel states concurrent sessions, Browserbase states extra browser hours, and a local laptop states whatever that laptop can hold.</p>"
    )
    connect = (
        '<p style="margin:0 0 12px;max-width:68ch">The connection is separate from where the browser runs. The same cloud browser can sit behind an MCP server, a library, or a computer-use agent. Pick the connection from the tool you already use to talk to the agent.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">A browser MCP server is the path for Claude Code, Cursor, and similar assistants. You add the server, and the assistant can open pages without you shipping a browser program. '
        "See the "
        '<a href="../mcp/browser-automation-mcp-servers.html">browser automation MCP servers list</a> '
        "for the ones AgentScout ranks. Playwright MCP is the general one: it clicks and reads through the page's accessibility tree. Chrome DevTools MCP is the one for inspecting a live Chrome session, including performance. "
        "BrowserOS is the whole browser, and its listing says an MCP agent can connect to it.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">An agent framework is the path when you are writing the agent. '
        + _a("stagehand", "Stagehand")
        + " is Browserbase's MIT-licensed framework. The listing says it runs a local browser or Browserbase's cloud, mixes ordinary browser steps with natural-language actions, and can sign in once and keep the session. "
        "Browser Use is the other common library: an MIT-licensed agent that runs locally with any model, with the cloud as an add-on. "
        "Neither framework removes the need to watch the first runs.</p>"
        '<p style="margin:0 0 12px;max-width:68ch">A computer-use agent does not have to be a browser product. It sees the screen and moves the pointer. That can drive a browser, a desktop app, or both, which is useful when the work leaves the browser and dangerous when the agent can click a window you did not intend. '
        + _a("skyvern", "Skyvern")
        + " stays in the browser: the listing describes language models and computer vision for workflows on sites it has not seen, a hosted cloud with proxies, captcha solving, and two-factor handling, and an open-source version you can self-host under AGPL-3.0. "
        "MagenticLite is the local computer-use example on this page, because the listing is explicit about a check-in before critical actions.</p>"
    )
    choose = (
        '<p style="margin:0 0 12px;max-width:68ch">These figures are copied from AgentScout listings, not from a fresh visit to each vendor. Prices change. Read the tool page, then the vendor page, before you buy.</p>'
        '<ul style="margin:0 0 8px;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        f'<li style="margin:0 0 8px"><strong>Per browser hour.</strong> {_a("browser-use", "Browser Use")} states cloud browsers from about $0.02 per browser-hour, with the library free. {_a("browserbase", "Browserbase")} includes 1 browser hour on the free plan, then bills extra hours at $0.12 on Developer and $0.10 on Startup.</li>'
        f'<li style="margin:0 0 8px"><strong>Monthly plan plus usage.</strong> {_a("steel", "Steel")} Launch is $0 a month plus usage. Scale is $250 a month plus usage. The credits and the concurrent-session caps are in the table below.</li>'
        f'<li style="margin:0 0 8px"><strong>Credits.</strong> {_a("skyvern", "Skyvern")} lists 5,000 credits on the free plan, 30,000 on Hobby at $29 a month, and 150,000 on Pro at $149 a month. {_a("anchor-action-index", "Anchor Action Index")} records Anchor Browser plans: Free with 5 credits a month, and Starter at $50 a month for 50 credits, then $1.00 per credit. Those Anchor figures were checked October 18, 2026.</li>'
        f'<li style="margin:0 0 8px"><strong>Free to run yourself.</strong> {_a("stagehand", "Stagehand")}, {_a("playwright-mcp", "Playwright MCP")}, {_a("browseros", "BrowserOS")}, {_a("playwriter", "Playwriter")}, and {_a("chrome-devtools-mcp", "Chrome DevTools MCP")} do not state a dollar price. You pay for the machine and, where the agent calls one, the model. Lightpanda\'s hosted cloud is listed and not priced.</li>'
        "</ul>"
        '<p style="margin:0 0 12px;max-width:68ch">No listing copied for this page states a per-minute browser rate, so that meter is left out. If a vendor page shows one later, trust that page over this guide.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">Stealth and proxies are not a default. Browser Use Cloud and Skyvern\'s hosted plan are the two listings here that say they handle captchas, and both mention proxies. Use them for work the site allows. A stealth browser pointed at a site that forbids automation is still a broken rule, just a harder one to notice.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">Session recording and saved logins solve different problems. A recording lets you see what the agent clicked after the run. BrowserOS is the listing that says you can watch live or replay. A saved session lets the agent skip the password next time. Stagehand\'s listing describes signing in once and keeping the session. Playwriter and BrowserOS can use logins that already exist in a browser you control. A saved session for a shared admin account is the wrong scope: make a login that can do the job and nothing adjacent.</p>'
    )
    safety = (
        '<p style="margin:0 0 12px;max-width:68ch">A browser agent can do anything the signed-in person can do. That is the point, and it is the risk. Scope the account before you connect it. A mailbox that can read one folder is a different login from one that can send as the company. A store account that can view orders is a different login from one that can buy.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">Put a person on the step that spends money, sends a message, posts in public, or deletes a record. Watch the screen, or the replay, for that step. MagenticLite is one listing that builds the pause in: it checks in before critical actions, and the browser session sits in a sandbox so the agent does not reach the rest of the machine unless you allow it. The same page calls the project a research prototype, so treat the pause as a pattern to copy, not as a guarantee.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">Respect the site. Read its terms and its robots file before you automate it. A login you were given for your own account is not permission to scrape the whole product, create accounts, or hammer a form. If the site offers an API, use that. If you are unsure whether the automation is allowed, do not run it.</p>'
    )
    checklist = (
        '<h2 id="checklist" style="font-size:18px;margin:28px 0 8px">Checklist</h2>'
        '<ul style="margin:0;padding-left:1.2em;line-height:1.55;max-width:68ch">'
        "<li style=\"margin:0 0 8px\">The job needs a click, a login, or a script. Otherwise use a crawler or an API.</li>"
        "<li style=\"margin:0 0 8px\">Local or cloud is chosen, and you know which meter applies.</li>"
        "<li style=\"margin:0 0 8px\">The connection matches the agent you already use: an MCP server, a framework, or a computer-use agent.</li>"
        "<li style=\"margin:0 0 8px\">You can watch the run, live or on a replay, before it buys, sends, or posts.</li>"
        "<li style=\"margin:0 0 8px\">The login can do the job and nothing adjacent.</li>"
        "<li style=\"margin:0 0 8px\">The site's rules allow the automation, or you are not running it.</li>"
        "</ul>"
    )
    faq = '<h2 id="faq" style="font-size:18px;margin:28px 0 8px">FAQ</h2>' + "".join(
        f'<details style="margin:0 0 10px;max-width:68ch"><summary style="cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center">{e(q)}</summary>'
        f'<p style="margin:8px 0 0">{e(a)}</p></details>' for q, a in BR_FAQ
    )
    more = (
        '<h2 style="font-size:18px;margin:28px 0 8px">Where to browse</h2>'
        '<ul class="guide-list">'
        '<li><a href="../tasks/browsing-the-web.html">AI agents for browsing the web</a></li>'
        '<li><a href="../best/ai-browser-agents.html">Best AI browser agents</a></li>'
        '<li><a href="../best/open-source-browser-automation-agents.html">Best open-source browser automation agents</a></li>'
        '<li><a href="../s/open-source-browser-agents.html">Free and open-source browser agents</a></li>'
        '<li><a href="../categories/browser-computer-use.html">Browser and computer-use category</a></li>'
        '<li><a href="../mcp/browser-automation-mcp-servers.html">Browser automation MCP servers</a></li>'
        '<li><a href="../guides/how-to-crawl-websites-for-ai-agents.html">How to crawl websites for AI agents</a></li>'
        '<li><a href="../tasks/web-scraping.html">Web scraping tools by task</a></li>'
        f'<li>{_tool_link("browser-use", "Browser Use")}</li>'
        f'<li>{_tool_link("browserbase", "Browserbase")}</li>'
        f'<li>{_tool_link("playwright-mcp", "Playwright MCP")}</li>'
        f'<li>{_tool_link("browseros", "BrowserOS")}</li>'
        "</ul>"
    )
    return (
        f'<div class="crumb"><a href="../">AgentScout</a> / <a href="./">Guides</a> / {e(BR_H1)}</div>'
        '<section class="calm">'
        f'<h1 style="text-align:left" data-pagefind-weight="10">{e(BR_H1)}</h1>'
        + answer
        + '<h2 style="font-size:18px;margin:8px 0">Do you need a browser at all</h2>'
        + need_more
        + _ol(BR_NEED)
        + _br_compare()
        + '<h2 style="font-size:18px;margin:28px 0 8px">Local browser or cloud browser</h2>'
        + local
        + _ol(BR_RUN)
        + '<h2 style="font-size:18px;margin:28px 0 8px">How the agent connects</h2>'
        + connect
        + _ol(BR_CONNECT)
        + _br_cta("Browse the lists, or send us a tool")
        + '<h2 style="font-size:18px;margin:28px 0 8px">How to choose</h2>'
        + choose
        + _ol(BR_CHOOSE)
        + '<h2 style="font-size:18px;margin:28px 0 8px">Keep it safe</h2>'
        + safety
        + _ol(BR_SAFE)
        + checklist
        + '<h2 id="compare" style="font-size:18px;margin:28px 0 8px">A short comparison</h2>'
        + '<p style="margin:0 0 12px;max-width:68ch">Eight tools with enriched AgentScout pages. The price column is the listing, not a ranking.</p>'
        + _br_tools()
        + faq
        + more
        + _br_cta("When you are ready")
        + f'<p class="disclose">Prices and product details were copied from AgentScout listings on <time datetime="{BR_CHECKED}">{BR_CHECKED_LABEL}</time>. Browserbase, Steel, Skyvern, and Anchor record a pricing page checked October 18, 2026. No vendor paid for a mention.</p>'
        + "</section>"
        + '<span id="pfm" hidden><span data-pagefind-filter="type:Pages"></span>'
        + f'<span data-pagefind-sort="date:{BR_CHECKED}"></span><span data-pagefind-meta="type:Pages"></span></span>'
    )


def _br_ld():
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "HowTo",
                "name": BR_H1,
                "description": BR_DESC,
                "url": BR_CANON,
                "datePublished": BR_CHECKED,
                "dateModified": BR_CHECKED,
                "step": [
                    {"@type": "HowToStep", "position": i, "name": name, "text": text}
                    for i, (name, text) in enumerate(BR_STEPS, 1)
                ],
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in BR_FAQ
                ],
            },
            {
                "@type": "Article",
                "headline": BR_H1,
                "description": BR_DESC,
                "url": BR_CANON,
                "datePublished": BR_CHECKED,
                "dateModified": BR_CHECKED,
                "author": {"@type": "Organization", "name": "AgentScout", "url": B},
                "publisher": {"@type": "Organization", "name": "AgentScout", "url": B},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": HUB_CANON},
                    {"@type": "ListItem", "position": 3, "name": BR_H1, "item": BR_CANON},
                ],
            },
        ],
    }


def _br_link_existing():
    note_task = (
        '<p>The list is the shelf. '
        f'<a href="{BR_HREF}">How to choose a browser for AI agents</a> '
        "covers when you need a real browser, local versus cloud, and how a browser MCP server connects.</p>"
    )
    note_os = (
        '<p>Free and open source is one part of the choice. '
        f'<a href="{BR_HREF}">How to choose a browser for AI agents</a> '
        "covers local versus cloud browsers, browser MCP servers, and how to keep logins safe.</p>"
    )
    note_mcp = (
        '<p>A browser MCP server is one way to connect. '
        f'<a href="{BR_HREF}">How to choose a browser for AI agents</a> '
        "also covers when you need a browser at all, and local versus cloud.</p>"
    )
    li = f'<li><a href="{BR_HREF}">How to choose a browser for AI agents</a></li>'
    _ensure(
        "tasks/browsing-the-web.html",
        note_task,
        '<p class="tcount"',
        BR_SLUG,
        before=True,
    )
    _ensure(
        "best/ai-browser-agents.html",
        li,
        '<li><a href="../tasks/computer-use.html">Controlling a computer</a></li>',
        BR_SLUG,
    )
    _ensure(
        "best/open-source-browser-automation-agents.html",
        li,
        '<li><a href="../tasks/computer-use.html">Controlling a computer</a></li>',
        BR_SLUG,
    )
    _ensure(
        "s/open-source-browser-agents.html",
        note_os,
        '<h2 style="font-size:18px;margin:28px 0 6px">What browser agents are for</h2>',
        BR_SLUG,
        before=True,
    )
    _ensure(
        "mcp/browser-automation-mcp-servers.html",
        note_mcp,
        "ranked.</p>",
        BR_SLUG,
    )


def _hub_body():
    # Two short paragraphs plus one pointer. The hub was under the thin-content
    # gate (about 68 words in main). The prose stays in the same calm section.
    return (
        '<div class="crumb"><a href="../">AgentScout</a> / Guides</div>'
        '<section class="calm">'
        '<h1 style="text-align:left" data-pagefind-weight="10">How-to guides</h1>'
        '<p class="lede" style="margin-left:0;text-align:left;max-width:68ch">These how-to guides are for owners and builders who need to choose a tool, not collect a list of names. Each one answers one decision in plain language, says what was checked, and leaves out a price or a claim that was not on a listing.</p>'
        '<p style="margin:0 0 12px;max-width:68ch">Choosing AI agents for a business covers the first job to hand off, what the listings charge, and a one-week test before you commit. Browsers for agents covers when you need a live browser, the split between a local browser and a cloud browser, and how a browser MCP server connects to an assistant such as Claude or Cursor. Crawling sites for agents covers turning pages into text a model can read, and when a crawl is the wrong tool. Automating workflows covers which steps should stay rules, which steps can use an agent, and how to keep a person on anything that sends, pays, or deletes.</p>'
        '<p style="margin:0 0 16px;max-width:68ch">If a tool you use is missing, <a href="../submit.html">submit it</a>. To look across the rest of the directory, <a href="../categories/">browse categories</a>.</p>'
        '<ul class="guide-list">'
        + "".join(f'<li><a href="{g["slug"]}.html">{e(g["h1"])}</a></li>' for g in GUIDES)
        + "</ul>"
        '<h2 style="font-size:18px;margin:28px 0 8px">Elsewhere on AgentScout</h2>'
        '<ul class="guide-list">'
        '<li><a href="../best/">Best lists</a></li>'
        '<li><a href="../compare/">Comparisons</a></li>'
        '<li><a href="../s/">Popular lists</a></li>'
        '</ul>'
        "</section>"
        '<span id="pfm" hidden><span data-pagefind-filter="type:Pages"></span>'
        '<span data-pagefind-sort="date:2026-12-03"></span><span data-pagefind-meta="type:Pages"></span></span>'
    )


def _hub_ld():
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": "How-to guides · AgentScout",
                "description": HUB_DESC,
                "url": HUB_CANON,
                "isPartOf": {"@type": "WebSite", "name": "AgentScout", "url": B},
                "hasPart": [{"@type": "HowTo", "name": g["h1"], "url": g["canon"]} for g in GUIDES],
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "AgentScout", "item": B},
                    {"@type": "ListItem", "position": 2, "name": "Guides", "item": HUB_CANON},
                ],
            },
        ],
    }


def _finish(html, path):
    import build_tasks
    import ga4
    if 'name="robots"' not in html:
        html = html.replace(
            '<link rel="canonical"',
            '<meta name="robots" content="index, follow">\n<link rel="canonical"',
            1,
        )
    html = html.replace('<main class="wrap">', '<main class="wrap" data-pagefind-body>', 1)
    depth = "../" * path.count("/")
    html = build_tasks.ensure_shared_scripts(path, html, depth)
    html = ga4.apply(html, path)
    sibling = open("compare/n8n-vs-make.html", encoding="utf-8").read()
    nav = re.search(r"<nav\b.*?</nav>", sibling, re.S).group(0)
    foot = re.search(r"<footer\b.*?</footer>", sibling, re.S).group(0)
    html = re.sub(r"<nav\b.*?</nav>", lambda m: nav, html, count=1, flags=re.S)
    html = re.sub(r"<footer\b.*?</footer>", lambda m: foot, html, count=1, flags=re.S)
    return html


def _check_lengths(title, desc, h1, query, max_title=60):
    if len(title) > max_title:
        raise SystemExit(f"guide title is {len(title)} chars")
    if len(desc) > 156:
        raise SystemExit(f"guide description is {len(desc)} chars")
    q = query.lower()
    if q not in title.lower() or q not in h1.lower() or q not in desc.lower():
        raise SystemExit("target query missing from title, H1, or description")


def _ensure(path, snippet, anchor, slug, before=False, fallbacks=()):
    """Add one contextual link. A later rebuild that already emits the href is left alone.

    fallbacks are tried when the preferred anchor is not on the page yet. A full
    site build writes task and list pages before build_fresh and build_aeo, so
    <p class="updated"> and <!--/ci:aeo--> are absent on the first pass.
    """
    if not os.path.exists(path):
        return
    s = open(path, encoding="utf-8").read()
    if f"guides/{slug}.html" in s:
        return
    choices = [(anchor, before)] + [fb if isinstance(fb, tuple) else (fb, before) for fb in fallbacks]
    hit = next(((a, b) for a, b in choices if a in s), None)
    if not hit:
        raise SystemExit(f"guide link anchor missing in {path}")
    found, place_before = hit
    repl = snippet + found if place_before else found + snippet
    open(path, "w", encoding="utf-8").write(s.replace(found, repl, 1))


def _link_existing():
    note_free = (
        '<p>A free plan and a fit are different questions. '
        f'<a href="{HREF}">How to automate workflows with AI agents</a> '
        "maps which tool type fits, including the ones you can run without a hosted meter.</p>"
    )
    note_os = (
        "<p>Self-hosting is one part of the choice. "
        f'<a href="{HREF}">How to automate workflows with AI agents</a> '
        "shows which engines you can run yourself, and which approval and pricing models stay on a hosted plan.</p>"
    )
    note_cmp = (
        "<p>Approval gates and long waits are where these two split from the rest of the field. "
        f'<a href="{HREF}">How to automate workflows with AI agents</a> '
        "maps that against Zapier, Make, code frameworks, and durable engines.</p>"
    )
    note_n8n = (
        '<p style="margin:-12px 0 28px">If you are choosing n8n against Zapier, Make, or a code runtime, read '
        f'<a href="{HREF}">how to automate workflows with AI agents</a>.</p>'
    )
    _ensure("s/free-ai-workflow-automation-tools.html", note_free, "<!--/ci:aeo-->", SLUG)
    _ensure("s/open-source-workflow-automation-tools.html", note_os, "<!--/ci:aeo-->", SLUG)
    _ensure("compare/n8n-vs-make.html", note_cmp, '<p class="linkpile-label">Related</p>', SLUG, before=True)
    _ensure("compare/n8n-vs-zapier-agents.html", note_cmp, '<p class="linkpile-label">Related</p>', SLUG, before=True)
    _ensure(
        "best/no-code-ai-agent-builders.html",
        f'<li><a href="{HREF}">How to automate workflows with AI agents</a></li>',
        '<li><a href="../tasks/automating-workflows.html">Automating workflows</a></li>',
        SLUG,
    )
    _ensure(
        "tools/n8n.html",
        note_n8n,
        'Official site: <a href="https://n8n.io" target="_blank" rel="noopener noreferrer">n8n.io</a>.</p>',
        SLUG,
    )


def _crawl_link_existing():
    note_tasks = (
        "<p>Before you pick a tool, decide the output and the scope. "
        f'<a href="{CRAWL_HREF}">How to crawl websites for AI agents</a> '
        "walks through the eight steps, from output format to the recrawl plan.</p>"
    )
    note_free = (
        "<p>Free is one part of the choice. "
        f'<a href="{CRAWL_HREF}">How to crawl websites for AI agents</a> '
        "shows which crawlers you can run yourself, and which pricing and license models stay on a hosted plan.</p>"
    )
    note_mcp = (
        "<p>An MCP server is how the crawl reaches the agent. "
        f'<a href="{CRAWL_HREF}">How to crawl websites for AI agents</a> '
        "shows which MCP servers fit which job, and when a search API fits better.</p>"
    )
    note_firecrawl = (
        '<p style="margin:-12px 0 28px">If you are choosing Firecrawl against Crawl4AI or a local library, read '
        f'<a href="{CRAWL_HREF}">how to crawl websites for AI agents</a>.</p>'
    )
    note_crawl4ai = (
        '<p style="margin:-12px 0 28px">If you are choosing Crawl4AI against Firecrawl or a hosted API, read '
        f'<a href="{CRAWL_HREF}">how to crawl websites for AI agents</a>.</p>'
    )
    _ensure("tasks/web-scraping.html", note_tasks, '<p class="updated">', CRAWL_SLUG, before=True,
            fallbacks=('<p class="tcount"',))
    _ensure("tasks/browsing-the-web-web-scraping.html", note_tasks, '<p class="updated">', CRAWL_SLUG, before=True,
            fallbacks=('<div class="grid">',))
    _ensure("s/free-ai-web-scraping-tools.html", note_free, "<!--/ci:aeo-->", CRAWL_SLUG,
            fallbacks=(("<ol", True),))
    _ensure("mcp/web-search-and-scraping-mcp-servers.html", note_mcp, "<!--/ci:aeo-->", CRAWL_SLUG,
            fallbacks=(("<ol", True),))
    _ensure(
        "tools/firecrawl.html",
        note_firecrawl,
        'Official site: <a href="https://firecrawl.dev" target="_blank" rel="noopener noreferrer">firecrawl.dev</a>.</p>',
        CRAWL_SLUG,
    )
    _ensure(
        "tools/crawl4ai.html",
        note_crawl4ai,
        'Official site: <a href="https://crawl4ai.com/" target="_blank" rel="noopener noreferrer">crawl4ai.com</a>.</p>',
        CRAWL_SLUG,
    )


def _sitemap(urls):
    """urls is a list of (canonical URL, lastmod) pairs. Only missing URLs are added."""
    path = "sitemap.xml"
    if not os.path.exists(path):
        return
    sm = open(path, encoding="utf-8").read()
    block = ""
    for u, lastmod in urls:
        if u not in sm:
            block += f"  <url><loc>{u}</loc><lastmod>{lastmod}</lastmod></url>\n"
    if block:
        sm = sm.replace("</urlset>", block + "</urlset>")
    # The guides index changes when a guide is added. Keep its lastmod on that day.
    hub_day = max(day for _u, day in urls)
    sm2, n = re.subn(
        rf"(<loc>{re.escape(HUB_CANON)}</loc><lastmod>)[^<]*(</lastmod>)",
        rf"\g<1>{hub_day}\2",
        sm,
        count=1,
    )
    if n:
        sm = sm2
    if sm != open(path, encoding="utf-8").read():
        open(path, "w", encoding="utf-8").write(sm)


GUIDES = [
    {"slug": SLUG, "guide": GUIDE, "canon": CANON, "title": TITLE, "desc": DESC, "h1": H1,
     "query": QUERY, "checked": CHECKED, "body": _body, "ld": _ld, "links": _link_existing},
    {"slug": CRAWL_SLUG, "guide": CRAWL_GUIDE, "canon": CRAWL_CANON, "title": CRAWL_TITLE,
     "desc": CRAWL_DESC, "h1": CRAWL_H1, "query": CRAWL_QUERY, "checked": CRAWL_CHECKED,
     "body": _crawl_body, "ld": _crawl_ld, "links": _crawl_link_existing, "max_title": 65},
    {"slug": BIZ_SLUG, "guide": BIZ_GUIDE, "canon": BIZ_CANON, "title": BIZ_TITLE,
     "desc": BIZ_DESC, "h1": BIZ_H1, "query": BIZ_QUERY, "checked": BIZ_CHECKED,
     "body": _biz_body, "ld": _biz_ld, "links": _biz_link_existing, "max_title": 65},
    {"slug": BR_SLUG, "guide": BR_GUIDE, "canon": BR_CANON, "title": BR_TITLE,
     "desc": BR_DESC, "h1": BR_H1, "query": BR_QUERY, "checked": BR_CHECKED,
     "body": _br_body, "ld": _br_ld, "links": _br_link_existing, "max_title": 65},
]


def pages():
    """Write every guide in GUIDES plus the guides hub. Return canonical URLs for the sitemap."""
    for g in GUIDES:
        _check_lengths(g["title"], g["desc"], g["h1"], g["query"], max_title=g.get("max_title", 60))
    os.makedirs("guides", exist_ok=True)
    hub_title = "How-to guides · AgentScout"
    hub_desc = HUB_DESC
    urls = []
    for g in GUIDES:
        html = _finish(X.shell("../", g["title"], g["desc"], g["canon"], g["body"](), g["ld"]()), g["guide"])
        open(g["guide"], "w", encoding="utf-8").write(html)
        urls.append(g["canon"])
    hub = _finish(X.shell("../", hub_title, hub_desc, HUB_CANON, _hub_body(), _hub_ld()), HUB)
    open(HUB, "w", encoding="utf-8").write(hub)
    for g in GUIDES:
        g["links"]()
    urls.append(HUB_CANON)
    print("guides:", len(urls), "pages")
    return urls


if __name__ == "__main__":
    import atexit
    atexit._clear()  # importing build_extras registers site-wide exit hooks
    urls = pages()
    lastmod = {g["canon"]: g["checked"] for g in GUIDES}
    lastmod[HUB_CANON] = max(lastmod.values())
    _sitemap([(u, lastmod.get(u, CHECKED)) for u in urls])
    import build_seo
    build_seo.llms_extra()
