"""Buyer-intent copy for list pages (Dec 3 2026).

Quick answers name a job from our own listings. The stars table stays.
Best-for tags drop keyword guesses that do not match the listing
(for example "voice & phone calls" from "phone home", "LLM calls",
"the site calls", or the letters inside "invoice").
FAQ answers are plain text so the visible paragraph and the FAQPage
JSON-LD are the same words.
"""
import html
import os
import re

e = html.escape
OS = {"Open source", "Open source + cloud", "Open weights", "Open standard"}
_CORRECTIONS = {}

_CODE = re.compile(r"cod|IDE|PR|ticket|repo|program")
_FLOW = re.compile(r"workflow|automation|automate|Zapier|apps")
_BANNED = re.compile(
    r"\b(hand-tested|personally reviewed|fully automated)\b|\btested\b|https?://|\bwww\.",
    re.I,
)


def _blob(x):
    return f"{x.get('name') or ''} {x.get('description') or ''} {x.get('category') or ''}"


_VOICE_REAL = re.compile(
    r"\bvoice (?:agent|ai|bot|assistant|call|platform|model|chat|note|input|over|clon)\w*\b|"
    r"\bvoiceover\b|"
    r"\bphone (?:agent|call|bot|system|line)s?\b|"
    r"\b(?:inbound|outbound|telephone) calls?\b|"
    r"\bcall center\b|"
    r"\btext-to-speech\b|\bspeech-to-text\b|\bTTS\b|"
    r"\breal[- ]time (?:voice|speech)\b",
    re.I,
)


def _voice_supported(x, blob):
    """Keep the voice tag only when the listing actually describes voice or phone calls.
    The keyword rule also matches invoice, phone home, LLM calls, and 'the site calls'."""
    if (x.get("category") or "") == "voice":
        return True
    return bool(_VOICE_REAL.search(blob or ""))


def _code_supported(x, blob):
    if (x.get("category") or "") == "coding":
        return True
    for match in _CODE.finditer(blob):
        frag = match.group(0)
        start = match.start()
        low = blob[max(0, start - 8):match.end() + 10].lower()
        if frag.lower() == "cod":
            span = blob[max(0, start - 3):start + 6].lower()
            if "cloud" in span or "no-code" in low or "nocode" in low or "encode" in low:
                continue
            word = blob[start:start + 12].lower()
            if word.startswith(("code", "coding", "coder")):
                return True
            continue
        if frag.lower() == "repo":
            if re.search(r"repository is|the repository", low):
                continue
            return True
        if frag == "IDE":
            return True
        if frag.lower() == "program":
            if re.search(r"programmer|programming|write code|\bcoding\b", blob, re.I):
                return True
            continue
        if frag.lower() in ("ticket",) or frag == "PR":
            return True
    return False


def _flow_supported(blob):
    for match in _FLOW.finditer(blob):
        if match.group(0).lower() == "apps":
            continue
        return True
    return False


def _kept_tags(x):
    blob = _blob(x)
    kept = []
    for tag in x.get("use_cases") or []:
        if tag == "voice & phone calls" and not _voice_supported(x, blob):
            continue
        if tag == "write code" and not _code_supported(x, blob):
            continue
        if tag == "automate workflows" and not _flow_supported(blob):
            continue
        kept.append(tag)
    return kept


def best_for_label(x):
    """Best-for cell. Category fixes are the ones a buyer would quote."""
    cat = x.get("category") or ""
    if cat in ("no-code builders", "app builders"):
        label = "build an agent without code"
    elif cat == "evals & observability":
        label = "monitor & evaluate agents"
    elif cat == "voice":
        rest = [tag for tag in _kept_tags(x) if tag != "voice & phone calls"]
        label = ", ".join((["voice & phone calls"] + rest)[:2])
    else:
        kept = _kept_tags(x)
        label = ", ".join(kept[:2]) or cat or "this job"
    old = ", ".join((x.get("use_cases") or [])[:2]) or cat
    slug = x.get("slug") or ""
    if slug and old != label:
        _CORRECTIONS[slug] = (x.get("name") or slug, old, label)
    return label


def corrections():
    return dict(_CORRECTIONS)


def _join(names):
    names = [name for name in names if name]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + " and " + names[-1]


def _words(text):
    return len(re.findall(r"\S+", text or ""))


def _pick_key(x):
    feat = 0 if x.get("featured") else 1
    ready = 0 if x.get("audience") == "ready to use" else 1
    mat = 0 if str(x.get("maturity") or "").startswith("Mature") else 1
    stars = -(x.get("github_stars") or 0)
    return (feat, ready, mat, stars, (x.get("name") or "").lower())


def intent_picks(rows, limit=4):
    """One tool per best-for label, featured and ready-to-use before stars."""
    groups = []
    bucket = {}
    for x in rows:
        lab = best_for_label(x)
        if lab not in bucket:
            bucket[lab] = []
            groups.append(lab)
        bucket[lab].append(x)
    picks = []
    for lab in groups:
        if len(picks) >= limit:
            break
        picks.append((sorted(bucket[lab], key=_pick_key)[0], lab))
    if len(picks) < 3 and groups:
        lab = groups[0]
        for x in sorted(bucket[lab], key=_pick_key):
            if all(x.get("slug") != got.get("slug") for got, _lab in picks):
                picks.append((x, lab))
            if len(picks) >= 3:
                break
    return picks[:5]


def _fit(text):
    text = " ".join((text or "").split())
    if _words(text) > 70:
        text = " ".join(text.split()[:70]).rstrip(" ,;:") + "."
    fillers = (
        "Read each listing before you choose.",
        "Picks are based on what each maker states.",
    )
    for line in fillers:
        if _words(text) >= 40:
            break
        if line not in text:
            text = f"{text} {line}"
    return " ".join(text.split())


def generic_quick(rows, ranked_by_stars):
    picks = intent_picks(rows, 4)
    how = "GitHub stars on each listing" if ranked_by_stars else "listing maturity, then GitHub stars"
    if not picks:
        return _fit(
            "Picked from our listings by the job each maker states. "
            f"The table stays ranked by {how}. Pricing is what each maker states. "
            "No vendor paid for a position."
        )
    order = []
    bucket = {}
    for x, lab in picks:
        if lab not in bucket:
            bucket[lab] = []
            order.append(lab)
        bucket[lab].append(x.get("name") or "")
    parts = [f"{_join(bucket[lab])} for {lab}" for lab in order]
    text = (
        f"Picked from our listings: {_join(parts)}. "
        f"The table stays ranked by {how}. Pricing is what each maker states. "
        "No vendor paid for a position."
    )
    if _words(text) > 70:
        names = _join([x.get("name") or "" for x, _lab in picks[:4]])
        text = (
            f"Picked from our listings: {names}. "
            f"Each name is a job fit from the listing, and the table stays ranked by {how}. "
            "Pricing is what each maker states. No vendor paid for a position."
        )
    return _fit(text)


_VOICE_QA = (
    "For most teams, the main choice is between hosted voice agent platforms such as Vapi, Retell AI, "
    "Synthflow and Bland AI, and open-source frameworks such as Pipecat and LiveKit Agents that you run yourself. "
    "Hosted platforms get you a working phone agent fastest. Frameworks give you more control over cost and data. "
    "Pricing below is what each maker states. No vendor paid for a position."
)
_NOCODE_QA = (
    "If you don't want to write code, start with a visual builder: n8n, Make and Gumloop for workflow-style agents, "
    "Lindy and Relevance AI for business assistants, and Dify or Langflow if you want an open-source option you can host yourself. "
    "Pricing below is what each maker states. No vendor paid for a position."
)
_OBS_QA = (
    "Agent observability tools record what your agent did so you can find failures and score answers. "
    "Common picks in our listings are Langfuse, LangSmith, Arize Phoenix, Helicone, Braintrust and MLflow. "
    "Langfuse, Arize Phoenix and MLflow are listed as open source, so you can run them yourself. "
    "No vendor paid for a position."
)
_CURSOR_QA = (
    "The closest alternatives are Windsurf for an AI editor, GitHub Copilot for an AI pair programmer, "
    "Claude Code for agent work in the terminal, Cline as an open-source add-on for the editor you already use, "
    "and Zed for a high-performance editor. Pricing below is what each maker states. No vendor paid for a position."
)
_PHONE_QA = (
    "An AI call agent answers or places phone calls for you: it takes bookings, answers common questions and passes "
    "callers to a person when needed. Popular picks in our listings include Vapi, Retell AI, Synthflow and Bland AI "
    "for hosted phone agents, and Pipecat for teams that want to build their own. No vendor paid for a position."
)

_CURATED_QA = {
    "best/ai-voice-agent-platforms.html": _VOICE_QA,
    "best/no-code-ai-agent-builders.html": _NOCODE_QA,
    "best/ai-agent-observability-tools.html": _OBS_QA,
    "best/cursor-alternatives.html": _CURSOR_QA,
}


def mcp_directory_total():
    """How many MCP servers the directory lists. Never a number typed into copy."""
    import build_aicite as bac
    total = bac.mcp_reachability().get("total")
    try:
        return int(total)
    except (TypeError, ValueError):
        return 0


def mcp_lead(total):
    return (
        "The most useful MCP servers for most people cover files, the browser, code repos, databases and web search. "
        f"Below is a pick for each, plus a live check: of {int(total):,} servers we list, we check every day which ones "
        "are reachable and which answer a tools request."
    )


def mcp_quick(total, stats_sentence):
    stats = " ".join((stats_sentence or "").split())
    text = mcp_lead(total)
    if stats:
        text = f"{text} {stats}"
    if "No vendor paid for a position." not in text:
        text = f"{text} No vendor paid for a position."
    return " ".join(text.split())


def quick_plain(path, rows, ranked_by_stars, total=None, stats_sentence=""):
    if path in ("s/best-mcp-servers.html", "best/best-mcp-servers-2026.html"):
        if total is None:
            total = mcp_directory_total()
        return mcp_quick(total, stats_sentence)
    if path in _CURATED_QA:
        return " ".join(_CURATED_QA[path].split())
    if path == "best/cursor-alternatives.html":
        return " ".join(_CURSOR_QA.split())
    return generic_quick(rows, ranked_by_stars)


# Job lines. The clause after each name is taken from that listing's description.
_MCP_JOBS = (
    ("Files", "filesystem-mcp-server", "sandboxed read and write access to folders you allow"),
    ("Browser", "playwright-mcp", "browser automation for an agent"),
    ("Code and repos", "github-mcp-server", "repositories, issues and pull requests"),
    ("Databases", "mcp-toolbox-for-databases", "connecting agents to databases"),
    ("Search", "brave-search-mcp", "web search"),
)


def _tool_name(by, slug, fallback):
    tool = (by or {}).get(slug) or {}
    return tool.get("name") or fallback


def _logo_img(by, slug):
    """Logo inside a list item, so the listing logo gate accepts the link."""
    tool = (by or {}).get(slug) or {}
    src = tool.get("logo") or f"assets/logos/{slug}.png"
    if src.startswith("http"):
        return ""
    if not src.startswith("../"):
        src = "../" + src.lstrip("/")
    return f'<img src="{e(src)}" alt="" width="20" height="20">'


def mcp_jobs_html(by=None):
    """One line per job, linking only to tool pages that exist."""
    lines = []
    for label, slug, clause in _MCP_JOBS:
        if not os.path.exists(f"tools/{slug}.html"):
            continue
        name = e(_tool_name(by, slug, slug))
        lines.append(
            f"<li>{_logo_img(by, slug)}<b>{e(label)}.</b> "
            f"<a href=\"../tools/{slug}.html\">{name}</a>, for {e(clause)}.</li>"
        )
    docs = []
    for slug, clause in (
        ("context7", "current library documentation"),
        ("codebase-memory-mcp", "a persistent index of a repo"),
    ):
        if not os.path.exists(f"tools/{slug}.html"):
            continue
        name = e(_tool_name(by, slug, slug))
        docs.append(f'{_logo_img(by, slug)}<a href="../tools/{slug}.html">{name}</a> for {e(clause)}')
    if docs:
        if len(docs) == 1:
            body = docs[0]
        else:
            body = f"{docs[0]}, and {docs[1]}"
        lines.append(f"<li><b>Docs and memory.</b> {body}.</li>")
    if not lines:
        return ""
    return (
        '<h2 style="font-size:17px;margin:14px 0 8px">Best MCP servers by job</h2>'
        f'<ul>{"".join(lines)}</ul>'
    )


def mcp_choose_bullets():
    return (
        "Start with the job: files, the browser, code repos, databases, search, or docs and memory.",
        "Check the source before you install, and scope the tokens you grant.",
        "Prefer a server whose listing names its tools.",
        "Read the price the maker states on the listing.",
        "No vendor paid for a position.",
    )


def mcp_category_tail(by=None):
    """How to choose, job picks, and the two extra FAQ items for the MCP category page."""
    pairs = mcp_extra_faq()
    html_bits = _choose_html(mcp_choose_bullets()) + mcp_jobs_html(by) + faq_html(pairs)
    return html_bits, pairs


def mcp_extra_faq():
    return (
        (
            "What are the best MCP servers for Claude Code and Cursor?",
            "For Claude Code and Cursor, start with a server for the job: Filesystem MCP Server for files, "
            "Playwright MCP for the browser, GitHub MCP Server for repos, MCP Toolbox for Databases for databases, "
            "Brave Search MCP for web search, and Context7 for docs. Filesystem MCP Server's listing names Claude and Cursor. "
            "Read each listing for the clients the maker names. No vendor paid for a position.",
        ),
        (
            "Are MCP servers safe to install?",
            "Check the source, scope the tokens you grant, and prefer servers that list their tools. "
            "A server with a public repository and a clear tool list is easier to judge than one that asks for broad access "
            "and does not say what it can call.",
        ),
    )


def _choose_html(bullets):
    items = "".join(f"<li>{e(item)}</li>" for item in bullets)
    return f'<h2 style="font-size:17px;margin:14px 0 8px">How to choose</h2><ul>{items}</ul>'


def faq_html(pairs):
    if not pairs:
        return ""
    parts = ['<h2 style="font-size:17px;margin:22px 0 8px">FAQ</h2>']
    for question, answer in pairs:
        parts.append(
            f'<h3 style="font-size:15px;margin:16px 0 4px">{e(question)}</h3>'
            f'<p style="margin:0">{e(answer)}</p>'
        )
    return "".join(parts)


def _open_names(rows):
    names = []
    for x in rows:
        if x.get("pricing") in OS and x.get("name") and x["name"] not in names:
            names.append(x["name"])
    return names


def _open_answer(rows):
    names = _open_names(rows[:10])
    if not names:
        return "None of the tools in this comparison are listed as open source. Pricing is what each maker states."
    shown = names[:4]
    extra = f", and {len(names) - 4} more in the table" if len(names) > 4 else ""
    return f"Listed as open source: {_join(shown)}{extra}. Pricing is what each maker states."


def generic_choose(rows, ranked_by_stars):
    labels = []
    for x in rows[:10]:
        lab = best_for_label(x)
        if lab and lab not in labels:
            labels.append(lab)
    how = "GitHub stars on each listing" if ranked_by_stars else "listing maturity, then GitHub stars"
    bullets = []
    if labels:
        bullets.append(f"Job fit. The listings here mention {_join(labels[:3])}. Pick the job that matches the work.")
    if any(x.get("pricing") in OS for x in rows[:10]) and any(x.get("pricing") not in OS for x in rows[:10]):
        bullets.append("Hosted or self-hosted. Some rows are open source, so you can run them yourself. Others are a hosted plan.")
    elif any(x.get("pricing") in OS for x in rows[:10]):
        bullets.append("Open source. The rows in the table are listed as open source, so you can inspect them and run them yourself.")
    else:
        bullets.append("Pricing. The pricing column is what each maker states, and it can change.")
    bullets.append("What the listing names. Prefer a listing that names the apps, models or data it uses.")
    bullets.append(f"The table order is {how}. No vendor paid for a position.")
    return bullets[:5]


def generic_faq(rows, ranked_by_stars):
    how = "GitHub stars recorded on each listing" if ranked_by_stars else "listing maturity, then GitHub stars"
    return (
        (
            "How were the names in the quick answer chosen?",
            "They are picked from our listings by the job each maker states. "
            "The table is a separate ranking. No vendor paid for a position.",
        ),
        (
            "How is the table ranked?",
            f"The table is ranked by {how}. Stars measure attention on GitHub, not whether a tool fits your job.",
        ),
        (
            "Which of these are open source?",
            _open_answer(rows),
        ),
        (
            "What should I check before I choose?",
            "Read the listing for the price, whether you can run it yourself, and the job it says it does. "
            "Pricing is what each maker states.",
        ),
        (
            "Did a vendor pay for a place on this list?",
            "No vendor paid for a position.",
        ),
    )


def _voice_faq():
    return (
        (
            "What is an AI voice agent platform?",
            "An AI voice agent platform is where you build an agent that talks and listens, including on phone calls. "
            "This page lists hosted platforms and open-source frameworks from our directory. "
            "Picks are based on what each maker states.",
        ),
        (
            "Which voice agent platforms are open source?",
            "Pipecat is listed as open source. LiveKit Agents is listed as open source plus cloud. "
            "Vapi, Retell AI, Synthflow and Bland AI are listed as usage-based or paid, not open source.",
        ),
        (
            "How are voice agent platforms usually priced?",
            "Hosted platforms on this page are usage-based or paid. Bland AI's listing states a per-minute price, "
            "starting at $0.14 per minute on the plan the maker lists. Pipecat is open source. "
            "LiveKit Agents is open source plus a paid cloud. Pricing is what each maker states.",
        ),
        (
            "Can a voice agent make outbound calls as well as answer them?",
            "Vapi, Retell AI, Synthflow and Bland AI are listed as phone voice agents. "
            "Synthflow's listing says the agents are for sales and support. "
            "The listings do not all state outbound dialing. Check the listing for the call types the maker names.",
        ),
        (
            "Do voice agents work with MCP tools?",
            "The voice listings named here do not state MCP support. "
            "Elsewhere in our directory, Langflow's listing says you can expose that builder as an MCP server. "
            "Read each listing before you connect a tool.",
        ),
    )


def _nocode_faq():
    return (
        (
            "What is a no-code AI agent builder?",
            "A no-code AI agent builder lets you make an agent in a visual editor instead of writing code. "
            "Picks from our listings include n8n, Make, Gumloop, Lindy, Relevance AI, Dify and Langflow.",
        ),
        (
            "Which no-code agent builders are open source?",
            "Dify's listing calls it an open-source platform you can host yourself. "
            "Langflow is open source plus cloud, and the listing says you can run it locally. "
            "n8n is source-available, with free self-hosting. Make, Lindy and Relevance AI list a free tier on a hosted plan.",
        ),
        (
            "Can no-code agents use MCP servers?",
            "Langflow's listing says you can expose the builder as an MCP server. "
            "The other no-code listings on this page do not all state MCP support. Check the listing before you connect one.",
        ),
        (
            "No-code agent builder vs workflow automation tool?",
            "A workflow tool chains apps and triggers. n8n and Make are listed as workflow automation with AI agent steps. "
            "Lindy and Relevance AI are listed as no-code assistants for business work. Some products do both.",
        ),
        (
            "Did anyone pay to be listed first?",
            "No vendor paid for a position. The table is ordered by GitHub stars on each listing, which is popularity, not a paid rank.",
        ),
    )


def _obs_faq():
    return (
        (
            "What is AI agent observability?",
            "It is a record of what an agent did, so you can find failures and score answers. "
            "Common picks in our listings are Langfuse, LangSmith, Arize Phoenix, Helicone, Braintrust and MLflow.",
        ),
        (
            "Which observability tools are open source?",
            "Langfuse, Helicone, MLflow and Opik are listed as open source plus cloud. "
            "Arize Phoenix is listed as source-available, and its listing says it is open source. "
            "LangSmith and Braintrust list a free tier plus paid plans. Opik's listing says you can self-host it.",
        ),
        (
            "Do I need evals as well as tracing?",
            "Tracing shows what happened. Evals score the result. "
            "The Langfuse, LangSmith, Arize Phoenix, Braintrust and MLflow listings mention tracing and evaluation or evals. "
            "You can start with traces and add scoring when you want to compare answers.",
        ),
        (
            "Do these tools work with OpenTelemetry?",
            "The listings for these tools do not name OpenTelemetry. "
            "They describe tracing, evaluation and monitoring. Read each listing for the integrations the maker states.",
        ),
        (
            "What is Opik for?",
            "Opik is listed as an open-source platform for LLM observability and evaluation, and the listing says you can self-host it. "
            "On this page it is for monitoring and evaluating agents.",
        ),
    )


def _cursor_faq():
    return (
        (
            "What is the best free Cursor alternative?",
            "Cline and Zed are listed as open source. Windsurf and GitHub Copilot list a free tier. "
            "Claude Code's listing requires a paid Claude plan or API usage. "
            "Free here means the price the maker states.",
        ),
        (
            "Which Cursor alternatives are open source?",
            "Cline and Zed are listed as open source. Windsurf and GitHub Copilot are freemium. Claude Code is paid.",
        ),
        (
            "Cursor alternatives that work in the terminal?",
            "Claude Code's listing says it lives in your terminal. "
            "Cline's listing includes a command-line app as well as an editor extension.",
        ),
        (
            "Do these tools support MCP servers?",
            "Cline's listing says it uses MCP tools. "
            "The Windsurf, GitHub Copilot, Claude Code and Zed listings do not all state MCP support. "
            "Check the listing before you connect a server.",
        ),
    )


def _voice_choose():
    return (
        "Hosted or self-hosted. Vapi, Retell AI, Synthflow and Bland AI are paid or usage-based. Pipecat and LiveKit Agents are open source.",
        "Phone numbers and call transfer. The hosted listings describe phone agents. Confirm numbers and transfer on the maker's page before you buy.",
        "How fast it replies. Synthflow's listing says its phone agents are low-latency. Compare what each listing says about speed.",
        "Which voice and speech models it supports. Read the listing for the speech tools the maker names.",
        "Per-minute pricing as each maker lists it. Bland AI's listing states a per-minute price. Others on this page say usage-based or paid.",
    )


def _nocode_choose():
    return (
        "Hosted or self-hosted. n8n lists self-host or cloud. Dify and Langflow can be hosted yourself. Make, Gumloop, Lindy and Relevance AI are hosted plans.",
        "Which apps it connects to. Read the listing for the apps the maker names.",
        "Whether it supports MCP tools. Langflow's listing says you can expose it as an MCP server.",
        "A free tier. n8n lists free self-hosting. Make, Lindy and Relevance AI list a free tier. Gumloop's listing is paid.",
    )


def _obs_choose():
    return (
        "Tracing. Langfuse, LangSmith, Arize Phoenix and MLflow listings mention tracing, a record of each run.",
        "Evals. LangSmith, Langfuse, Braintrust, Arize Phoenix and MLflow listings mention evals or evaluation, which score answers.",
        "Cost. These short listings do not state a dollar price for traces. Read the listing for what the maker says it records.",
        "Where it runs. Langfuse, Arize Phoenix and MLflow are listed as open source. Opik's listing says you can self-host it. LangSmith is a hosted plan with a free tier.",
    )


def _cursor_choose():
    return (
        "An AI editor, a terminal agent, or an add-on for the editor you already use.",
        "Open source or a hosted plan. Cline and Zed are open source. Windsurf and GitHub Copilot list a free tier. Claude Code is paid.",
        "Whether the listing says it works in the terminal. Claude Code does. Cline lists a command-line app as well.",
        "Whether the listing says it uses MCP tools. Cline's listing does. Check the others before you connect a server.",
        "The price the maker states. No vendor paid for a position.",
    )


def _popular_voice_html(by=None):
    rows = (
        ("vapi", "Platform for building and deploying phone voice agents. The listing says usage-based."),
        ("retell-ai", "Builds AI phone agents for calls and support. The listing says usage-based."),
        ("synthflow", "Voice platform for phone agents for sales and support. The listing says paid."),
        ("bland-ai", "Voice platform for phone agents. The listing states a per-minute price."),
        ("voiceflow", "Platform for chat and voice agents. The listing says paid, with a free trial."),
        ("pipecat", "Open-source framework for voice and conversational agents."),
        ("livekit-agents", "Open-source voice and video framework, plus a paid cloud."),
    )
    items = []
    for slug, clause in rows:
        if not os.path.exists(f"tools/{slug}.html"):
            continue
        name = e(_tool_name(by, slug, slug))
        items.append(f'<li>{_logo_img(by, slug)}<a href="../tools/{slug}.html">{name}</a>. {e(clause)}</li>')
    if not items:
        return ""
    return (
        '<h2 style="font-size:17px;margin:14px 0 8px">Popular platforms</h2>'
        f'<ul>{"".join(items)}</ul>'
    )


def page_extras(path, rows, ranked_by_stars, by=None, skip_faq=False):
    """How to choose, optional job block, and FAQ pairs for one list page.

    skip_faq is for a page that already prints its own FAQ, so we do not add a second one.
    """
    if path == "best/ai-voice-agent-platforms.html":
        html_bits = _choose_html(_voice_choose()) + _popular_voice_html(by)
        faq = () if skip_faq else _voice_faq()
    elif path == "best/no-code-ai-agent-builders.html":
        html_bits = _choose_html(_nocode_choose())
        faq = () if skip_faq else _nocode_faq()
    elif path == "best/ai-agent-observability-tools.html":
        html_bits = _choose_html(_obs_choose())
        faq = () if skip_faq else _obs_faq()
    elif path == "best/cursor-alternatives.html":
        html_bits = _choose_html(_cursor_choose())
        faq = () if skip_faq else _cursor_faq()
    elif path in ("s/best-mcp-servers.html", "best/best-mcp-servers-2026.html", "categories/mcp-servers.html"):
        html_bits = _choose_html(mcp_choose_bullets()) + mcp_jobs_html(by)
        faq = () if skip_faq else generic_faq(rows, ranked_by_stars)[:3] + mcp_extra_faq()
    else:
        html_bits = _choose_html(generic_choose(rows, ranked_by_stars))
        faq = () if skip_faq else generic_faq(rows, ranked_by_stars)
    if skip_faq:
        faq = ()
    return html_bits + faq_html(faq), faq


def phone_calls_block():
    """Quick answer, small-business bullets, and FAQ for /tasks/phone-calls."""
    bullets = (
        "After-hours calls. An AI receptionist is the AI phone agent that picks up when nobody is in the office.",
        "Booking. Read the listing if you need the AI call agent to take appointments. Do not assume a listing offers that until it says so.",
        "Handing off to a person. Look for a listing that says the agent can pass the caller to someone on your team.",
    )
    faq = (
        (
            "What is an AI call agent?",
            "An AI call agent answers or places phone calls for you. "
            "Popular picks in our listings include Vapi, Retell AI, Synthflow and Bland AI for hosted phone agents, "
            "and Pipecat for teams that want to build their own.",
        ),
        (
            "AI phone agent vs AI receptionist: what's the difference?",
            "An AI phone agent is the broader name for software that handles a phone call. "
            "An AI receptionist is that agent used like a front desk: after-hours calls, a booking, and handing the caller to a person. "
            "The listings on this page cover both.",
        ),
        (
            "Can an AI agent make outbound sales calls?",
            "Synthflow's listing says it deploys phone agents for sales and support. "
            "The other listings here describe phone agents without all of them stating outbound sales dialing. "
            "Read the listing for the call types the maker names.",
        ),
        (
            "What does an AI call agent cost?",
            "Bland AI's listing states a per-minute price, starting at $0.14 per minute on the plan the maker lists. "
            "Vapi and Retell AI are listed as usage-based. Pipecat is open source. Pricing is what each maker states.",
        ),
        (
            "Are there open-source AI calling agents?",
            "Pipecat is an open-source framework for voice and conversational agents. "
            "LiveKit Agents is listed as open source plus a paid cloud. "
            "Vapi, Retell AI, Synthflow and Bland AI are usage-based or paid.",
        ),
    )
    wanted = ("vapi", "retell-ai", "synthflow", "bland-ai", "pipecat", "livekit-agents")
    tools = []
    try:
        import json as _json
        listed = _json.load(open("tools.json"))
        by = {x.get("slug"): x for x in listed}
        tools = [by[slug] for slug in wanted if slug in by and os.path.exists(f"tools/{slug}.html")]
    except Exception:
        tools = []
    answer = link_tool_names(_PHONE_QA, tools) if tools else e(_PHONE_QA)
    html_bits = (
        f'<p class="qa"><b>Quick answer:</b> {answer}</p>'
        + _choose_html(bullets).replace("How to choose", "For a small business", 1)
        + '<p style="margin:12px 0 0">See <a href="../best/ai-voice-agent-platforms.html">compare voice agent platforms</a>.</p>'
        + faq_html(faq)
    )
    return html_bits, faq


def link_tool_names(text, tools):
    """Link the first whole-word product name to a tool page that exists. Longer names first."""
    allow_short = {"n8n", "Zed"}
    ordered = sorted(tools or [], key=lambda x: len(x.get("name") or ""), reverse=True)
    parts = re.split(r"(<a\b[^>]*>.*?</a>)", text, flags=re.S)
    linked = set()
    for tool in ordered:
        name = tool.get("name") or ""
        slug = tool.get("slug") or ""
        if not name or not slug or slug in linked:
            continue
        if len(name) < 4 and name not in allow_short:
            continue
        if not os.path.exists(f"tools/{slug}.html"):
            continue
        pat = re.compile(rf"(?<![\w>/]){re.escape(name)}(?![\w])")
        anchor = f'<a href="../tools/{slug}.html">{e(name)}</a>'
        changed = False
        for i, part in enumerate(parts):
            if i % 2 == 1:
                continue
            new, n = pat.subn(anchor, part, count=1)
            if n:
                parts[i] = new
                changed = True
                break
        if changed:
            linked.add(slug)
            text = "".join(parts)
            parts = re.split(r"(<a\b[^>]*>.*?</a>)", text, flags=re.S)
    return "".join(parts)


def check_copy(text, label):
    """Return a list of copy-rule problems. Empty means the paragraph is fine."""
    problems = []
    if _BANNED.search(text or ""):
        problems.append(f"{label}: banned wording or a raw URL")
    if re.search(r"\bv?\d+\.\d+\.\d+\b", text or ""):
        problems.append(f"{label}: a version string")
    return problems


def exclude_self(path, rows):
    """The product is not an alternative to itself."""
    if path == "best/cursor-alternatives.html":
        return [x for x in rows if x.get("slug") != "cursor"]
    return list(rows)
