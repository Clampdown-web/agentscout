#!/usr/bin/env python3
"""Render AgentScout maker badges in the indigo-cyan look.

Keeps each file's width, height, file name, and aria-label so existing embeds
update in place. Listed and featured badges also write matching PNG files.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BADGES = ROOT / "badges"

LOGO = (
    '<defs>'
    '<linearGradient id="aslogo" gradientUnits="userSpaceOnUse" x1="14.5" y1="15.5" x2="34.5" y2="35.5">'
    '<stop offset="0" stop-color="#818cf8"/><stop offset=".55" stop-color="#38bdf8"/>'
    '<stop offset="1" stop-color="#22d3ee"/></linearGradient>'
    '<linearGradient id="asborder" x1="0" y1="0" x2="1" y2="0">'
    '<stop offset="0" stop-color="#818cf8"/><stop offset=".55" stop-color="#38bdf8"/>'
    '<stop offset="1" stop-color="#22d3ee"/></linearGradient>'
    '</defs>'
    '<g transform="translate(10.5 11.5)">'
    '<circle cx="13.5" cy="13.5" r="7.5" fill="#2a4f86"/>'
    '<circle cx="13.5" cy="13.5" r="9" fill="none" stroke="{ring}" stroke-width="3"/>'
    '<path d="M20.3 20.3L28 28" stroke="{ring}" stroke-width="3.2" stroke-linecap="round"/>'
    '<path d="M13.5 8.2Q14.2 12.8 18.8 13.5Q14.2 14.2 13.5 18.8Q12.8 14.2 8.2 13.5Q12.8 12.8 13.5 8.2Z" fill="url(#aslogo)"/>'
    '</g>'
)


def badge_svg(width: int, height: int, aria: str, label: str, theme: str, featured: bool = False) -> str:
    dark = theme == "dark"
    fill = "#0E1015" if dark else "#ffffff"
    word = "#ffffff" if dark else "#111111"
    lab = "#22d3ee" if dark else "#0369a1"
    ring = "#ffffff" if dark else "#111111"
    accent = ""
    if featured:
        accent = (
            f'<rect x="8" y="{height - 6}" width="{width - 16}" height="2.5" rx="1.25" '
            f'fill="url(#asborder)" opacity=".55"/>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(aria, quote=True)}">'
        f'<rect x=".75" y=".75" width="{width - 1.5}" height="{height - 1.5}" rx="10" '
        f'fill="{fill}" stroke="url(#asborder)" stroke-width="1.5"/>'
        f'{LOGO.format(ring=ring)}'
        f'<text x="50" y="22" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="10.5" '
        f'font-weight="600" letter-spacing=".08em" fill="{lab}">{html.escape(label)}</text>'
        f'<text x="50" y="40" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="17" '
        f'font-weight="700" fill="{word}">AgentScout</text>'
        f'{accent}</svg>\n'
    )


def write_png(svg_path: Path) -> None:
    import cairosvg
    png = svg_path.with_suffix(".png")
    cairosvg.svg2png(url=str(svg_path), write_to=str(png), output_width=220, output_height=54)


def render_listed_featured() -> None:
    specs = [
        ("listed-light", "Listed on AgentScout", "LISTED ON", "light", False),
        ("listed-dark", "Listed on AgentScout", "LISTED ON", "dark", False),
        ("featured-light", "Featured on AgentScout", "FEATURED ON", "light", True),
        ("featured-dark", "Featured on AgentScout", "FEATURED ON", "dark", True),
    ]
    for stem, aria, label, theme, featured in specs:
        path = BADGES / f"{stem}.svg"
        path.write_text(badge_svg(220, 54, aria, label, theme, featured), encoding="utf-8")
        write_png(path)


def _attr(svg: str, name: str) -> str:
    m = re.search(rf'{name}="([^"]*)"', svg)
    return m.group(1) if m else ""


def render_rank() -> None:
    folder = BADGES / "rank"
    for path in sorted(folder.glob("*.svg")):
        old = path.read_text(encoding="utf-8")
        width = int(_attr(old, "width") or "220")
        height = int(_attr(old, "height") or "54")
        aria = html.unescape(_attr(old, "aria-label") or "Listed on AgentScout")
        m = re.search(r"Ranked #(\d+)", aria)
        label = f"RANKED #{m.group(1)}" if m else "LISTED ON"
        # Rank badges stay on the light treatment already used by those files.
        path.write_text(badge_svg(width, height, aria, label, "light"), encoding="utf-8")


def render_launch() -> None:
    folder = BADGES / "launch"
    for path in sorted(folder.glob("*.svg")):
        old = path.read_text(encoding="utf-8")
        width = int(_attr(old, "width") or "260")
        height = int(_attr(old, "height") or "54")
        aria = html.unescape(_attr(old, "aria-label") or "Launched on AgentScout")
        m = re.search(r"#(\d+)", aria)
        label = f"#{m.group(1)} THIS WEEK" if m else "LAUNCHED ON"
        path.write_text(badge_svg(width, height, aria, label, "dark"), encoding="utf-8")


def main() -> None:
    render_listed_featured()
    render_rank()
    render_launch()
    print("rendered maker badges")


if __name__ == "__main__":
    main()
