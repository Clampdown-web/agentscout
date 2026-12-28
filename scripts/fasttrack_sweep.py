"""Fast-Track morning fallback sweep (TASK-25 draft).

The Stripe webhook (cloudflare-image-worker-patches/fasttrack-webhook.js)
marks a paid Fast-Track submission paid and sets publish_after = paid time.
This sweep is what actually publishes it when the instant path cannot:
lite mode is on, no deploy hook is configured, or
the payment arrived outside a build. It is the morning build's fallback,
not a second publisher: the build that writes the page still runs the
full free-listing validation (logo gate, link check, thin-page rule --
scripts/add_tools.py `verify()` and the build-time checks) before the
page goes live. This module only decides, from records, which paid
listings are due; the caller passes the real validator in.

Record shape (JSON, one per paid Fast-Track submission -- the shape the
webhook writes to KV under `sub:` keys, exported for the build):

    {"key": "sub:<id>", "name": ..., "website": ...,
     "paid": true, "paid_at": <unix s>, "publish_after": <unix s>,
     "validation": {"liveLink": true, ...},
     "stripe_event": "evt_...", "amount_cents": 1500}

decide(record, now, validate) returns (action, reason):
  "publish" -- paid, publish_after reached, validator says ok.
  "hold"    -- the validator failed.
  "skip"    -- not paid, publish_after still in the future, or already
               published (published_at set).
sweep(records, now, validate) applies decide() to a list
and stamps published records with published_at.

The built-in validator, live_link_validate(), is the live-link slice
only (same rule the webhook runs: site URL must fetch 200). It is NOT
the full gate: a record it passes still needs the build's verify() call
for the logo gate and thin-page rule before the page goes live. The CLI
says so on every run. Production wiring passes a validator that calls
add_tools.verify() + the build-time checks; that wiring lives on the
morning-build side (Grok's computer), where the queue and the build
live -- see docs/fasttrack-auto-publish.md.

Usage:
  python3 scripts/fasttrack_sweep.py paid.json [--now <unix>]
      [--out updated.json]
Prints a report; with --out, writes the updated records (published_at
stamped on newly published ones). Reads/writes local JSON only; the
built-in validator is the only part that touches the network.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

DAY_SECONDS = 86400
FREE_WAIT_DAYS_BEFORE_CUTOVER = 5
FREE_WAIT_DAYS_DEC5_TO_DEC28 = 10
FREE_WAIT_DAYS_AFTER_CUTOVER = 30
FREE_WAIT_30_DAY_CUTOVER = int(datetime.datetime(2026, 12, 28, 8, 15, tzinfo=ZoneInfo('America/Los_Angeles')).timestamp())
FASTTRACK_NOTIFY_TO = "support@agentscouthq.com"


def publish_after_for(submitted_ts: int, cutover_ts: int) -> int:
    """The cutover rule in one place (docs/free-listing-wait-cutover.md).

    The cutover is the end of the Dec 5, 2026 morning batch (08:25 AM PT):
    submissions that got the 5-day in-review email in that batch keep the
    5-day wait. Submissions from then until before Dec 28, 2026, 08:15 AM
    PT keep their 10-day wait. Submissions received from Dec 28, 2026,
    08:15 AM PT onward get a 30-day review.
    Never rewrite an existing publish_after value.
    Fast-Track submissions do not use this: the webhook sets
    publish_after = paid time directly.
    """
    if submitted_ts < cutover_ts:
        wait = FREE_WAIT_DAYS_BEFORE_CUTOVER
    elif submitted_ts < FREE_WAIT_30_DAY_CUTOVER:
        wait = FREE_WAIT_DAYS_DEC5_TO_DEC28
    else:
        wait = FREE_WAIT_DAYS_AFTER_CUTOVER
    return submitted_ts + wait * DAY_SECONDS


def live_link_validate(record: dict, timeout: int = 15) -> dict:
    """Live-link slice only: the site URL must be http(s) and fetch 200.

    Returns {"ok": bool, "reasons": [...]}. This is NOT the full gate --
    logo and thin-page checks are deferred to the morning build.
    """
    website = (record.get("website") or "").strip()
    if not website:
        return {"ok": False, "reasons": ["no website URL on the submission"]}
    if not (website.startswith("http://") or website.startswith("https://")):
        return {"ok": False, "reasons": ["website URL must start with http:// or https://"]}
    try:
        req = urllib.request.Request(website, headers={"User-Agent": "AgentScout-fasttrack-sweep"}, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as res:
            if res.status != 200:
                return {"ok": False, "reasons": [f"website returned HTTP {res.status}"]}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return {"ok": False, "reasons": [f"website did not respond ({exc.__class__.__name__})"]}
    return {"ok": True, "reasons": ["live-link check passed; logo gate + thin-page rule still owed by the morning build"]}


def decide(record: dict, now: int, validate) -> tuple[str, str]:
    """One record's fate. validate(record) -> {"ok": bool, "reasons": [...]}."""
    key = record.get("key") or record.get("name") or "?"
    if not record.get("paid"):
        return "skip", f"{key}: not paid"
    if record.get("published_at"):
        return "skip", f"{key}: already published"
    publish_after = record.get("publish_after")
    if publish_after is None:
        return "hold", f"{key}: no publish_after (cannot tell when it is due)"
    if publish_after > now:
        return "skip", f"{key}: publish_after not reached yet"
    result = validate(record)
    if not result.get("ok"):
        reasons = "; ".join(result.get("reasons") or ["validation failed"])
        return "hold", f"{key}: validation failed -- {reasons}"
    return "publish", f"{key}: paid, due, validation passed"


def build_publish_notice(record: dict, live_url: str, live_at: int) -> dict:
    """Owner notice for a Fast-Track that just went live.

    Tool name, live page link, paid time, live time -- the (b) item in
    the auto-publish spec. Sent by the morning build/sweep; the webhook
    sends the payment-received notice instead (same shape, JS side).
    """
    from datetime import datetime, timezone
    import html as _html

    def iso(ts):
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        except (TypeError, ValueError, OSError):
            return str(ts)

    lines = [
        ("Tool", record.get("name") or record.get("key") or ""),
        ("Live page", live_url),
        ("Paid (UTC)", iso(record.get("paid_at"))),
        ("Live (UTC)", iso(live_at)),
        ("Submission key", record.get("key") or ""),
    ]
    text = "A Fast-Track listing just went live.\n\n" + "\n".join(f"{k}: {v}" for k, v in lines)
    rows = "".join(
        f"<tr><th align='left'>{_html.escape(str(k))}</th><td>{_html.escape(str(v))}</td></tr>" for k, v in lines
    )
    return {
        "to": FASTTRACK_NOTIFY_TO,
        "subject": f"Fast-Track live: {record.get('name') or record.get('key') or 'unknown tool'}",
        "text": text,
        "html": f"<p>A Fast-Track listing just went live.</p><table>{rows}</table>",
    }


def sweep(records: list, now: int, validate) -> dict:
    """Apply decide() to every record; stamp published ones in place."""
    report = {"published": [], "held": [], "skipped": []}
    for record in records:
        action, reason = decide(record, now, validate)
        if action == "publish":
            record["published_at"] = now
            report["published"].append(reason)
        elif action == "hold":
            report["held"].append(reason)
        else:
            report["skipped"].append(reason)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("records", type=Path, help="JSON list of Fast-Track records (as exported from KV)")
    parser.add_argument("--now", type=int, default=None, help="unix time (default: now)")
    parser.add_argument("--out", type=Path, default=None, help="write updated records JSON here")
    args = parser.parse_args(argv)
    import time

    now = args.now if args.now is not None else int(time.time())
    records = json.loads(args.records.read_text())
    print("PARTIAL VALIDATOR: live-link check only. Logo gate + thin-page rule")
    print("still owed by the morning build before any page goes live.")
    report = sweep(records, now, live_link_validate)
    for action in ("published", "held", "skipped"):
        print(f"\n{action} ({len(report[action])}):")
        for line in report[action]:
            print(f"  - {line}")
    if args.out:
        args.out.write_text(json.dumps(records, indent=2) + "\n")
        print(f"\nWrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
