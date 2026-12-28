"""Mark or unmark a tool as featured (featured.json), then re-apply the Featured blocks.
  python3 scripts/feature_tool.py add <slug> --reason=badge_backlink [--expires=YYYY-MM-DD|+7d] [--scope=homepage,coding] [--note=...] [--amount=15]
  python3 scripts/feature_tool.py remove <slug>
  python3 scripts/feature_tool.py list
Reasons: badge_backlink (maker shows our badge/link; verify with scripts/check_badge.py first), editorial, paid (sets "paid": true -> "Sponsored").
--amount is the dollars paid for the placement; the homepage block orders paid placements by amount,
highest first, and sizes the card by it. Omit it and the builder counts a paid entry as $15 (Fast-Track).
Omitted --scope: a paid Fast-Track under $49 uses new + the tool's category; $49/$99 paid
placements use homepage + new + the tool's category; unpaid editorial uses homepage + category.
Homepage Featured is reserved for $49 and $99.
Nothing shows publicly until featured.json has an active entry."""
import json,sys,os,subprocess,datetime
from zoneinfo import ZoneInfo
REASONS={"badge_backlink","editorial","paid"}
def _today():
    return datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date()
def _expires(raw):
    """ISO date, or +Nd relative to today Pacific (Fast-Track publish passes +7d)."""
    if not raw: return ""
    if raw.startswith("+") and raw.endswith("d") and raw[1:-1].isdigit():
        return (_today()+datetime.timedelta(days=int(raw[1:-1]))).isoformat()
    return raw
def _catslug(category):
    import re
    return re.sub(r"[^a-z0-9]+","-",(category or "").lower()).strip("-")
def main(a):
    F=json.load(open("featured.json")) if os.path.exists("featured.json") else []
    tools=json.load(open("tools.json"))
    T={x["slug"]:x for x in tools}
    if not a or a[0]=="list":
        for f in F: print(f); return
    op,slug=a[0],a[1]; kw=dict(p[2:].split("=",1) for p in a[2:] if p.startswith("--") and "=" in p)
    F=[f for f in F if f.get("slug")!=slug]
    if op=="add":
        assert slug in T,f"unknown slug {slug}"
        r=kw.get("reason","editorial"); assert r in REASONS,f"reason must be one of {sorted(REASONS)}"
        e={"slug":slug,"reason":r,"since":_today().isoformat(),"paid":r=="paid"}
        exp=_expires(kw.get("expires"))
        if exp: e["expires"]=exp
        if kw.get("amount"): e["amount"]=int(kw["amount"])
        if kw.get("scope"): e["scope"]=kw["scope"].split(",")
        else:
            cat=_catslug(T[slug].get("category"))
            amt=int(e["amount"]) if e.get("amount") else (15 if e["paid"] else 0)
            if e["paid"] and amt<49: e["scope"]=["new",cat]
            elif e["paid"] and amt>=49: e["scope"]=["homepage","new",cat]
            else: e["scope"]=["homepage",cat]
        if kw.get("note"): e["note"]=kw["note"]
        F.append(e)
    json.dump(F,open("featured.json","w"),indent=1,ensure_ascii=False)
    subprocess.run([sys.executable,"build_featured.py"],check=False)
    print(op,slug,"->",len(F),"featured entries")
if __name__=="__main__": main(sys.argv[1:])
