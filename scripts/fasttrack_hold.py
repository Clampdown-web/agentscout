"""Fast-Track auto-publish hold switch (TASK-25 draft).

Canonical file: data/fast_track_hold.json:

    {"paused": true, "holds": [], "hold_reason": "...", "updated": "2026-12-05"}

- "paused": true (or missing) means auto-publish is off. Only an
  explicit false enables it. A missing, unreadable, or malformed file
  also means paused: the safe default is never to publish on a config
  error.
- "holds": a list of hold keys. A key may be a payment id (pi_... /
  cs_...), a submission key (sub:...), or a slug. A record whose payment
  id, submission key, or slug matches a key is held.
- The legacy file data/fasttrack-autopublish.json used key "hold"
  instead of "paused" and had no list; it is read the same way when
  present (paused = the hold value, holds = []).

One module, one rule: scripts/fast_track_publish.py, the
scripts/fasttrack_autopublish.py morning sweep, and the
scripts/guardrails/pr_check.py Fast-Track rule all read the hold file
through here. Nothing else reads it directly.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HOLD = ROOT / "data" / "fast_track_hold.json"
LEGACY_HOLD = ROOT / "data" / "fasttrack-autopublish.json"


def _normalize(raw: dict, source: str) -> dict:
    """One shape out, whatever the file held. Anything but an explicit
    false pauses: paused is True unless the file says false."""
    paused = raw.get("paused", raw.get("hold", True))
    holds = raw.get("holds") or raw.get("hold_list") or []
    if isinstance(holds, str):
        holds = [holds]
    return {
        "paused": paused is not False,
        "hold": paused is not False,
        "holds": [str(h).strip() for h in holds if str(h).strip()],
        "hold_reason": raw.get("hold_reason") or raw.get("reason") or None,
        "updated": raw.get("updated") or None,
        "source": source,
    }


def load_hold(path=None) -> dict:
    """Read the hold file. Missing, unreadable, or malformed means
    paused (never publish on a config error)."""
    path = Path(path) if path else DEFAULT_HOLD
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return _normalize({}, f"unreadable or missing ({path.name}); paused-safe")
    if not isinstance(raw, dict):
        return _normalize({}, f"not a JSON object ({path.name}); paused-safe")
    return _normalize(raw, path.name)


def is_paused(hold: dict) -> bool:
    """True when auto-publish is paused. Anything but an explicit false
    pauses."""
    if not isinstance(hold, dict):
        return True
    return hold.get("paused", hold.get("hold", True)) is not False


def hold_keys_for(record: dict) -> list[str]:
    """Every key a record can be held by: payment id, submission key,
    and slug (all as strings, blanks dropped)."""
    keys = []
    for field in ("payment_id", "stripe_payment_id", "key", "submission_key", "slug"):
        value = record.get(field)
        if value:
            keys.append(str(value).strip())
    return [k for k in keys if k]


def matches_hold(key: str, hold: dict) -> bool:
    """True when this one key is on the hold list."""
    if not key or not isinstance(hold, dict):
        return False
    return str(key).strip() in (hold.get("holds") or [])


def hold_reason_for(record: dict, hold: dict) -> str | None:
    """Why this record must not publish, or None when it may. The
    global pause is checked first; then the per-record keys."""
    if is_paused(hold):
        reason = (hold or {}).get("hold_reason") or "auto-publish is paused"
        return f"global hold is on ({reason})"
    for key in hold_keys_for(record or {}):
        if matches_hold(key, hold):
            return f"held: {key} is on the hold list"
    return None
