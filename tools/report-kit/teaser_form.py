"""Shared free-teaser form markup for the two paid report pages."""
from __future__ import annotations

TEASER_JS_V = "202612290720"
TURNSTILE_HEAD = (
    '<link rel="preconnect" href="https://challenges.cloudflare.com">'
    "<script>window.asTsLoad=window.asTsLoad||function(){window.asTsLoaded=1};</script>"
)
TURNSTILE_SCRIPTS = (
    f'<script src="submit-turnstile.js?v={TEASER_JS_V}"></script>'
    f'<script src="report-teaser.js?v={TEASER_JS_V}"></script>'
)


def teaser_block(default_report: str) -> str:
    mcp_selected = " selected" if default_report == "mcp" else ""
    vis_selected = " selected" if default_report == "visibility" else ""
    target_label = "MCP server URL or GitHub repo" if default_report == "mcp" else "Website domain"
    placeholder = (
        "https://example.com/mcp or https://github.com/org/repo"
        if default_report == "mcp"
        else "example.com"
    )
    return f'''<section class="report-teaser" id="free-teaser">
<h2>Free teaser</h2>
<p>Ask for a free teaser: a basic score and one finding, sent by email. This is not an instant result. We email it within 2 business days. The paid report is the full write-up.</p>
<p><a class="btn" href="#free-teaser">Request a free teaser</a></p>
<form id="sf" class="teaser-form" action="javascript:void(0)" method="post" novalidate>
<label for="teaser-email">Email</label>
<input id="teaser-email" name="email" type="email" required maxlength="120" autocomplete="email" inputmode="email" placeholder="you@example.com">
<label for="teaser-report">Report type</label>
<select id="teaser-report" name="report" required>
<option value="mcp"{mcp_selected}>MCP Server Test Report</option>
<option value="visibility"{vis_selected}>AI Visibility Check</option>
</select>
<label for="teaser-target" id="teaser-target-label">{target_label}</label>
<input id="teaser-target" name="target" type="text" required maxlength="300" placeholder="{placeholder}">
<div aria-hidden="true" class="teaser-hp"><label for="company">Company (leave empty)</label><input id="company" name="company" type="text" tabindex="-1" autocomplete="off"></div>
<div id="sf-turnstile" data-sitekey="0x4AAAAAAFfaxf14aQF-sky1"></div>
<p id="sfts" role="status"></p>
<p id="sfts-retry-wrap" hidden><button type="button" class="btn" id="sfts-retry">Try verification again</button> <a href="mailto:support@agentscouthq.com?subject=Teaser%20request">Email support@agentscouthq.com</a></p>
<p id="serr" role="alert"></p>
<button id="sbtn" class="btn primary" type="submit">Request the free teaser</button>
</form>
<p id="teaser-done" hidden role="status">Request received. We will email a basic score and one finding within 2 business days. This is not an instant result.</p>
</section>'''


def stamp_teaser_assets(html: str) -> str:
    html = html.replace(
        '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=asTsLoad" async defer></script>',
        "",
    )
    if "challenges.cloudflare.com" not in html:
        html = html.replace('<meta name="viewport"', TURNSTILE_HEAD + '<meta name="viewport"', 1)
    if "report-teaser.js" not in html:
        html = html.replace("</body>", TURNSTILE_SCRIPTS + "</body>", 1)
    return html
