"""Fast-Track auto-publish engine (TASK-25 draft).

Repo-side engine: given a paid Fast-Track submission record, run the SAME
validation free listings get, and if it passes and the hold switch is off,
publish it into the catalog (tools.json) so the listing goes live on the
next site build. Triggered by the Stripe payment-succeeded event (the
Worker marks the record paid; see cloudflare-stripe-worker/README.md --
the Worker itself is a stub in this PR and waits for the owner) with
the morning build as the fallback sweep.

The morning build calls run_morning_sweep(catalog) from build_site.py,
right after the takedown filter and before the logo gate, so a newly
published entry gets its slug/use-cases, its tools.json write, and its
tool page from the same build. The sweep is a no-op when the paid-records
file is absent, and it never fails the build: a held or failed record is
reported, never raised.

Validation is NOT forked. The default validator is scripts/add_tools.py
verify() -- the same function the free-listing import runs -- plus the
same dedupe (dedupe_check.keys), takedown check (takedown_blocklist),
logo save (add_tools.save_logo), maker stamp (maker_flag.stamp_new) and
new-listing gate (guards/listing_quality_gate.blocks_for_new_listing).
Those repo modules are imported lazily, inside the functions that need
them, so importing this module touches no files and no network. A caller
may inject a different validator / helpers (the tests do); production
wiring passes none and gets the real ones.

Record shape (JSON, one per paid Fast-Track submission -- the shape the
webhook writes to KV under `sub:` keys, exported for the build as
data/fasttrack-paid.json):

    {"key": "sub:<id>", "name": ..., "website": ...,
     "category": ..., "pricing": ..., "audience": ..., "description": ...,
     "repo": "", "icon_url": "",
     "paid": true, "paid_at": <unix s>, "publish_after": <unix s>,
     "hold": false, "stripe_event": "evt_...", "amount_cents": 1500,
     "published_at": null, "published_slug": null}

publish_record(record, catalog, ...) returns (action, reason, notice):
  "publish" -- paid, due, unheld, validation passed, entry appended to
               the catalog in place, logo saved, record stamped with
               published_at / published_slug, notice built.
  "hold"    -- held (global or per-listing hold switch), validation
               failed, duplicate, blocklisted, or quality-gate blocked.
               The record is left unpublished with the reason.
  "skip"    -- not paid, publish_after still in the future, or already
               published (published_at set, or the slug is already in
               the catalog). Re-running the sweep is a no-op: a listing
               is never published twice.

Hold switch: data/fast_track_hold.json, keys "paused" and "holds" (see
scripts/fasttrack_hold.py). The owner flips it by editing that file
(paused true = paused, false = live; a slug, payment id, or submission
key in "holds" holds that one listing). Default is paused-safe: a
missing or unreadable config file means hold. The Worker-side instant
path has its own flag, KV key fasttrack:hold; flip both to fully
enable or pause auto-publish.

Owner notice: every publish appends one JSON notice record to
data/fasttrack-notices.json (tool, slug, live page link, paid time,
live time, plus the email shape from fasttrack_sweep.build_publish_notice
for the existing notice path to pick up). No chat API is invented here.

Usage (standalone):
  python3 scripts/fasttrack_autopublish.py data/fasttrack-paid.json
      [--catalog tools.json] [--config data/fast_track_hold.json]
      [--notices data/fasttrack-notices.json] [--now <unix>]
      [--dry-run] [--out updated-records.json]
With --catalog, the updated catalog is written back (the morning build
does not pass it: build_site.py dumps tools.json itself). --dry-run
validates and reports without writing anything.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

# Repo root is the parent of this file's directory (scripts/..). All
# default paths resolve from here, never from the working directory.
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECORDS = ROOT / "data" / "fasttrack-paid.json"
DEFAULT_CONFIG = ROOT / "data" / "fast_track_hold.json"
DEFAULT_NOTICES = ROOT / "data" / "fasttrack-notices.json"
DEFAULT_CATALOG = ROOT / "tools.json"

REQUIRED_FIELDS = ("name", "website", "category", "pricing", "audience", "description")
LIVE_BASE = "https://agentscouthq.com"

_sys_scripts = str(Path(__file__).resolve().parent)
if _sys_scripts not in sys.path:
    sys.path.insert(0, _sys_scripts)


def slugify(name: str) -> str:
    """Name-derived slug, the same rule build_site.py applies (SLUG_PIN
    aside: a new submission name is never pinned)."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def load_config(path=None) -> dict:
    """Read the hold-switch config through scripts/fasttrack_hold.py.
    Missing, unreadable, or malformed means hold: paused-safe, never
    publish on a config error. The returned dict carries both "paused"
    (canonical) and "hold" (legacy mirror) so older callers keep
    working."""
    import fasttrack_hold

    return fasttrack_hold.load_hold(Path(path) if path else DEFAULT_CONFIG)


def config_hold(cfg: dict) -> bool:
    """True when auto-publish is paused. Anything but an explicit
    false holds: the safe default is paused."""
    import fasttrack_hold

    return fasttrack_hold.is_paused(cfg)


def _load_add_tools():
    try:
        import add_tools

        return add_tools
    except Exception:
        return None


def _load_helpers():
    """The repo functions publish reuses. None when any is unavailable
    (the record then holds with a reason instead of publishing blind)."""
    try:
        import add_tools
        from dedupe_check import keys as _keys
        from takedown_blocklist import blocked as _blocked
        from maker_flag import stamp_new as _stamp_new

        sys.path.insert(0, str(Path(__file__).resolve().parent / "guards"))
        import listing_quality_gate as _lqg

        return {
            "keys": _keys,
            "blocked": _blocked,
            "save_logo": add_tools.save_logo,
            "stamp_new": _stamp_new,
            "stamp_copy_source": _lqg.stamp_copy_source,
            "blocks_for_new_listing": _lqg.blocks_for_new_listing,
        }
    except Exception:
        return None


def default_validate(record: dict) -> dict:
    """The real free-listing validation: add_tools.verify() on a row
    built from the submission record. Returns {"ok", "reasons",
    "entry", "logo"}. No network is touched when the record is missing
    a required field or names an unknown category/pricing: those fail
    before verify() is called."""
    add_tools = _load_add_tools()
    if add_tools is None:
        return {"ok": False, "reasons": ["free-listing validator (scripts/add_tools.py) is not available in this checkout"]}
    missing = [f for f in REQUIRED_FIELDS if not str(record.get(f) or "").strip()]
    if missing:
        return {"ok": False, "reasons": [f"missing required field: {f}" for f in missing]}
    if record.get("category") not in add_tools.CATS:
        return {"ok": False, "reasons": [f"unknown category: {record.get('category')!r}"]}
    if record.get("pricing") not in add_tools.PRICES:
        return {"ok": False, "reasons": [f"unknown pricing: {record.get('pricing')!r}"]}
    row = [
        str(record.get("repo") or ""),
        record["category"],
        record["pricing"],
        record["audience"],
        record["description"],
        record["name"],
        record["website"],
        str(record.get("icon_url") or ""),
    ]
    try:
        result = add_tools.verify(row)
    except AssertionError as exc:
        return {"ok": False, "reasons": [f"validation rejected the row ({exc})"]}
    except Exception as exc:  # network or GitHub error inside verify()
        return {"ok": False, "reasons": [f"validation error ({type(exc).__name__}: {exc})"]}
    if result.get("err"):
        return {"ok": False, "reasons": [str(result["err"])]}
    return {"ok": True, "reasons": [], "entry": result.get("e"), "logo": result.get("logo")}


def _build_notice(record: dict, slug: str, live_at: int) -> dict:
    """Owner notice record: tool, live page link, paid time, live time,
    plus the email shape the existing notice path sends. Falls back to
    a minimal record when fasttrack_sweep cannot be imported."""
    live_url = f"{LIVE_BASE}/tools/{slug}.html"
    email = None
    try:
        from fasttrack_sweep import build_publish_notice

        email = build_publish_notice(record, live_url, live_at)
    except Exception:
        email = {
            "to": "support@agentscouthq.com",
            "subject": f"Fast-Track live: {record.get('name') or record.get('key') or 'unknown tool'}",
            "text": f"A Fast-Track listing just went live.\n\nTool: {record.get('name') or ''}\nLive page: {live_url}\n",
            "html": "",
        }
    return {
        "kind": "fasttrack-live",
        "tool": record.get("name") or record.get("key") or "",
        "slug": slug,
        "live_url": live_url,
        "paid_at": record.get("paid_at"),
        "live_at": live_at,
        "submission_key": record.get("key") or "",
        "email": email,
    }


def publish_record(record: dict, catalog: list, *, root=None, now=None,
                    validate=None, helpers=None, hold_global=False) -> tuple[str, str, dict | None]:
    """One record's fate. validate(record) -> {"ok", "reasons",
    "entry", "logo"}; helpers is the dict from _load_helpers()."""
    root = Path(root) if root else ROOT
    now = int(now) if now is not None else int(time.time())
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
    if hold_global:
        return "hold", f"{key}: global hold flag is on (data/fast_track_hold.json)", None
    if record.get("hold"):
        return "hold", f"{key}: per-listing hold is set", None
    missing = [f for f in REQUIRED_FIELDS if not str(record.get(f) or "").strip()]
    if missing:
        return "hold", f"{key}: missing required field: {', '.join(missing)}", None
    validate = validate or default_validate
    try:
        result = validate(record)
    except Exception as exc:
        return "hold", f"{key}: validation error ({type(exc).__name__}: {exc})", None
    if not result.get("ok"):
        reasons = "; ".join(result.get("reasons") or ["validation failed"])
        return "hold", f"{key}: validation failed -- {reasons}", None
    entry = result.get("entry") or {}
    logo = result.get("logo")
    if not logo:
        return "hold", f"{key}: validation passed but returned no logo", None
    helpers = helpers if helpers is not None else _load_helpers()
    if helpers is None:
        return "hold", f"{key}: repo publish helpers are not available in this checkout", None
    slug = slugify(entry.get("name") or record.get("name") or "")
    if not slug:
        return "hold", f"{key}: cannot derive a slug from the name", None
    catalog_slugs = {str(x.get("slug") or "") for x in catalog}
    if slug in catalog_slugs:
        return "skip", f"{key}: already in the catalog as {slug}", None
    try:
        # keys() builds sets over a whole list, so compare the entry's
        # keys against the catalog alone.
        entry_keys = helpers["keys"]([entry])
        catalog_keys = helpers["keys"](catalog)
        clash = [kind for kind in ("name", "domain", "repo") if entry_keys[kind] & catalog_keys[kind]]
    except Exception as exc:
        return "hold", f"{key}: dedupe check failed ({type(exc).__name__}: {exc})", None
    if clash:
        return "hold", f"{key}: duplicate of an existing listing ({', '.join(clash)})", None
    try:
        if helpers["blocked"](name=entry.get("name", ""), url=entry.get("url", ""),
                               website=entry.get("website", ""), slug=slug,
                               repo=entry.get("repo") or entry.get("github") or ""):
            return "hold", f"{key}: takedown blocklist", None
    except Exception as exc:
        return "hold", f"{key}: blocklist check failed ({type(exc).__name__}: {exc})", None
    try:
        from declined_tools import log_line as _declined_log, match_tool as _declined_match
        _hit = _declined_match({**entry, "slug": slug})
        if _hit:
            print(_declined_log({"name": entry.get("name") or slug, "slug": slug, "why": _hit["why"], "reason": _hit["reason"]}))
            return "hold", f"{key}: declined submission ({_hit['why']}: {_hit['reason']})", None
    except Exception as exc:
        return "hold", f"{key}: declined-list check failed ({type(exc).__name__}: {exc})", None
    entry["slug"] = slug
    entry["id"] = (max((int(x.get("id") or 0) for x in catalog), default=0) + 1)
    entry["logo"] = f"assets/logos/{slug}.png"
    entry["source"] = "Maker submission"
    entry["fast_track"] = True
    try:
        helpers["stamp_new"](entry)
        helpers["stamp_copy_source"](entry, entry["source"])
        blocks = helpers["blocks_for_new_listing"](entry)
    except Exception as exc:
        return "hold", f"{key}: listing gate failed ({type(exc).__name__}: {exc})", None
    if blocks:
        return "hold", f"{key}: listing quality gate -- {'; '.join(blocks)}", None
    try:
        helpers["save_logo"](logo[0], str(root / entry["logo"]))
    except Exception as exc:
        return "hold", f"{key}: could not save logo ({type(exc).__name__}: {exc})", None
    catalog.append(entry)
    record["published_at"] = now
    record["published_slug"] = slug
    notice = _build_notice(record, slug, now)
    return "publish", f"{key}: published as {slug}", notice


def run_morning_sweep(catalog: list, *, root=None, records_path=None,
                      config_path=None, notices_path=None, now=None,
                      validate=None, helpers=None, dry_run=False,
                      records_out=None) -> dict:
    """The morning-build fallback sweep. Reads the paid-records file
    (missing file = nothing to do, never an error), the hold-switch
    config, and applies publish_record() to every record. Writes the
    updated records back and appends one notice record per publish,
    unless dry_run. Never raises for a bad record; per-record problems
    become holds. Returns {"published", "held", "skipped", "notices",
    "hold", "records_path"}."""
    root = Path(root) if root else ROOT
    now = int(now) if now is not None else int(time.time())
    records_path = Path(records_path) if records_path else DEFAULT_RECORDS
    config_path = Path(config_path) if config_path else DEFAULT_CONFIG
    notices_path = Path(notices_path) if notices_path else DEFAULT_NOTICES
    report = {"published": [], "held": [], "skipped": [], "notices": [],
              "hold": None, "records_path": str(records_path)}
    try:
        records = json.loads(records_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return report
    except Exception as exc:
        report["held"].append(f"records file unreadable ({type(exc).__name__}: {exc})")
        return report
    if not isinstance(records, list):
        report["held"].append("records file is not a JSON list")
        return report
    cfg = load_config(config_path)
    hold_global = config_hold(cfg)
    report["hold"] = hold_global
    if hold_global:
        report["held"].append(f"global hold is on ({cfg.get('hold_reason') or 'data/fast_track_hold.json'})")
    notices = []
    for record in records:
        if not isinstance(record, dict):
            report["held"].append("record is not a JSON object")
            continue
        try:
            action, reason, notice = publish_record(
                record, catalog, root=root, now=now, validate=validate,
                helpers=helpers, hold_global=hold_global)
        except Exception as exc:
            action, reason, notice = "hold", f"{record.get('key') or '?'}: sweep error ({type(exc).__name__}: {exc})", None
        report["published" if action == "publish" else "held" if action == "hold" else "skipped"].append(reason)
        if notice is not None:
            notices.append(notice)
            report["notices"].append(notice)
    if dry_run:
        return report
    write_to = Path(records_out) if records_out else records_path
    try:
        write_to.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:
        report["held"].append(f"could not write back records file ({type(exc).__name__}: {exc})")
    if notices:
        try:
            existing = []
            if notices_path.exists():
                existing = json.loads(notices_path.read_text(encoding="utf-8"))
                if not isinstance(existing, list):
                    existing = []
            existing.extend(notices)
            notices_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        except Exception as exc:
            report["held"].append(f"could not append notices ({type(exc).__name__}: {exc})")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Fast-Track auto-publish engine (TASK-25 draft).")
    parser.add_argument("records", type=Path, help="JSON list of paid Fast-Track records (data/fasttrack-paid.json)")
    parser.add_argument("--catalog", type=Path, default=None, help="catalog to publish into (default: read-only report; with this path the updated catalog is written back)")
    parser.add_argument("--config", type=Path, default=None, help="hold-switch config (default: data/fast_track_hold.json)")
    parser.add_argument("--notices", type=Path, default=None, help="notice records file (default: data/fasttrack-notices.json)")
    parser.add_argument("--now", type=int, default=None, help="unix time (default: now)")
    parser.add_argument("--dry-run", action="store_true", help="validate and report without writing anything")
    parser.add_argument("--out", type=Path, default=None, help="write updated records JSON here (default: overwrite the input file)")
    args = parser.parse_args(argv)
    now = args.now if args.now is not None else int(time.time())
    catalog = []
    catalog_path = args.catalog
    if catalog_path:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    cfg = load_config(args.config)
    print(f"hold switch: {'ON (paused)' if config_hold(cfg) else 'OFF (live)'}"
          + (f" -- {cfg.get('hold_reason')}" if cfg.get("hold_reason") else ""))
    report = run_morning_sweep(catalog, root=ROOT, records_path=args.records,
                               config_path=args.config, notices_path=args.notices,
                               now=now, dry_run=args.dry_run,
                               records_out=args.out)
    for action in ("published", "held", "skipped"):
        print(f"\n{action} ({len(report[action])}):")
        for line in report[action]:
            print(f"  - {line}")
    if report["notices"]:
        print(f"\nnotices ({len(report['notices'])}):")
        for notice in report["notices"]:
            print(f"  - {notice['tool']}: {notice['live_url']}")
    if not args.dry_run:
        if args.out:
            print(f"\nWrote {args.out}")
        if catalog_path:
            catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Wrote {catalog_path} ({len(catalog)} listings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
