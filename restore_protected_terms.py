"""Restore protected title/meta terms that TASK-78 length trims dropped.

Guardrails (scripts/lint_seo_terms.py) fail when a tool page title no longer
contains the catalog product name, or when the title plus meta description
drops a protected term that was present on the base commit. Length caps may
still shorten copy, but they must not drop those terms. When keeping them
makes a meta description longer than 160 characters, the terms win.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import lint_seo_terms as lint  # noqa: E402

BRAND = " · AgentScout"


def _full_meta(x: dict) -> str:
    tail = f'. {x["category"]} tool; pricing: {(x.get("pricing_detail") or x["pricing"])}.'
    head = f'{x["name"]}: '
    s = head + str(x.get("description") or "").rstrip(".") + tail
    if len(s) < 120:
        s += " Alternatives and facts on AgentScout."
    return s


def _sources(tools: list[dict]) -> dict[str, list[str]]:
    rich = {}
    rp = ROOT / "tool_rich.json"
    if rp.is_file():
        rich = json.loads(rp.read_text(encoding="utf-8"))
    extra = ROOT / "data" / "quality_tool_extras.json"
    if extra.is_file():
        for slug, add in json.loads(extra.read_text(encoding="utf-8")).items():
            if isinstance(add, dict) and add.get("meta"):
                rich.setdefault(slug, {})
                if isinstance(rich[slug], dict):
                    rich[slug] = {**rich[slug], **add}
    overrides = {}
    op = ROOT / "data" / "seo_overrides.json"
    if op.is_file():
        overrides = json.loads(op.read_text(encoding="utf-8"))
    out: dict[str, list[str]] = {}
    for x in tools:
        slug = x["slug"]
        texts = [_full_meta(x), str(x.get("name") or "")]
        rec = rich.get(slug) if isinstance(rich, dict) else None
        if isinstance(rec, dict) and rec.get("meta"):
            texts.append(str(rec["meta"]))
        ov = overrides.get(f"tools/{slug}.html")
        if isinstance(ov, (list, tuple)):
            for part in ov[:2]:
                if part:
                    texts.append(str(part))
        out[slug] = texts
    return out


def _replace_title(page: str, new_title: str) -> str:
    esc = html.escape(new_title, quote=False)
    return re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc}</title>", page, count=1, flags=re.S)


def _replace_meta(page: str, new_meta: str) -> str:
    esc = html.escape(new_meta, quote=True)
    return re.sub(
        r'(<meta name="description" content=")[^"]*(")',
        lambda m: m.group(1) + esc + m.group(2),
        page,
        count=1,
    )


def restore(root: Path | None = None) -> int:
    root = root or ROOT
    tools = json.loads((root / "tools.json").read_text(encoding="utf-8"))
    sources = _sources(tools)
    changed = 0
    for x in tools:
        slug = x["slug"]
        path = root / "tools" / f"{slug}.html"
        if not path.is_file():
            continue
        page = path.read_text(encoding="utf-8")
        orig = page
        name = str(x.get("name") or "")
        title = lint.page_title(page)
        if name and name.lower() not in title.lower():
            new_title = name if name.endswith(BRAND.strip()) or name.endswith("AgentScout") else name + BRAND
            if not new_title.endswith(BRAND) and "AgentScout" not in new_title:
                new_title += BRAND
            page = _replace_title(page, new_title)
            title = lint.page_title(page)
        meta = lint.page_meta(page)
        head = " ".join(part for part in (title, meta) if part)
        wanted: list[str] = []
        seen = set()
        for src in sources.get(slug, []):
            for term in lint.protected_in(src):
                key = term.lower()
                if key not in seen:
                    seen.add(key)
                    wanted.append(term)
        missing = [term for term in wanted if not lint._term_present(head, term)]
        if missing:
            addition = ", ".join(missing)
            new_meta = (meta.rstrip() + " " + addition).strip() if meta else addition
            page = _replace_meta(page, new_meta)
        if page != orig:
            path.write_text(page, encoding="utf-8")
            changed += 1
    print(f"restored protected title/meta terms on {changed} tool pages")
    return changed


if __name__ == "__main__":
    restore()
