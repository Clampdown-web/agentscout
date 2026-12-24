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
    how = "our picks first, then sorts by GitHub stars on each listing" if ranked_by_stars else "listing maturity first, then by GitHub stars"
    if not picks:
        return _fit(
            "Picked from our listings by the job each maker states. "
            f"The table puts {how}. Pricing is what each maker states. "
            "No vendor paid for a position."
        )
    order = []
    bucket = {}
    for x, lab in picks:
        if lab not in bucket:
            bucket[lab] = []
            order.append(lab)
        bucket[lab].append(x.get("name") or "")
    # Semicolons between picks and "and" inside a label keep the tags from
    # gluing into one comma run ("X for write code, research the web, Y for...").
    parts = [f"{_join(bucket[lab])} for {lab.replace(', ', ' and ')}" for lab in order]
    text = (
        f"Picked from our listings: {'; '.join(parts)}. "
        f"The table puts {how}. Pricing is what each maker states. "
        "No vendor paid for a position."
    )
    if _words(text) > 70:
        names = _join([x.get("name") or "" for x, _lab in picks[:4]])
        text = (
            f"Picked from our listings: {names}. "
            f"Each name is a job fit from the listing, and the table puts {how}. "
            "Pricing is what each maker states. No vendor paid for a position."
        )
    return _fit(text)


_VOICE_QA = (
    "The best ai voice agent platform for most teams is a hosted platform such as Vapi, Retell AI, "
    "Synthflow or Bland AI. The best ai phone call agent is one of the same four: they answer and place "
    "phone calls. Pipecat, Vocode and LiveKit Agents are the open-source options for teams that want to "
    "run voice agents themselves. No vendor paid for a position."
)
_NOCODE_QA = (
    "The best no code ai agent builder for most teams is n8n, Make, Gumloop, Lindy, Relevance AI, "
    "Dify or Langflow, with our picks first, then by GitHub stars. n8n, Make, Gumloop and Langflow work with hundreds of apps. "
    "A no code ai agent platform can be hosted or self-hosted: n8n, Dify and Langflow list self-hosting. "
    "Check the listing for the current pricing."
)
_OBS_QA = (
    "The best ai evaluation and observability platform for most teams is Langfuse, LangSmith, "
    "Arize Phoenix, Braintrust or MLflow, with our picks first, then by GitHub stars. For llm observability tools open source, "
    "the picks on this page are Langfuse, Arize Phoenix, MLflow and Opik. Every one of these tools is "
    "open-source except Braintrust, LangSmith and AgentOps. Pricing is what each maker states."
)
_BUSINESS_QA = (
    "The best ai agents for business on this page are ready-made business agents, with our picks first, then by GitHub stars. "
    "For a platform for enterprise ai agents, the names on this page are DocsGPT, holaOS and Magic. "
    "For a small business, Don't Be Michael is the pick on this page that names small businesses. "
    "Check the listing for the current pricing."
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
    "best/ai-business-agents.html": _BUSINESS_QA,
    "best/cursor-alternatives.html": _CURSOR_QA,
}


def _mcp_client_qa(path, rows):
    """Quick answer for best/mcp-servers-for-{cursor,claude-code,codex}.html. Names and counts come from the rows."""
    # _slugs() also catches the intro link to the client tool itself; drop it so the count and top picks are the servers.
    _client_slug = {
        "best/mcp-servers-for-cursor.html": "cursor",
        "best/mcp-servers-for-claude-code.html": "claude-code",
        "best/mcp-servers-for-codex.html": "openai-codex-cli",
    }.get(path)
    rows = [x for x in rows if x.get("slug") != _client_slug]
    n = len(rows)
    top = [x.get("name") or "" for x in rows[:3] if x.get("name")]
    picks = _join(top) if top else ""
    lead = {
        "best/mcp-servers-for-cursor.html": (
            "The best MCP servers for Cursor work with Grok Build (formerly Cursor). "
            "Cursor was renamed Grok Build in November 2026. "
        ),
        "best/mcp-servers-for-claude-code.html": (
            "The best MCP servers for Claude Code are the listings on this page that name Claude Code. "
        ),
        "best/mcp-servers-for-codex.html": (
            "The best MCP servers for Codex are the listings on this page that name Codex. "
        ),
    }.get(path, "")
    if not lead:
        return ""
    text = (
        f"{lead}{n:,} listings on this page work with it. "
        f"The top picks, with our picks first, then by GitHub stars, are {picks}. "
        "For the best MCP servers for AI agents 2026 overall, see the MCP servers category page, "
        "which lists every MCP server in the directory."
    )
    return " ".join(text.split())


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
    if path in (
        "best/mcp-servers-for-cursor.html",
        "best/mcp-servers-for-claude-code.html",
        "best/mcp-servers-for-codex.html",
    ):
        return _mcp_client_qa(path, rows)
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
    name = tool.get("name") or slug
    return f'<img src="{e(src)}" alt="{e(name)} logo" width="20" height="20">'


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
            "What are the best MCP servers for AI agents 2026?",
            "The most useful MCP servers for most people cover files, the browser, code repos, databases and web search. "
            "For one client, see the MCP server guides for Claude Code, Grok Build and Codex. "
            "No vendor paid for a position.",
        ),
        (
            "What are the best MCP servers for Cursor?",
            "Cursor was renamed Grok Build in November 2026. "
            "The MCP servers that work with it are on the best MCP servers for Grok Build page.",
        ),
        (
            "What are the best MCP servers for Claude Code?",
            "The MCP servers that work with Claude Code are on the best MCP servers for Claude Code page.",
        ),
        (
            "What are the best MCP servers for Codex?",
            "The MCP servers that work with Codex are on the best MCP servers for Codex page.",
        ),
        (
            "What are the best MCP servers for business?",
            "For business work, start with a server for the job: MCP Toolbox for Databases for databases, "
            "GitHub MCP Server for repos, and Brave Search MCP for web search. "
            "Check each listing for the systems the maker names.",
        ),
        (
            "Where is the list of all MCP servers?",
            "The MCP servers category page lists every MCP server in the directory, "
            "with a daily check of which ones are reachable.",
        ),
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
    how = "our picks first, then sorts by GitHub stars on each listing" if ranked_by_stars else "listing maturity first, then by GitHub stars"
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
    bullets.append(f"The table order puts {how}. No vendor paid for a position.")
    return bullets[:5]


def generic_faq(rows, ranked_by_stars):
    how = "our picks first, then sorts by GitHub stars recorded on each listing" if ranked_by_stars else "listing maturity first, then by GitHub stars"
    return (
        (
            "How were the names in the quick answer chosen?",
            "They are picked from our listings by the job each maker states. "
            "The table is a separate ranking. No vendor paid for a position.",
        ),
        (
            "How is the table ranked?",
            f"The table puts {how}. Stars measure attention on GitHub, not whether a tool fits your job.",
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
            "What is the best ai voice agent platform?",
            "The best ai voice agent platform for most teams is a hosted platform such as Vapi, Retell AI, "
            "Synthflow or Bland AI. They are the hosted platforms on this page that answer phone calls. "
            "Pipecat and LiveKit Agents are the open-source options for teams that want to run voice agents themselves.",
        ),
        (
            "What are the best ai voice agent platforms 2026?",
            "This page is the 2026 list. The top picks, with our picks first, then by GitHub stars, are Vapi, Retell AI, Synthflow "
            "and Bland AI. All four are hosted platforms that answer phone calls.",
        ),
        (
            "What is the best voice ai agent platform?",
            "The best voice ai agent platform is one of Vapi, Retell AI, Synthflow or Bland AI. "
            "They are the hosted platforms on this page that answer phone calls. "
            "For an open-source option, Pipecat and LiveKit Agents are the picks.",
        ),
        (
            "What are the best ai voice agents 2025?",
            "This page is the 2026 list. The top picks are Vapi, Retell AI, Synthflow and Bland AI. "
            "For a 2025 list, the same platforms were the hosted picks then.",
        ),
        (
            "What is the best LLM for voice agents?",
            "Vocode is an open-source library for building voice-based LLM agents. "
            "Vapi and Synthflow let you choose between OpenAI, Deepgram and other model providers. "
            "Retell AI uses its own models for transcribing and speaking. "
            "Read the listing for the models the maker names.",
        ),
        (
            "What is the best ai phone call agent?",
            "The best ai phone call agent is one of Vapi, Retell AI, Synthflow or Bland AI. "
            "They are the hosted platforms on this page that answer and place phone calls. "
            "See the phone calls task page for every AI call agent in our directory.",
        ),
        (
            "Is there an ai phone call agent that handles background noise?",
            "No phone agent listing on this page states background-noise handling. "
            "Cleanvoice and Gaudio Studio remove background noise from recordings, but they are audio tools, "
            "not phone agents. Check the listing for the call features the maker names.",
        ),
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
            "What is the best no code ai agent builder?",
            "The best no code ai agent builder for most teams is n8n, Make, Gumloop, Lindy, Relevance AI, "
            "Dify or Langflow, with our picks first, then by GitHub stars. n8n, Make, Gumloop and Langflow work with hundreds of apps. "
            "Lindy and Relevance AI are AI assistants that talk to apps. Dify and Langflow are open-source tools you can run yourself.",
        ),
        (
            "What is a no code ai agent platform?",
            "A no code ai agent platform is a visual builder for making AI agents without writing code. "
            "It can be hosted or self-hosted: n8n, Dify and Langflow list self-hosting. "
            "Make, Gumloop, Lindy and Relevance AI are hosted plans.",
        ),
        (
            "What is the best free ai agent builder no code option?",
            "n8n lists free self-hosting. Make, Lindy and Relevance AI list a free tier on a hosted plan. "
            "Gumloop's listing is paid. Check the listing for the current pricing.",
        ),
        (
            "What are the best no-code ai agent builders 2026?",
            "This page is the 2026 list. The top picks, with our picks first, then by GitHub stars, are n8n, Make, Gumloop, Lindy, "
            "Relevance AI, Dify and Langflow. Stars measure popularity, not fit, so compare a few against your own job.",
        ),
        (
            "What is a no-code legal ai agent builder?",
            "No listing on this page names legal work specifically. "
            "Lindy and Relevance AI are the business assistants on this page, and n8n, Make and Gumloop are the "
            "workflow-style builders. Check the listing for the jobs the maker names.",
        ),
        (
            "What is the difference between no-code and low-code ai agent builders?",
            "A no-code builder is a visual editor with no code at all. A low-code builder lets you add code when "
            "the visual editor is not enough. n8n, Dify and Langflow are the low-code picks on this page: they are "
            "visual builders that also let you write code. This page is the 2026 list.",
        ),
        (
            "What is a no-code AI agent builder?",
            "An ai agent builder no code tool lets you make an agent in a visual editor instead of writing code. "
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
            "No vendor paid for a position. The table puts our picks first, then sorts by GitHub stars on each listing, which is popularity, not a paid rank.",
        ),
    )


def _obs_faq():
    return (
        (
            "What are the best AI runtime monitoring tools worth evaluating?",
            "Langfuse, LangSmith, Arize Phoenix, Helicone, Braintrust, MLflow and Opik are the runtime monitoring "
            "tools on this page, with our picks first, then by GitHub stars. They record what an agent did, so you can find failures "
            "and score answers. Langfuse, Arize Phoenix, MLflow and Opik are listed as open source.",
        ),
        (
            "Which observability tools offer built-in hallucination detection and PII guardrails for large-scale agent deployments?",
            "No listing on this page states hallucination detection or PII guardrails. "
            "For PII redaction, Superagent blocks prompt injections and redacts PII, and ContextGate redacts PII "
            "in agent traffic. Both are in our directory, under security and MCP servers. "
            "For tracing and evals at scale, Langfuse, LangSmith, Arize Phoenix, Braintrust and MLflow are the picks on this page.",
        ),
        (
            "What are the best tools to track AI agent progress?",
            "Tracing tools track what an agent did, step by step. Langfuse, LangSmith, Arize Phoenix and MLflow "
            "listings mention tracing, a record of each run. Start with traces, then add evals when you want to score answers.",
        ),
        (
            "What is an ai evaluation and observability platform?",
            "An ai evaluation and observability platform is a tool that traces an agent's steps and tests its answers. "
            "Tracing shows what happened. Evals score the result. "
            "Common picks in our listings are Langfuse, LangSmith, Arize Phoenix, Helicone, Braintrust and MLflow.",
        ),
        (
            "What are the best ai evaluation and observability tools?",
            "The best ai evaluation and observability tools on this page, with our picks first, then by GitHub stars, are Langfuse, "
            "LangSmith, Arize Phoenix, Braintrust and MLflow. They mention tracing and evaluation or evals in their listings.",
        ),
        (
            "What are the best tools to analyze AI agent conversations at scale?",
            "In our evals and observability category, Userpilot Agent Analytics shows how users get on with the AI agent, "
            "and Rogue probes the agent with test conversations. On this page, Langfuse, LangSmith, Arize Phoenix, "
            "Braintrust and MLflow are the tracing and eval picks.",
        ),
        (
            "Are there open source ai knowledge base observability tools 2026?",
            "No listing in our directory names knowledge-base observability. "
            "The open-source observability tools on this page are Langfuse, Arize Phoenix, MLflow and Opik. "
            "Opik's listing says you can self-host it.",
        ),
        (
            "What are the best llm observability tools open source?",
            "The best llm observability tools open source on this page are Langfuse, Arize Phoenix, MLflow and Opik. "
            "Langfuse, Arize Phoenix and MLflow are listed as open source. Opik's listing says you can self-host it.",
        ),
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


def _business_faq():
    return (
        (
            "What are the best ai agents for business?",
            "The best ai agents for business on this page, with our picks first, then by GitHub stars and listing maturity, are "
            "Paperclip, Kortix CompanyOS and DocsGPT, out of 20 tools listed below. "
            "For an enterprise platform, DocsGPT, holaOS and Magic are the names on this page.",
        ),
        (
            "What is the best ai agent for business?",
            "There is no single best one: it depends on the job. For enterprise search and agents, DocsGPT is "
            "the pick on this page. For an open-source workspace, holaOS. For a small business, Don't Be Michael. "
            "Read the listing for the job each one does.",
        ),
        (
            "What are the best ai agents for consulting?",
            "No listing on this page names consulting. The closest in our directory are business assistants such "
            "as Relevance AI and Lindy, on the no-code AI agent builders page. Check the listing for the jobs the maker names.",
        ),
        (
            "What are the best ai virtual agents for business consulting?",
            "No listing on this page names business consulting. The closest in our directory are business assistants "
            "such as Relevance AI and Lindy, on the no-code AI agent builders page. "
            "A virtual agent here is the same thing: software that does business work for you.",
        ),
        (
            "What is the best ai agent for small business?",
            "Don't Be Michael is the pick on this page that names small businesses: a free, open-source AI office "
            "for small businesses. In our directory, GBot is an AI team for small businesses, Machine-like designs "
            "and runs custom AI agents for small business, and What Should My Bot Do is a free AI agent planner for small businesses.",
        ),
        (
            "What is the best platform for enterprise ai agents?",
            "For a platform for enterprise ai agents, the names on this page are DocsGPT, holaOS and Magic. "
            "In our wider business agents category, Appian, Ema, Sema4.ai, Moveworks and Wand AI are the enterprise names. "
            "Read the listing for the systems each one connects to.",
        ),
    )


def _business_choose():
    return (
        "Enterprise or small business. For an enterprise ai agents platform, DocsGPT, holaOS and Magic are the names on this page. For a small business, Don't Be Michael names small businesses in its listing.",
        "Open source. holaOS, Magic and Bionic are the open-source names on this page.",
        "Consulting. No listing on this page names consulting. The closest in our directory are business assistants such as Relevance AI and Lindy, on the no-code builders page.",
        "Free tier. Don't Be Michael is free and open-source. Check the listing for the current pricing.",
    )


def _mcp_client_faq(path, rows):
    """FAQ for best/mcp-servers-for-{cursor,claude-code,codex}.html. Names and counts come from the rows."""
    # _slugs() also catches the intro link to the client tool itself; drop it so the count and top picks are the servers.
    _client_slug = {
        "best/mcp-servers-for-cursor.html": "cursor",
        "best/mcp-servers-for-claude-code.html": "claude-code",
        "best/mcp-servers-for-codex.html": "openai-codex-cli",
    }.get(path)
    rows = [x for x in rows if x.get("slug") != _client_slug]
    n = len(rows)
    top = [x.get("name") or "" for x in rows[:3] if x.get("name")]
    picks = _join(top) if top else ""
    client_q = {
        "best/mcp-servers-for-cursor.html": (
            "What are the best MCP servers for Cursor?",
            f"The top picks on this page, with our picks first, then by GitHub stars, are {picks}. "
            f"{n:,} listings on this page work with Grok Build (formerly Cursor). "
            "Check each listing for the setup the maker names.",
        ),
        "best/mcp-servers-for-claude-code.html": (
            "What are the best MCP servers for Claude Code?",
            f"The top picks on this page, with our picks first, then by GitHub stars, are {picks}. "
            f"{n:,} listings on this page name Claude Code. "
            "Check each listing for the setup the maker names.",
        ),
        "best/mcp-servers-for-codex.html": (
            "What are the best MCP servers for Codex?",
            f"The top picks on this page, with our picks first, then by GitHub stars, are {picks}. "
            f"{n:,} listings on this page name Codex. "
            "Check each listing for the setup the maker names.",
        ),
    }
    pairs = []
    if path in client_q:
        pairs.append(client_q[path])
    if path == "best/mcp-servers-for-claude-code.html":
        pairs.append(
            (
                "What are the best MCP servers for Claude Code 2026?",
                "This page is the 2026 list. "
                f"The top picks, with our picks first, then by GitHub stars, are {picks}. "
                f"{n:,} listings on this page name Claude Code.",
            )
        )
    pairs += [
        (
            "What are the best MCP servers for AI agents 2026?",
            "For AI agents in general, start with a server for the job: Filesystem MCP Server for files, "
            "Playwright MCP for the browser, GitHub MCP Server for repos, MCP Toolbox for Databases for databases, "
            "and Brave Search MCP for web search. The MCP servers category page lists every MCP server in the directory.",
        ),
        (
            "What are the best MCP servers for business?",
            "This page lists MCP servers by client, not by job. For business work, look for servers that connect "
            "to databases, tickets and docs on the MCP servers category page. "
            "Check each listing for the systems the maker names.",
        ),
        (
            "Where is the list of all MCP servers?",
            "The MCP servers category page lists every MCP server in the directory, "
            "with a daily check of which ones are reachable.",
        ),
    ]
    return tuple(pairs)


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
        "Best LLM for voice agents. Vocode is an open-source library for voice-based LLM agents. Vapi and Synthflow let you choose between OpenAI, Deepgram and other model providers.",
        "Per-minute pricing as each maker lists it. Bland AI's listing states a per-minute price. Others on this page say usage-based or paid.",
    )


def _nocode_choose():
    return (
        "Hosted or self-hosted. A no code ai agent platform can be hosted or self-hosted. n8n lists self-host or cloud. Dify and Langflow can be hosted yourself. Make, Gumloop, Lindy and Relevance AI are hosted plans.",
        "Which apps it connects to. Read the listing for the apps the maker names.",
        "Whether it supports MCP tools. Langflow's listing says you can expose it as an MCP server.",
        "Free ai agent builder no code options. n8n lists free self-hosting. Make, Lindy and Relevance AI list a free tier. Gumloop's listing is paid.",
    )


def _obs_choose():
    return (
        "Tracing. Langfuse, LangSmith, Arize Phoenix and MLflow listings mention tracing, a record of each run.",
        "Evals. LangSmith, Langfuse, Braintrust, Arize Phoenix and MLflow listings mention evals or evaluation, which score answers.",
        "Cost. These short listings do not state a dollar price for traces. Read the listing for what the maker says it records.",
        "Where it runs. Langfuse, Arize Phoenix and MLflow are listed as open source. Opik's listing says you can self-host it. LangSmith is a hosted plan with a free tier.",
        "Hallucination detection and PII guardrails. No listing on this page states hallucination detection or PII guardrails. For PII redaction, Superagent and ContextGate are in our directory.",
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
    elif path == "best/ai-business-agents.html":
        html_bits = _choose_html(_business_choose())
        faq = () if skip_faq else _business_faq()
    elif path in (
        "best/mcp-servers-for-cursor.html",
        "best/mcp-servers-for-claude-code.html",
        "best/mcp-servers-for-codex.html",
    ):
        html_bits = _choose_html(generic_choose(rows, ranked_by_stars))
        faq = () if skip_faq else _mcp_client_faq(path, rows)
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
            "What is the best ai phone call agent?",
            "The best ai phone call agent is one of Vapi, Retell AI, Synthflow or Bland AI. "
            "They are the hosted platforms on this page that answer and place phone calls. "
            "See the voice agent platforms page for the full comparison.",
        ),
        (
            "Is there an ai phone call agent that handles background noise?",
            "No phone agent listing on this page states background-noise handling. "
            "Cleanvoice and Gaudio Studio remove background noise from recordings, but they are audio tools, "
            "not phone agents. Check the listing for the call features the maker names.",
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


_VFX_QA = (
    "The AI VFX tools on this page cover rotoscoping, relighting, compositing and tracking. "
    "For ai vfx for film production, the names to start with are Nuke, Autodesk Flow Studio, "
    "DaVinci Resolve and Electric Sheep. For ai vfx for entertainment studios, OpenMontage, "
    "Electric Sheep and Autodesk Flow Studio are the picks that name studio work. "
    "Every entry below links to its listing, so check the listing for the current pricing."
)

_BROWSING_QA = (
    "The browser tools for ai agents on this page cover computer use, desktop control and scraping. "
    "For a cloud browser for ai agents, the guide names Browserbase, Steel and Browser Use Cloud: "
    "hosted browsers you rent by the hour or by plan. The tools on this page are mostly desktop and "
    "computer-use agents, with our picks first, then by GitHub stars. Every entry below links to its listing, so check "
    "the listing for the current pricing."
)


def vfx_block():
    """Quick answer, studio bullets, and FAQ for /tasks/vfx."""
    bullets = (
        "Film or commercial. For ai vfx for film production, Nuke and Autodesk Flow Studio are the picks that name film work. For ai vfx for commercial production, Electric Sheep handles rotoscoping, cleanup and edit chores for post-production teams, and Beeble relights footage after the shoot.",
        "What the tool does. Electric Sheep does rotoscoping, cleanup and conversion. Beeble relights footage. Nuke does node-based compositing. DaVinci Resolve covers editing, colour and VFX.",
        "Smart ai in vfx technology. The smart part is automation: Electric Sheep automates rotoscoping and cleanup, Beeble automates relighting, and Nuke includes CopyCat for training your own machine-learning effects such as roto and cleanup.",
        "Free tier. DaVinci Resolve lists a free tier. Check the listing for the current pricing.",
    )
    faq = (
        (
            "What is the best AI VFX tool for film production?",
            "Nuke is Foundry's node-based compositing software for film and TV VFX. "
            "Autodesk Flow Studio turns live-action footage into editable CG scenes. "
            "DaVinci Resolve covers editing, colour and VFX, and Electric Sheep handles rotoscoping, cleanup and edit chores "
            "for post-production teams. Check the listing for the current pricing.",
        ),
        (
            "What AI visual effects tools do studios use?",
            "OpenMontage is an agentic video production system that turns an AI coding assistant into a video studio. "
            "Electric Sheep handles rotoscoping, cleanup and edit chores for post-production teams. "
            "Autodesk Flow Studio turns live-action footage into editable CG scenes. "
            "Nuke is the node-based compositing tool for film and TV VFX.",
        ),
        (
            "What is AI VFX for entertainment studios?",
            "AI VFX for entertainment studios is software that does the post-production work: rotoscoping, relighting, "
            "compositing and tracking. OpenMontage, Electric Sheep and Autodesk Flow Studio are the picks on this page "
            "that name studio work.",
        ),
        (
            "What is AI VFX for commercial production?",
            "For commercial work, the tools on this page that do post-production VFX are Electric Sheep, which handles "
            "rotoscoping, cleanup and edit chores for post-production teams, and Beeble, which relights footage after the shoot. "
            "Check the listing for the jobs the maker names.",
        ),
        (
            "What is smart AI in VFX technology?",
            "Smart AI in VFX technology is automation of the slow parts: Electric Sheep automates rotoscoping and cleanup, "
            "Beeble automates relighting, and Nuke includes CopyCat for training your own machine-learning effects such as "
            "roto and cleanup. DaVinci Resolve's AI tools include Magic Mask and voice isolation.",
        ),
    )
    html_bits = (
        f'<p class="qa"><b>Quick answer:</b> {e(_VFX_QA)}</p>'
        + _choose_html(bullets).replace("How to choose", "AI visual effects for studios", 1)
        + faq_html(faq)
    )
    return html_bits, faq


def browsing_block():
    """Quick answer, cloud-vs-local bullets, and FAQ for /tasks/browsing-the-web."""
    bullets = (
        "Cloud or local. A cloud browser for ai agents is a hosted browser you rent: Browserbase, Steel and Browser Use Cloud are the names in our guide. The tools on this page are mostly local and desktop agents, such as Clipy, agent-browser and UI-TARS-desktop.",
        "What the tool does. Clipy, agent-browser, UI-TARS-desktop and Cua are the top-ranked tools on this page. Browser MCP gives an agent a browser to drive.",
        "Costs. A hosted cloud browser charges by the hour, by plan or by credits: Browserbase and Steel are pay-as-you-go, and Browser Use Cloud starts at $0.02 per browser-hour. Local tools on this page are mostly free and open-source.",
        "MCP servers. For browser automation through MCP, Playwright MCP and Chrome DevTools MCP are the names in our guide. See the browser automation MCP servers page for the full list.",
    )
    faq = (
        (
            "What is the best cloud browser for AI agents?",
            "Browserbase, Steel and Browser Use Cloud are the cloud browsers in our guide. "
            "Browserbase and Steel are pay-as-you-go hosted browsers. Browser Use Cloud starts at $0.02 per browser-hour. "
            "Pick the one whose plan matches how many sessions you run.",
        ),
        (
            "What is a cloud browser for AI agents?",
            "A cloud browser for AI agents is a hosted browser an agent rents by the hour, by plan or by credits, "
            "instead of running one on your own machine. It is the pick when you need many sessions, a proxy or captcha handling.",
        ),
        (
            "What browser tools for AI agents are on this page?",
            "The top-ranked tools on this page are Clipy, agent-browser, UI-TARS-desktop, Cua, Agent Desktop and Browser MCP. "
            "They are mostly desktop and computer-use agents. For a hosted cloud browser, see the guide.",
        ),
        (
            "What are the top browser automation tools that reduce costs?",
            "Local tools reduce costs: Clipy, agent-browser and UI-TARS-desktop run on your own machine with no browser-hour meter. "
            "A cloud browser charges by the hour, by plan or by credits. You still pay for the model either way.",
        ),
        (
            "What are the top browser automation services that scale?",
            "Browserbase, Steel and Browser Use Cloud are the cloud browsers in our guide. "
            "They are the pick when you need many sessions, a proxy or captcha handling. "
            "A local browser is faster to start and keeps logins on your computer.",
        ),
        (
            "What are the best MCP servers for browser automations for AI agents?",
            "Playwright MCP and Chrome DevTools MCP are the browser MCP servers in our guide. "
            "Playwright MCP drives a local browser through structured accessibility snapshots. "
            "Chrome DevTools MCP lets a coding agent control and inspect the Chrome already on your computer. "
            "See the browser automation MCP servers page for the full list.",
        ),
        (
            "What is an AI agent for browser automation?",
            "An AI agent for browser automation is software that opens a browser, clicks, types and reads the page for you. "
            "Browser Use, Stagehand, Skyvern and BrowserOS are the agent tools in our guide. "
            "Playwright MCP and Chrome DevTools MCP connect an assistant to a browser instead.",
        ),
        (
            "Where can I find AI tool web browser lists?",
            "The lists are this page, the how to choose a browser for AI agents guide, the best AI browser agents page, "
            "and the free and open-source browser agents page. The guide links all four.",
        ),
    )
    html_bits = (
        f'<p class="qa"><b>Quick answer:</b> {e(_BROWSING_QA)}</p>'
        + _choose_html(bullets).replace("How to choose", "Browser tools for AI agents", 1)
        + '<p style="margin:12px 0 0">See <a href="../guides/how-to-choose-a-browser-for-ai-agents.html">how to choose a browser for AI agents</a>.</p>'
        + faq_html(faq)
    )
    return html_bits, faq


def security_faq():
    """FAQ for /categories/security-governance.html."""
    return (
        (
            "What are the best PAM tools for agentic AI security?",
            "Infisical is the PAM pick in our directory: its listing names managing secrets, certificates and "
            "privileged access, including scoped credentials for AI agents. Check the listing for the access controls the maker names.",
        ),
        (
            "What are the best AI agent benchmarking platforms for security?",
            "No listing on this page calls itself a benchmarking platform for security. For testing an agent's security, "
            "AI-Infra-Guard scans agents, skills and MCP servers for risks, and Strix and PentAGI run penetration tests. "
            "Check each listing for the tests the maker names.",
        ),
        (
            "What are the AI agent governance platforms worth evaluating right now?",
            "Zenity, the Agent Governance Toolkit and Guardrails AI are the governance names on this page. "
            "Zenity's listing names security and governance for AI agents. The Agent Governance Toolkit is Microsoft's "
            "open-source toolkit for governing AI agents, with policy enforcement, identity and sandboxing. "
            "Guardrails AI validates and secures LLM inputs and outputs.",
        ),
        (
            "What should an AI agent policy enforcement software comparison cover?",
            "The Agent Governance Toolkit names policy enforcement, identity and sandboxing. Failproof AI names "
            "observability and policy enforcement. Guardrails AI validates LLM inputs and outputs. OpenAPPA is a "
            "deterministic guardrail with data-flow tracking. Read each listing for the policies the maker names.",
        ),
        (
            "What are the best AI agents for security questionnaires?",
            "Wolfia answers security questionnaires and reviews contracts. It is in our legal and compliance category, "
            "not this one. No listing on this page names security questionnaires. Check the listing for the documents the maker names.",
        ),
        (
            "What is the best AI agent for security questionnaires?",
            "Wolfia is the pick in our directory: its listing says it answers security questionnaires and reviews contracts. "
            "It is in our legal and compliance category.",
        ),
        (
            "What are the AI agent human oversight platforms worth evaluating?",
            "Elicitly is the human-in-the-loop pick in our directory: an MCP server for human-in-the-loop "
            "approvals over MCP elicitation. It is in our MCP servers category, not this one. "
            "Other listings describe approval steps on their own pages. Check the listing for the oversight the maker names.",
        ),
        (
            "What AI agent security solutions are worth evaluating for multi-agent systems?",
            "Zenity, the Agent Governance Toolkit and Guardrails AI are the governance and guardrail names on this page. "
            "Token Security covers non-human and AI agent identities. Read each listing for the systems the maker names.",
        ),
    )


def block_lead(path, rows, all_items):
    """Custom quick-answer lead for pages whose generic lead misses the search terms.

    Returns the lead text (plain, no HTML) or "" to keep the generic lead. Names come from the rows.
    """
    if path == "s/open-source-workflow-automation-tools.html":
        top = [x.get("name") or "" for x in rows[:3] if x.get("name")]
        return (
            "These are the top open source workflow automation tools in our directory, with our picks first, then by GitHub stars: "
            f"{_join(top)}. For an ai agent workflow open source pick, Langflow is the open-source agent builder on this page. "
            "For no code workflow automation software, n8n and Make are the no-code workflow tools in our directory."
        )
    if path == "categories/security-governance.html":
        return (
            "The AI agent security tools on this page cover governance, policy enforcement, guardrails and SOC work. "
            "For agentic ai security, start with Guardrails AI, Zenity and the Agent Governance Toolkit. "
            "For ai agent security solutions worth evaluating for multi-agent systems, Token Security covers "
            "non-human and AI agent identities."
        )
    return ""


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
