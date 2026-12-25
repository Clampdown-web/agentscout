#!/usr/bin/env python3
"""Verify the 25 general-purpose agent packages.

Checks required files, skill frontmatter, placeholder presence, a ban on
directory leakage, and that every helper exits 0 for --help and --dry-run.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def package_root() -> Path:
    """Site tree under review. Never the retired /workspace/agent-tool-finder default."""
    override = os.environ.get("AGENTSCOUT_ROOT")
    if override:
        return Path(override).resolve()
    return ROOT


BANNED = ("mcp.agentscouthq.com", "buy.stripe.com", "api/tools.json", "com.agentscouthq")
NOTICE_LINES = (
    "coreyhaines31 (MIT, (c) 2025 Corey Haines)",
    "ericosiu (MIT, (c) 2026 Single Grain)",
    "aaron-he-zhu (Apache-2.0, (c) 2024 Aaron He Zhu)",
    "kostja94 (MIT, (c) 2025 kostja94)",
)
FORBIDDEN_DIRS = {"tools", "clis", "connectors", "telemetry", "hooks"}
NET = re.compile(r"\b(?:urllib|requests|http\.client|socket|subprocess)\b|\bcurl\b|\bfetch\s*\(")
REQUIRED = (
    "SYSTEM.md",
    "START-HERE.md",
    "README-QUICKSTART.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".cursorrules",
    "LOVABLE.md",
    "LICENSE.txt",
    "THIRD_PARTY_NOTICES.md",
    "manifest.json",
    "setup_workspace.py",
    "context/business-profile.md",
    "routines/routines.json",
)


def compare_start_here(label: str, package_guide: Path, zip_path: Path) -> list[str]:
    """Compare the package guide with the zip copy. A broken zip is a reported problem."""
    if not zip_path.is_file():
        return [f"{label} zip missing for START-HERE comparison"]
    if not package_guide.is_file():
        return [f"{label} package START-HERE.md missing for comparison"]
    try:
        with zipfile.ZipFile(zip_path) as archive:
            if "START-HERE.md" not in archive.namelist():
                return [f"{label} zip has no START-HERE.md to compare"]
            archived = archive.read("START-HERE.md").decode("utf-8")
    except zipfile.BadZipFile:
        return [f"{label} START-HERE comparison could not read a broken zip"]
    if archived != package_guide.read_text(encoding="utf-8"):
        return [f"{label} root START-HERE.md differs from the package copy"]
    return []


def _unzip_ok(path: Path) -> bool:
    run = subprocess.run(["unzip", "-t", str(path)], capture_output=True, text=True)
    return run.returncode == 0


def _start_here_problems(label: str, path: Path) -> list[str]:
    from start_here import placeholder_problems

    problems = []
    if not path.is_file():
        return [f"{label} zip missing"]
    if not _unzip_ok(path):
        problems.append(f"{label} unzip -t failed")
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if "START-HERE.md" not in names:
                problems.append(f"{label} zip missing root START-HERE.md")
                return problems
            text = archive.read("START-HERE.md").decode("utf-8")
    except zipfile.BadZipFile:
        problems.append(f"{label} zip is not a zip")
        return problems
    if "support@agentscouthq.com" not in text:
        problems.append(f"{label} START-HERE.md missing support@agentscouthq.com")
    for issue in placeholder_problems(text):
        problems.append(f"{label} START-HERE.md {issue}")
    for needle in ("What's inside", "10-minute setup", "What to expect on the first run", "Import the template"):
        if needle not in text:
            problems.append(f"{label} START-HERE.md missing {needle}")
    return problems


def _audit(root: Path | None = None) -> tuple[list[str], dict]:
    """Read-only package check. Does not write the verification stamp."""
    root = (root or package_root()).resolve()
    packs = root / "bot-packages" / "25-agent-packs"
    # TASK-72 Phase 2: public ZIPs removed; local copies only in gitignored
    # staging, delivery from private R2. Any public ZIP is a problem.
    flagship = root / ".bot-zips-private" / "flagships"
    sys.path.insert(0, str(ROOT / "scripts"))
    from agent_pack_catalog import AGENTS
    from start_here import placeholder_problems, success_record
    bad = []
    passed = {}
    if len(AGENTS) != 25:
        bad.append(f"catalog has {len(AGENTS)} agents")
    for agent in AGENTS:
        before = len(bad)
        dest = packs / agent["slug"]
        if not dest.is_dir():
            bad.append(f"missing package {agent['slug']}")
            continue
        for rel in REQUIRED:
            if not (dest / rel).is_file():
                bad.append(f"{agent['slug']} missing {rel}")
        skill = dest / "skills" / agent["skill_slug"] / "SKILL.md"
        script = dest / "scripts" / agent["script"]
        if not skill.is_file():
            bad.append(f"{agent['slug']} missing skill")
        else:
            text = skill.read_text(encoding="utf-8")
            if not text.startswith("---\n"):
                bad.append(f"{agent['slug']} skill missing frontmatter")
            if not re.search(r"^name:\s+\S+", text, re.M):
                bad.append(f"{agent['slug']} skill missing name")
            if "description:" not in text.split("---", 2)[1]:
                bad.append(f"{agent['slug']} skill missing description")
        if not script.is_file():
            bad.append(f"{agent['slug']} missing script")
        notice = (dest / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
        for line in NOTICE_LINES:
            if line not in notice:
                bad.append(f"{agent['slug']} notice missing {line}")
        if "references only" not in notice.lower() or "own words" not in notice.lower():
            bad.append(f"{agent['slug']} notice does not say references were rewritten")
        readme = (dest / "README-QUICKSTART.md").read_text(encoding="utf-8")
        if "Built by AgentScout" not in readme:
            bad.append(f"{agent['slug']} README missing Built by AgentScout")
        blob_parts = []
        for path in dest.rglob("*"):
            if path.is_dir():
                if path.name in FORBIDDEN_DIRS:
                    bad.append(f"{agent['slug']} forbidden dir {path.relative_to(dest)}")
                continue
            if path.name == "partners.json":
                bad.append(f"{agent['slug']} has partners.json")
            if path.suffix == ".py":
                src = path.read_text(encoding="utf-8", errors="ignore")
                if NET.search(src):
                    bad.append(f"{agent['slug']} network call in {path.name}")
                blob_parts.append(src)
            elif path.suffix != ".zip":
                blob_parts.append(path.read_text(encoding="utf-8", errors="ignore"))
        blob = "\n".join(blob_parts)
        for token in BANNED:
            if token in blob:
                bad.append(f"{agent['slug']} contains {token}")
        if "Agent Agent" in blob:
            bad.append(f"{agent['slug']} doubles Agent Agent")
        manifest_doc = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        if manifest_doc.get("price_usd") != 35:
            bad.append(f"{agent['slug']} manifest price_usd {manifest_doc.get('price_usd')}")
        if manifest_doc.get("script") != f"scripts/{agent['script']}":
            bad.append(f"{agent['slug']} manifest script {manifest_doc.get('script')}")
        if manifest_doc.get("skill") != f"skills/{agent['skill_slug']}/SKILL.md":
            bad.append(f"{agent['slug']} manifest skill {manifest_doc.get('skill')}")
        for rel in ("manifest.json", "SYSTEM.md", "LOVABLE.md", "README-QUICKSTART.md", "AGENTS.md"):
            text = (dest / rel).read_text(encoding="utf-8")
            if "Agent Agent" in text or "Agent** agent" in text:
                bad.append(f"{agent['slug']} {rel} doubles Agent")
        phrases = {
            "accountant": "Monthly P&L Audit",
            "google-review-replier": "Escalation Guard",
            "social-media-manager": "Velocity Guard",
            "web-designer": "Responsive UI Audit",
            "market-researcher": "Sales Battlecards",
            "content-strategist": "1-to-5 Repurposer",
        }
        if agent["slug"] in phrases:
            skill_text = (dest / "skills" / agent["skill_slug"] / "SKILL.md").read_text(encoding="utf-8")
            if phrases[agent["slug"]] not in skill_text:
                bad.append(f"{agent['slug']} SKILL.md missing {phrases[agent['slug']]}")
        if "{{YOUR_COMPANY}}" not in blob or "{{YOUR_DOMAIN}}" not in blob:
            bad.append(f"{agent['slug']} missing company placeholders")
        for flag in ("--help", "--dry-run"):
            run = subprocess.run([sys.executable, str(script), flag], cwd=dest, capture_output=True, text=True)
            if run.returncode != 0:
                bad.append(f"{agent['slug']} {script.name} {flag} exit {run.returncode}")
        setup = subprocess.run([sys.executable, str(dest / "setup_workspace.py"), "--dry-run"], cwd=dest, capture_output=True, text=True)
        if setup.returncode != 0:
            bad.append(f"{agent['slug']} setup_workspace --dry-run exit {setup.returncode}")
        routines = json.loads((dest / "routines" / "routines.json").read_text(encoding="utf-8"))
        if not routines.get("routines"):
            bad.append(f"{agent['slug']} has no routines")
        guide = dest / "START-HERE.md"
        if not guide.is_file():
            bad.append(f"{agent['slug']} START-HERE.md missing")
        else:
            text = guide.read_text(encoding="utf-8")
            if "support@agentscouthq.com" not in text:
                bad.append(f"{agent['slug']} START-HERE.md missing support@agentscouthq.com")
            for issue in placeholder_problems(text):
                bad.append(f"{agent['slug']} START-HERE.md {issue}")
            for needle in ("What's inside", "10-minute setup", "What to expect on the first run", "Import the template"):
                if needle not in text:
                    bad.append(f"{agent['slug']} START-HERE.md missing {needle}")
        staged = root / ".bot-zips-private" / "roles" / f"{agent['slug']}.zip"
        if staged.is_file():
            bad.extend(_start_here_problems(agent["slug"], staged))
            bad.extend(compare_start_here(agent["slug"], guide, staged))
        if len(bad) == before:
            passed[agent["slug"]] = success_record(f"r2:agentscout-bot-zips/{agent['slug']}.zip")
    for path in sorted(flagship.glob("*.zip")):
        before = len(bad)
        bad.extend(_start_here_problems(path.stem, path))
        if len(bad) == before:
            passed[path.stem] = success_record(f"r2:agentscout-bot-zips/{path.name}")
    # Flagships have no source tree in the repo; without a staged local copy
    # carry their last verification record forward instead of dropping it.
    existing = {}
    stamp = root / "data" / "pack-verification.json"
    if stamp.is_file():
        try:
            existing = json.loads(stamp.read_text(encoding="utf-8")).get("packs") or {}
        except json.JSONDecodeError:
            existing = {}
    for slug, record in existing.items():
        if slug not in passed and str(record.get("zip", "")).startswith("r2:agentscout-bot-zips/agentscout-"):
            passed[slug] = record
    for public_dir in (packs / "zips", root / "bot-packages" / "zips"):
        for path in sorted(public_dir.glob("*.zip")):
            bad.append(f"public ZIP must not be published (TASK-72): {path.relative_to(root)}")
    return bad, passed


def main() -> int:
    from start_here import stamp_verification
    bad, passed = _audit()
    stamp_verification(passed)
    flagship = package_root() / ".bot-zips-private" / "flagships"
    print(f"bot zip packages: {len(bad)} problems, flagship zips staged {len(list(flagship.glob('*.zip')))}")
    for line in bad:
        print("FAIL", line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
