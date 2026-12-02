"""Dated hold math for enriched tool pages.

The build does not call this module. data/index_hold.json and
data/index_admit.json do not noindex or hold a page. held_slugs remains so
the old batch dates can still be checked. A page that is already indexable
is not added to the copy_source set. Paid Fast-Track enrichment still runs
inside prepare_before_index, before that set is returned.
"""


def _quality_gate():
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent
    guards = root / "scripts" / "guards"
    if str(guards) not in sys.path:
        sys.path.insert(0, str(guards))
    import listing_quality_gate
    return listing_quality_gate, root


def prepare_before_index():
    """Enrich Fast-Track listings, then return unpublished copy_source slugs.

    Called from held_slugs, which the build runs before it promotes pages.
    A listing that already has an indexable page is not held. Does not write
    catalog files or change a page that is already indexable.
    """
    import json
    gate, root = _quality_gate()
    catalog = root / "tools.json"
    if not catalog.is_file():
        return set()
    tools = json.loads(catalog.read_text(encoding="utf-8"))
    rich_path = root / "tool_rich.json"
    rich = json.loads(rich_path.read_text(encoding="utf-8")) if rich_path.is_file() else {}
    if not isinstance(rich, dict):
        rich = {}
    gate.enrich_fast_track_before_flip(tools, rich)
    published = gate.indexable_slugs(root, "WORKTREE")
    return set(gate.held_slugs(tools, published=published))


def held_slugs(today, hold, state, cap=3):
    """Slugs that stay noindex. Updates `state` when a batch is released."""
    if not isinstance(hold, dict):
        return set()
    cap = max(int(cap or 0), 0)
    batches = []
    for item in hold.get("releases") or []:
        if not isinstance(item, dict):
            continue
        date = str(item.get("date") or "")
        slugs = [s for s in (item.get("slugs") or []) if isinstance(s, str) and s]
        if not date or not slugs or cap == 0:
            continue
        for i in range(0, len(slugs), cap):
            batches.append((date, slugs[i:i + cap]))
    released = set(state.get("hold_released_slugs") or [])
    release_day = state.get("hold_release_day") or ""
    pending = []
    for date, slugs in batches:
        still = [s for s in slugs if s not in released]
        if still and date <= today:
            pending.append((date, still))
    pending.sort()
    if release_day != today and pending:
        date, slugs = pending[0]
        released.update(slugs)
        state["hold_released_slugs"] = sorted(released)
        state["hold_release_day"] = today
        dates = list(state.get("hold_released") or [])
        if date not in dates:
            dates.append(date)
        state["hold_released"] = dates
    held = set()
    for date, slugs in batches:
        for slug in slugs:
            if slug not in released:
                held.add(slug)
    for slug in hold.get("slugs") or []:
        if isinstance(slug, str) and slug and slug not in released:
            held.add(slug)
    # After the dated-batch logic, so a copy hold cannot release or consume a slot.
    held.update(prepare_before_index())
    return held
