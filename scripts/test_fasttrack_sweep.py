"""Tests for fasttrack_sweep.py (Fast-Track auto-publish, TASK-25 draft).

Run: python3 scripts/test_fasttrack_sweep.py
No network, no KV, no live Stripe: validators are stubs, except the
live-link helper which is exercised only through its bad-input paths.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fasttrack_sweep import (  # noqa: E402
    build_publish_notice,
    decide,
    live_link_validate,
    publish_after_for,
    sweep,
)

NOW = 1796508000
PASS = {"ok": True, "reasons": ["stub pass"]}
FAIL = {"ok": False, "reasons": ["no logo"]}


def record(**overrides):
    base = {
        "key": "sub:deadbeef",
        "name": "Test Tool",
        "website": "https://example.com",
        "paid": True,
        "paid_at": NOW - 3600,
        "publish_after": NOW - 3600,
        "hold": False,
        "stripe_event": "evt_test_123",
        "amount_cents": 1500,
    }
    base.update(overrides)
    return base


def check(name, got, want):
    assert got == want, f"{name}: got {got!r}, want {want!r}"
    print(f"ok - {name}")


def main():
    # Cutover rule: before cutover -> +5d, on/after -> +10d.
    check("cutover before", publish_after_for(1000, 2000), 1000 + 5 * 86400)
    check("cutover on", publish_after_for(2000, 2000), 2000 + 10 * 86400)
    check("cutover after", publish_after_for(3000, 2000), 3000 + 10 * 86400)

    # decide() matrix.
    check("due + valid publishes", decide(record(), NOW, False, lambda r: PASS)[0], "publish")
    check("unpaid skips", decide(record(paid=False), NOW, False, lambda r: PASS)[0], "skip")
    check("already published skips", decide(record(published_at=NOW - 60), NOW, False, lambda r: PASS)[0], "skip")
    check("global hold holds", decide(record(), NOW, True, lambda r: PASS)[0], "hold")
    check("per-listing hold holds", decide(record(hold=True), NOW, False, lambda r: PASS)[0], "hold")
    check("future publish_after skips", decide(record(publish_after=NOW + 3600), NOW, False, lambda r: PASS)[0], "skip")
    check("missing publish_after holds", decide({k: v for k, v in record().items() if k != "publish_after"}, NOW, False, lambda r: PASS)[0], "hold")
    action, reason = decide(record(), NOW, False, lambda r: FAIL)
    check("failed validation holds", action, "hold")
    assert "no logo" in reason, reason
    print("ok - failed validation reason names the cause")

    # live_link_validate: bad inputs fail without touching the network.
    check("no website fails", live_link_validate({})["ok"], False)
    check("ftp URL fails", live_link_validate({"website": "ftp://example.com/x"})["ok"], False)
    check("bare string fails", live_link_validate({"website": "not a url"})["ok"], False)

    # Publish notice: tool name, live link, paid time, live time; escaped.
    notice = build_publish_notice(record(name="<b>Tool</b>"), "https://agentscouthq.com/tools/test-tool/", NOW)
    assert "Fast-Track live:" in notice["subject"], notice["subject"]
    assert "Live page: https://agentscouthq.com/tools/test-tool/" in notice["text"], notice["text"]
    assert "Paid (UTC):" in notice["text"] and "Live (UTC):" in notice["text"], notice["text"]
    assert "<b>Tool</b>" not in notice["html"] and "&lt;b&gt;Tool&lt;/b&gt;" in notice["html"], notice["html"]
    print("ok - publish notice carries name/link/paid/live times, escaped")

    # sweep(): stamps published_at on publish, leaves the rest alone.
    records = [
        record(),
        record(key="sub:held", hold=True),
        record(key="sub:free", paid=False),
    ]
    report = sweep(records, NOW, False, lambda r: PASS)
    check("sweep publishes 1", len(report["published"]), 1)
    check("sweep holds 1", len(report["held"]), 1)
    check("sweep skips 1", len(report["skipped"]), 1)
    check("published_at stamped", records[0]["published_at"], NOW)
    check("held record untouched", "published_at" in records[1], False)
    check("skipped record untouched", "published_at" in records[2], False)

    print("all fasttrack_sweep tests passed")


if __name__ == "__main__":
    main()
