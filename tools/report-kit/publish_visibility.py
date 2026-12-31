#!/usr/bin/env python3
"""Publish the AI visibility check product page and the sample private report.

Run from the repo root:

    python3 tools/report-kit/publish_visibility.py

Prices and Stripe links for this page are read only from data/ai_visibility_check.json.
The MCP report template is not modified.
"""
from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_KIT = Path(__file__).resolve().parent
KIT = REPORT_KIT / "ai-visibility"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(REPORT_KIT))

import catalog  # noqa: E402
import csp as site_csp  # noqa: E402
import ga4  # noqa: E402
import publish_site  # noqa: E402
import teaser_form  # noqa: E402

_spec = importlib.util.spec_from_file_location("visibility_build_report", KIT / "build_report.py")
build_report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_report)

CSS_V = "202612290330"
ASSET_V = re.search(r'ASSET_V = "(\d+)"', (ROOT / "build_tasks.py").read_text(encoding="utf-8")).group(1)
PAGE_CSS = "ai-visibility-check.css?v=202612290416"
CROSS = 'For how a site shows up in web search and AI-style search, see the <a href="ai-visibility-check.html">AI visibility check</a>.'
REFUND_OLD = 'The offer is on the <a href="mcp-test-report.html">MCP server test report</a> page.'
REFUND_NEW = 'The offers are on the <a href="mcp-test-report.html">MCP server test report</a> page and the <a href="ai-visibility-check.html">AI visibility check</a> page.'


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def copy_assets() -> None:
    dest = ROOT / "assets" / "ai-visibility-report"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(KIT / "report.css", dest / "report.css")
    logo = dest / "logo"
    logo.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(KIT / "assets" / "logo" / "logo-mark-dark.svg", logo / "logo-mark-dark.svg")
    fonts = dest / "assets" / "fonts"
    fonts.mkdir(parents=True, exist_ok=True)
    for font in (KIT / "assets" / "fonts").glob("inter-*.ttf"):
        shutil.copyfile(font, fonts / font.name)


def render_pdf_and_sample() -> None:
    subprocess.run(
        [
            sys.executable,
            str(KIT / "build_report.py"),
            "--captures", str(KIT / "captures.json"),
            "--scorecard", str(KIT / "sample-scorecard.json"),
            "--html", str(KIT / "sample.html"),
            "--pdf", str(KIT / "samples" / "ai-visibility-check-sample-2026-12-28.pdf"),
            "--evidence-dir", str(KIT / "samples"),
            "--previews", str(ROOT / "assets" / "ai-visibility-report" / "previews"),
            "--robots", "noindex, nofollow",
        ],
        check=True,
        cwd=ROOT,
    )


def render_private(doc: dict) -> str:
    sample_slug = doc["sample_slug"]
    if len(sample_slug) < 24:
        raise SystemExit("sample_slug must be at least 24 characters")
    if "token" in sample_slug.lower():
        raise SystemExit("sample_slug must not use token naming")
    captures = json.loads((KIT / "captures.json").read_text(encoding="utf-8"))
    scorecard = json.loads((KIT / "sample-scorecard.json").read_text(encoding="utf-8"))
    model = build_report.build_model(captures, scorecard)
    report_dir = ROOT / "r" / sample_slug
    report_dir.mkdir(parents=True, exist_ok=True)
    pdf_src = KIT / "samples" / "ai-visibility-check-sample-2026-12-28.pdf"
    shutil.copyfile(pdf_src, report_dir / "report.pdf")
    for name in ("evidence.json", "evidence.csv"):
        src = KIT / "samples" / name
        if src.is_file():
            shutil.copyfile(src, report_dir / name)
    page = build_report.render_html(model, web={
        "fit": True,
        "logo_src": "/assets/ai-visibility-report/logo/logo-mark-dark.svg",
        "css_href": f"/assets/ai-visibility-report/report.css?v={CSS_V}",
        "robots": "noindex, nofollow",
        "csp": site_csp.POLICY,
        "referrer": "strict-origin-when-cross-origin",
        "pdf_href": "report.pdf",
    })
    page = ga4.apply(page, f"r/{sample_slug}/index.html")
    (report_dir / "index.html").write_text(page, encoding="utf-8")
    return sample_slug


def _offer_card(product: dict, doc: dict) -> str:
    price, url = catalog.selling(product, doc)
    label = "Buy the bundle" if product["id"] == "bundle" else "Buy the AI visibility check"
    return (
        f'<article class="report-offer">'
        f'<h2>{esc(product["name"])}</h2>'
        f'<p>{esc(product["blurb"])}</p>'
        f'<p class="report-price"><span class="now">${price}</span></p>'
        f'<p class="report-delivery">{esc(catalog.delivery_promise(product, doc))}</p>'
        f'<a class="btn primary" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'
        f'{publish_site.PAYNOTE}'
        f'</article>'
    )


def product_main(doc: dict, sample_slug: str) -> str:
    shown = [p for p in doc["products"] if p.get("on_page")]
    cards = "".join(_offer_card(p, doc) for p in shown)
    email = doc["questions_email"]
    scorecard = json.loads((KIT / "sample-scorecard.json").read_text(encoding="utf-8"))
    areas = "".join(f"<li>{esc(row)}</li>" for row in scorecard["scoring_method"])
    preview_dir = ROOT / "assets" / "ai-visibility-report" / "previews"
    previews = sorted(preview_dir.glob("page-*.webp")) or sorted(preview_dir.glob("page-*.png"))
    figures = []
    for path in previews:
        width, height = publish_site.png_size(path)
        n = path.stem.split("-")[-1]
        figures.append(
            f'<figure><img src="assets/ai-visibility-report/previews/{esc(path.name)}" alt="Sample report page {esc(n)}" '
            f'width="{width}" height="{height}" loading="lazy" decoding="async"><figcaption>Page {esc(n)}</figcaption></figure>'
        )
    sample_page = f"r/{sample_slug}/"
    sample_pdf = f"r/{sample_slug}/report.pdf"
    vis_price = next(p["price"] for p in doc["products"] if p["id"] == "ai-visibility")
    bundle_price = next(p["price"] for p in doc["products"] if p["id"] == "bundle")
    return f'''<div class="crumb"><a href="index.html">AgentScout</a> / AI visibility check</div>
<section class="calm">
<h1 style="text-align:left" data-pagefind-weight="10">AI visibility check</h1>
<p class="lede" style="margin-left:0;text-align:left">A written check of how one public site shows up when someone asks a real buyer question in web search and AI-style search. Rivals are scored on the same questions, and the report lists the sources those answers cite.</p>
<p class="quick-answer">The AI Visibility Check is a written check of how one public site shows up in web search and AI-style search for real buyer questions. It is for makers who want to see whether those answers mention, cite, or recommend the site, and which sources they use. The check is $29. The bundle with an MCP Server Test Report is $39.</p>
<p>{esc(catalog.delivery_promise(doc=doc))}. After you pay, email the public site URL to {esc(email)}.</p>
<div class="report-offers">{cards}</div>
<p class="report-ask"><a href="mailto:{esc(email)}">Questions? Email {esc(email)}</a></p>
{teaser_form.teaser_block("visibility")}
<p>Testing a public MCP server instead? See the <a href="mcp-test-report.html">MCP server test report</a>, or buy both in the bundle.</p>
<h2 style="font-size:19px;margin:28px 0 8px">What the check covers</h2>
<p>The score is 100 points, split across the questions a buyer or maker would actually type:</p>
<ul>{areas}</ul>
<p>Each prompt is scored on one rung: recommended, cited, mentioned, or absent. The same rung is recorded for the rivals named in the check. The report shows the buyer questions, the answer excerpts, the sources, where the site appears next to rivals, fact checks against the site, and the fixes in priority order.</p>
<p>This check uses public web search and AI-style search. It does not open signed-in chat products.</p>
<h2 style="font-size:19px;margin:28px 0 8px">What you get</h2>
<ul><li>A private branded web page. It is not in the sitemap.</li><li>The same report as a downloadable PDF.</li><li>The evidence as JSON and CSV.</li><li>One free retest of the same site within 30 days after delivery.</li></ul>
<h2 style="font-size:19px;margin:28px 0 8px">Sample report</h2>
<p>This sample is Ahrefs, tested December 28, 2026. Independent sample check. AgentScout is not affiliated with or endorsed by Ahrefs. The private page is not in the sitemap. The PDF is the same report.</p>
<p><a href="{esc(sample_page)}">Open the sample report</a> · <a href="{esc(sample_pdf)}">Download the sample PDF</a> · <a href="{esc(sample_page)}evidence.json">Download the sample evidence JSON</a> · <a href="{esc(sample_page)}evidence.csv">Download the sample evidence CSV</a></p>
<div class="report-pages">{''.join(figures)}</div>
<h2 style="font-size:19px;margin:28px 0 8px">FAQ</h2>
<h3 style="font-size:16px;margin:16px 0 6px">What does the check cover?</h3>
<p>How the site shows up in web search and AI-style search for real buyer questions. Rivals are compared on those questions. The report lists the cited sources and which of them already name the site. Signed-in chat products are not part of this check.</p>
<h3 style="font-size:16px;margin:16px 0 6px">What do I get?</h3>
<p>A private branded web page, a downloadable PDF, and the evidence as JSON and CSV. The page is noindex. After delivery you get one free retest of the same site within 30 days.</p>
<h3 style="font-size:16px;margin:16px 0 6px">How fast is delivery?</h3>
<p>{esc(catalog.delivery_promise(doc=doc))}.</p>
<h3 style="font-size:16px;margin:16px 0 6px">What does it cost?</h3>
<p>The check is ${vis_price}. The bundle with the MCP server test is ${bundle_price}.</p>
<h3 style="font-size:16px;margin:16px 0 6px">Can I get a refund?</h3>
<p>You get a full refund if you ask before testing starts, or if the site cannot be checked at all. Once the report is delivered, there is no refund. The full rules are on the <a href="refunds.html">refund policy</a>.</p>
</section>'''


def write_product_page(doc: dict, sample_slug: str) -> None:
    src = (ROOT / "mcp-test-report.html").read_text(encoding="utf-8")
    title = "AI visibility check · AgentScout"
    vis_price = next(p["price"] for p in doc["products"] if p["id"] == "ai-visibility")
    bundle_price = next(p["price"] for p in doc["products"] if p["id"] == "bundle")
    desc = (
        "How a public site shows up in web search and AI-style search for real buyer questions, with rivals and cited sources. "
        f"Private page and PDF. ${vis_price}. Bundle ${bundle_price}."
    )
    src = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", src, count=1, flags=re.S)
    src = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + esc(desc) + m.group(2), src, count=1)
    src = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + "https://agentscouthq.com/ai-visibility-check.html" + m.group(2), src, count=1)
    for prop in ("og:title", "og:description", "og:url", "twitter:title", "twitter:description"):
        value = {
            "og:title": title,
            "og:description": desc,
            "og:url": "https://agentscouthq.com/ai-visibility-check.html",
            "twitter:title": title,
            "twitter:description": desc,
        }[prop]
        name = "property" if prop.startswith("og:") else "name"
        src = re.sub(
            rf'(<meta {name}="{prop}" content=")[^"]*(")',
            lambda m, v=value: m.group(1) + esc(v) + m.group(2),
            src,
            count=1,
        )
    # Visible FAQ (product_main above) as structured data; keep the two in sync.
    faq = [
        ("What does the check cover?",
         "How the site shows up in web search and AI-style search for real buyer questions. Rivals are compared on those questions. The report lists the cited sources and which of them already name the site. Signed-in chat products are not part of this check."),
        ("What do I get?",
         "A private branded web page, a downloadable PDF, and the evidence as JSON and CSV. The page is noindex. After delivery you get one free retest of the same site within 30 days."),
        ("How fast is delivery?",
         catalog.delivery_promise(doc=doc) + "."),
        ("What does it cost?",
         f"The check is ${vis_price}. The bundle with the MCP server test is ${bundle_price}."),
        ("Can I get a refund?",
         "You get a full refund if you ask before testing starts, or if the site cannot be checked at all. Once the report is delivered, there is no refund. The full rules are on the refund policy."),
    ]
    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "name": title,
                "description": desc,
                "url": "https://agentscouthq.com/ai-visibility-check.html",
            },
            {
                "@type": "Product",
                "name": "AI Visibility Check",
                "description": desc + " " + catalog.delivery_promise(doc=doc) + ".",
                "url": "https://agentscouthq.com/ai-visibility-check.html",
                "offers": {
                    "@type": "Offer",
                    "price": str(vis_price),
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                    "url": "https://agentscouthq.com/ai-visibility-check.html",
                    "seller": {"@type": "Organization", "name": "AgentScout"},
                    "deliveryLeadTime": catalog.delivery_promise(doc=doc),
                },
            },
            {
                "@type": "Product",
                "name": "Bundle: MCP server test and AI visibility check",
                "description": "Both reports: the MCP server test and an AI visibility check of the site you name.",
                "url": "https://agentscouthq.com/ai-visibility-check.html",
                "offers": {
                    "@type": "Offer",
                    "price": str(bundle_price),
                    "priceCurrency": "USD",
                    "availability": "https://schema.org/InStock",
                    "url": "https://agentscouthq.com/ai-visibility-check.html",
                    "seller": {"@type": "Organization", "name": "AgentScout"},
                    "deliveryLeadTime": catalog.delivery_promise(doc=doc),
                },
            },
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
        ],
    }
    blob = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")

    def _swap_ld(match):
        raw = match.group(1)
        if '"@type": "WebPage"' in raw or '"@type":"WebPage"' in raw:
            return '<script type="application/ld+json">' + blob + "</script>"
        return match.group(0)

    src = re.sub(r'<script type="application/ld\+json">(.*?)</script>', _swap_ld, src, count=2, flags=re.S)
    src = src.replace("mcp-test-report.css?v=202611111902", PAGE_CSS)
    if "ai-visibility-check.css" not in src:
        src = src.replace(f'href="styles.css?v={ASSET_V}">', f'href="styles.css?v={ASSET_V}"><link rel="stylesheet" href="{PAGE_CSS}">', 1)
    main = product_main(doc, sample_slug)
    src = re.sub(r"(<main class=\"wrap\" data-pagefind-body>).*(</main>)", lambda m: m.group(1) + main + m.group(2), src, count=1, flags=re.S)
    src = teaser_form.stamp_teaser_assets(src)
    (ROOT / "ai-visibility-check.html").write_text(src, encoding="utf-8")


def stamp_visibility_links() -> int:
    changed = 0
    pattern = re.compile(
        r'(<a href="([^"]*)mcp-test-report\.html">MCP server test</a>)'
        r'(?!<a href="\2ai-visibility-check\.html">AI visibility check</a>)'
    )
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in publish_site.SKIP_WALK and not d.startswith(".")]
        for name in files:
            if not name.endswith(".html"):
                continue
            path = Path(dirpath) / name
            text = path.read_text(encoding="utf-8", errors="replace")
            new, n = pattern.subn(r'\1<a href="\2ai-visibility-check.html">AI visibility check</a>', text)
            if n and new != text:
                path.write_text(new, encoding="utf-8")
                changed += 1
    return changed


def patch_mcp_page() -> None:
    path = ROOT / "mcp-test-report.html"
    text = path.read_text(encoding="utf-8")
    block = f"<p>{CROSS}</p>"
    # Keep exactly one copy. A later republish must not stack a second paragraph.
    while f"{block}\n{block}" in text or f"{block}{block}" in text:
        text = text.replace(f"{block}\n{block}", block).replace(f"{block}{block}", block)
    if CROSS not in text:
        needle = '<div class="report-offers">'
        text = text.replace(needle, block + "\n" + needle, 1)
    if text != path.read_text(encoding="utf-8"):
        path.write_text(text, encoding="utf-8")


def _sitemap_blob() -> str:
    return "".join(p.read_text(encoding="utf-8") for p in sorted(ROOT.glob("sitemap*.xml")))


def patch_sitemap() -> None:
    blob = _sitemap_blob()
    loc = "https://agentscouthq.com/ai-visibility-check.html"
    if loc not in blob:
        path = ROOT / "sitemap-other.xml"
        if not path.is_file():
            path = ROOT / "sitemap.xml"
        text = path.read_text(encoding="utf-8")
        row = f"  <url><loc>{loc}</loc><lastmod>2026-12-28</lastmod></url>\n"
        anchor = "https://agentscouthq.com/mcp-test-report.html"
        if anchor not in text and anchor not in blob:
            raise SystemExit("sitemaps are missing the MCP test report URL")
        if "</urlset>" in text:
            text = text.replace("</urlset>", row + "</urlset>", 1)
            path.write_text(text, encoding="utf-8")
    if "/r/" in _sitemap_blob():
        raise SystemExit("a sitemap contains a private report URL")
    llms = ROOT / "llms.txt"
    llm = llms.read_text(encoding="utf-8")
    vis_price = next(p["price"] for p in catalog.load_visibility()["products"] if p["id"] == "ai-visibility")
    line = (
        "- [AI visibility check](https://agentscouthq.com/ai-visibility-check.html): "
        f"how a public site shows up in web search and AI-style search for real buyer questions, with a private page and PDF (${vis_price}). Delivered within 2 business days.\n"
    )
    if "ai-visibility-check.html" not in llm:
        mcp_line = next((row for row in llm.splitlines(True) if "mcp-test-report.html" in row), "")
        if not mcp_line:
            raise SystemExit("llms.txt is missing the MCP test report line")
        llm = llm.replace(mcp_line, mcp_line + line, 1)
        llms.write_text(llm, encoding="utf-8")
    else:
        llm = re.sub(
            r"- \[AI visibility check\]\(https://agentscouthq.com/ai-visibility-check.html\):[^\n]*\n",
            line,
            llm,
            count=1,
        )
        llms.write_text(llm, encoding="utf-8")


def patch_refunds() -> None:
    path = ROOT / "refunds.html"
    text = path.read_text(encoding="utf-8")
    if REFUND_OLD in text:
        text = text.replace(REFUND_OLD, REFUND_NEW, 1)
        path.write_text(text, encoding="utf-8")


def main() -> int:
    os.chdir(ROOT)
    doc = catalog.load_visibility()
    copy_assets()
    render_pdf_and_sample()
    sample_slug = render_private(doc)
    write_product_page(doc, sample_slug)
    patch_mcp_page()
    changed = stamp_visibility_links()
    patch_sitemap()
    patch_refunds()
    publish_site.patch_products(catalog.load_prices())
    print(f"published sample /r/{sample_slug}/ and /ai-visibility-check.html ({changed} pages linked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
