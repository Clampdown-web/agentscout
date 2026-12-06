"""Publish one paid Fast-Track listing (TASK-25 draft).

The per-payment publish path from CEO Grok's read-only audit of
origin/main 79f839a0fd3. The Stripe webhook (see
cloudflare-stripe-worker/README.md) marks a submission paid; this
script is what actually puts it live: it runs the same validation
free listings get (fast_track_precheck in
scripts/guards/listing_quality_gate.py, which covers Fast-Track rows
explicitly because the gate itself treats them as report-only), and
on a pass appends the tools.json row (fast_track + payment id), adds
the tool_rich.json entry, and runs scripts/feature_tool.py add
--reason=paid --expires=+7d. The morning build is the fallback: the
sweep in scripts/fasttrack_autopublish.py reads the same paid-records
file and publishes anything this script missed.

On a failure or a hold it exits non-zero and writes nothing for that
record (no tools.json row, no rich entry, no feature_tool call). The
owner chat notice is sent by CEO Grok after live verify; this script
only prints a one-line summary per publish for that notice.

Record shape (JSON list, data/fasttrack-paid.json -- the KV `sub:`
export, the same file the morning sweep reads):

    {"key": "sub:<id>", "name": ..., "website": ...,
     "category": ..., "pricing": ..., "audience": ..., "description": ...,
     "repo": "", "icon_url": "", "features": [...],
     "paid": true, "paid_at": <unix s>, "publish_after": <unix s>,
     "payment_id": "cs_... (or pi_...)", "amount_cents": 1500,
     "livemode": true, "hold": false,
     "pricing_checked": "2026-12-05" (stamped by the submit worker when it
     verifies pricing at submit time; the gate requires a pricing check
     date, so a record without one holds for the morning enrichment),
     "published_at": null, "published_slug": null}

Hold switch: data/fast_track_hold.json (scripts/fasttrack_hold.py).
Paused-safe: a missing or unreadable hold file means paused, and a
record whose payment id, submission key, or slug is on the hold list
is held. No per-payment rebuild happens here: the site rebuilds on
its normal schedule (the morning build, or the deploy hook the
webhook posts when it is wired).

Usage:
  python3 scripts/fast_track_publish.py data/fasttrack-paid.json
      [--tools tools.json] [--rich tool_rich.json]
      [--hold data/fast_track_hold.json]
      [--feature-tool scripts/feature_tool.py]
      [--now <unix>] [--dry-run] [--out updated-records.json]
Exit 0: every record published or skipped. Exit 1: any record held
or failed, or the global hold is on (nothing was written for it).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
GUARDS = SCRIPTS / "guards"
if str(GUARDS) not in sys.path:
    sys.path.insert(0, str(GUARDS))

import fasttrack_hold
import listing_quality_gate

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECORDS = ROOT / "data" / "fasttrack-paid.json"
DEFAULT_TOOLS = ROOT / "tools.json"
DEFAULT_RICH = ROOT / "tool_rich.json"
DEFAULT_FEATURE_TOOL = ROOT / "scripts" / "feature_tool.py"

REQUIRED_FIELDS = ("name", "website", "category", "pricing", "audience", "description")
LIVE_BASE = "https://agentscouthq.com"
FAST_TRACK_CENTS = 1500


def slugify(name: str) -> str:
    """Name-derived slug, the same rule build_site.py applies."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def _load_checkers() -> dict:
    """The repo checkers fast_track_precheck reuses. Each is None when
    its module is not in this checkout; the precheck then reports the
    missing check as a problem instead of publishing unchecked."""
    checkers: dict = {}
    try:
        from build_logocheck import problem as _logo

        checkers["logo_problem"] = _logo
    except Exception:
        checkers["logo_problem"] = None
    try:
        from check_mcp_links import check_link as _link

        checkers["check_link"] = _link
    except Exception:
        checkers["check_link"] = None
    try:
        from takedown_blocklist import blocked as _blocked

        checkers["takedown_blocked"] = _blocked
    except Exception:
        checkers["takedown_blocked"] = None
    try:
        import decision_guard as _dg

        if hasattr(_dg, "problem"):
            checkers["decision_problem"] = _dg.problem
        elif hasattr(_dg, "check"):
            checkers["decision_problem"] = _dg.check
        else:
            checkers["decision_problem"] = None
    except Exception:
        checkers["decision_problem"] = None
    return checkers


def _payment_of(record: dict) -> dict:
    return {
        "amount_cents": record.get("amount_cents", record.get("amount")),
        "livemode": record.get("livemode", True),
        "payment_id": (
            record.get("payment_id")
            or record.get("stripe_payment_id")
            or record.get("session_id")
            or ""
        ),
    }


def _row_for(record: dict, slug: str, tools: list) -> dict:
    return {
        "id": max((int(x.get("id") or 0) for x in tools), default=0) + 1,
        "slug": slug,
        "name": record.get("name"),
        "url": record.get("website"),
        "website": record.get("website"),
        "description": record.get("description"),
        "category": record.get("category"),
        "pricing": record.get("pricing"),
        "source": "Maker submission",
        "fast_track": True,
        "payment_id": _payment_of(record)["payment_id"],
    }


def _rich_entry_for(record: dict, slug: str) -> dict:
    return {
        "description": record.get("description") or "",
        "features": record.get("features") or [],
        "pricing": record.get("pricing") or "",
        "website": record.get("website") or "",
        "audience": record.get("audience") or "",
    }


def _default_feature_tool_runner(feature_tool: Path, slug: str) -> int:
    """Run feature_tool.py add --reason=paid --expires=+7d <slug>.
    Returns the exit code; a missing script is a failure, never a
    silent pass."""
    if not Path(feature_tool).exists():
        return 127
    result = subprocess.run(
        [sys.executable, str(feature_tool), "add",
         "--reason=paid", "--expires=+7d", slug],
        capture_output=True, text=True, check=False,
    )
    return result.returncode


def publish_one(record: dict, tools: list, rich: dict, *, hold: dict,
                seen_payment_ids: set, now: int, checkers: dict | None = None,
                run_feature_tool=None, feature_tool=None,
                rules: dict | None = None,
                dry_run: bool = False) -> tuple[str, str, str | None]:
    """One record's fate. Returns (action, reason, summary-or-None).

    "publish" -- paid, due, unheld, precheck passed, row + rich entry
                 staged, feature_tool exited 0. The caller writes the
                 files; this function only mutates the in-memory lists.
    "hold"    -- held, precheck failed, duplicate payment, or the
                 feature_tool step failed. Nothing is staged.
    "skip"    -- not paid, publish_after in the future, or already
                 published. Re-running is a no-op.
    """
    key = record.get("key") or record.get("name") or "?"
    if record.get("published_at") or record.get("published_slug"):
        return "skip", f"{key}: already published", None
    if not record.get("paid"):
        return "skip", f"{key}: not paid", None
    publish_after = record.get("publish_after")
    if publish_after is None:
        return "hold", f"{key}: no publish_after (cannot tell when it is due)", None
    if publish_after > now:
        return "skip", f"{key}: publish_after not reached yet", None
    slug = slugify(record.get("name") or "")
    reason = fasttrack_hold.hold_reason_for({**record, "slug": slug}, hold or {})
    if reason:
        return "hold", f"{key}: {reason}", None
    missing = [f for f in REQUIRED_FIELDS if not str(record.get(f) or "").strip()]
    if missing:
        return "hold", f"{key}: missing required field: {', '.join(missing)}", None
    payment = _payment_of(record)
    if not payment["payment_id"]:
        return "hold", f"{key}: payment id is missing (cannot match the payment to the submission)", None
    if payment["payment_id"] in seen_payment_ids:
        return "hold", f"{key}: payment id {payment['payment_id']} was already used", None
    if not slug:
        return "hold", f"{key}: cannot derive a slug from the name", None
    if any(str(x.get("slug") or "") == slug for x in tools):
        return "skip", f"{key}: already in the catalog as {slug}", None
    tool = {
        "slug": slug,
        "name": record.get("name"),
        "website": record.get("website"),
        "url": record.get("website"),
        "description": record.get("description"),
        "category": record.get("category"),
        "pricing": record.get("pricing"),
        "pricing_checked": record.get("pricing_checked"),
        "repo": record.get("repo") or "",
        "github": record.get("repo") or "",
        "audience_detail": record.get("audience") or "",
        "fast_track": True,
    }
    rich_for_tool = _rich_entry_for(record, slug)
    if rules is None:
        try:
            rules = listing_quality_gate.load_rules()
        except Exception as exc:
            return "hold", f"{key}: listing rules are not available in this checkout ({type(exc).__name__}: {exc})", None
    checkers = checkers if checkers is not None else _load_checkers()
    problems = listing_quality_gate.fast_track_precheck(
        tool, rich_for_tool, rules, payment=payment, **checkers)
    if problems:
        return "hold", f"{key}: precheck failed -- {'; '.join(problems)}", None
    if dry_run:
        return "publish", f"{key}: would publish as {slug} (dry run)", None
    runner = run_feature_tool or _default_feature_tool_runner
    code = runner(Path(feature_tool) if feature_tool else DEFAULT_FEATURE_TOOL, slug)
    if code != 0:
        return "hold", f"{key}: feature_tool add failed (exit {code}); nothing was written", None
    tools.append(_row_for(record, slug, tools))
    rich[slug] = _rich_entry_for(record, slug)
    seen_payment_ids.add(payment["payment_id"])
    record["published_at"] = now
    record["published_slug"] = slug
    summary = (
        f"Fast-Track live: {record.get('name')} ({slug}) -- "
        f"paid {record.get('paid_at')}, live {now} -- {LIVE_BASE}/tools/{slug}.html"
    )
    return "publish", f"{key}: published as {slug}", summary


def publish_paid(records: list, tools: list, rich: dict, *, hold: dict,
                 now: int | None = None, checkers: dict | None = None,
                 run_feature_tool=None, feature_tool=None,
                 rules: dict | None = None,
                 dry_run: bool = False) -> dict:
    """Publish every due paid record. Returns {"published", "held",
    "skipped", "summaries"}. Writes nothing itself; the caller writes
    tools / rich / records back when published is non-empty and not a
    dry run."""
    now = int(now) if now is not None else int(time.time())
    seen = {str(x.get("payment_id") or "") for x in tools
            if x.get("fast_track") and x.get("payment_id")}
    seen |= {str(r.get("payment_id") or r.get("stripe_payment_id") or "")
             for r in records if r.get("published_at")}
    seen.discard("")
    report: dict = {"published": [], "held": [], "skipped": [], "summaries": []}
    for record in records:
        if not isinstance(record, dict):
            report["held"].append("record is not a JSON object")
            continue
        try:
            action, reason, summary = publish_one(
                record, tools, rich, hold=hold, seen_payment_ids=seen,
                now=now, checkers=checkers, run_feature_tool=run_feature_tool,
                feature_tool=feature_tool, rules=rules, dry_run=dry_run)
        except Exception as exc:
            action, reason, summary = (
                "hold",
                f"{record.get('key') or '?'}: publish error ({type(exc).__name__}: {exc})",
                None,
            )
        report["published" if action == "publish" else "held" if action == "hold" else "skipped"].append(reason)
        if summary:
            report["summaries"].append(summary)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Publish paid Fast-Track listings (TASK-25 draft).")
    parser.add_argument("records", type=Path, help="JSON list of paid Fast-Track records (data/fasttrack-paid.json)")
    parser.add_argument("--tools", type=Path, default=None, help="catalog to append to (default: tools.json)")
    parser.add_argument("--rich", type=Path, default=None, help="rich entries file (default: tool_rich.json)")
    parser.add_argument("--hold", type=Path, default=None, help="hold-switch file (default: data/fast_track_hold.json)")
    parser.add_argument("--feature-tool", type=Path, default=None, help="feature_tool.py path (default: scripts/feature_tool.py)")
    parser.add_argument("--now", type=int, default=None, help="unix time (default: now)")
    parser.add_argument("--dry-run", action="store_true", help="validate and report without writing anything")
    parser.add_argument("--out", type=Path, default=None, help="write updated records JSON here (default: overwrite the input file)")
    args = parser.parse_args(argv)
    now = args.now if args.now is not None else int(time.time())
    try:
        records = json.loads(args.records.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"No paid records file at {args.records}; nothing to publish.")
        return 0
    except Exception as exc:
        print(f"Paid records file is unreadable ({type(exc).__name__}: {exc}); refusing to publish.")
        return 1
    if not isinstance(records, list):
        print("Paid records file is not a JSON list; refusing to publish.")
        return 1
    tools_path = args.tools or DEFAULT_TOOLS
    rich_path = args.rich or DEFAULT_RICH
    tools = json.loads(tools_path.read_text(encoding="utf-8")) if tools_path.exists() else []
    rich = json.loads(rich_path.read_text(encoding="utf-8")) if rich_path.exists() else {}
    if not isinstance(tools, list) or not isinstance(rich, dict):
        print("tools.json must be a list and tool_rich.json an object; refusing to publish.")
        return 1
    hold = fasttrack_hold.load_hold(args.hold)
    print(f"hold switch: {'ON (paused)' if fasttrack_hold.is_paused(hold) else 'OFF (live)'}"
          + (f" -- {hold.get('hold_reason')}" if hold.get("hold_reason") else ""))
    report = publish_paid(records, tools, rich, hold=hold, now=now,
                          feature_tool=args.feature_tool, dry_run=args.dry_run)
    for action in ("published", "held", "skipped"):
        print(f"\n{action} ({len(report[action])}):")
        for line in report[action]:
            print(f"  - {line}")
    if report["summaries"]:
        print("\nowner notice (one line per publish; CEO Grok sends the chat notice after live verify):")
        for line in report["summaries"]:
            print(f"  - {line}")
    if report["held"]:
        print("\nHeld or failed: nothing was written for those records.")
        return 1
    if args.dry_run or not report["published"]:
        return 0
    write_to = Path(args.out) if args.out else args.records
    write_to.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    tools_path.write_text(json.dumps(tools, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rich_path.write_text(json.dumps(rich, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {tools_path} ({len(tools)} listings), {rich_path}, {write_to}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
