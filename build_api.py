"""Generates api/tools.json (machine-readable daily feed for the AgentScout app) from tools.json."""
import json,os,datetime,re
import pacific
def tag(p):
    """Same classes as build_extras.ptag / pc() in index.html (Oct 21 2026 fix: 'Free' was tagged paid, 'Open source + cloud' free)."""
    p=(p or "").lower()
    if re.match(r"^(open|free$)",p): return "freemium" if "cloud" in p else "free"
    if "freemium" in p or "+ cloud" in p: return "freemium"
    if re.match(r"^(paid|usage|enterprise)",p): return "paid"
    return "unknown"
# Hand-checked platform overrides (Oct 20 2026 data cleanup): desktop editors were showing as "Web".
PLAT={"cursor":["Desktop (macOS, Windows, Linux)"],"windsurf":["Desktop (macOS, Windows, Linux)","IDE extension"],"zed":["Desktop (macOS, Windows, Linux)"],"trae":["Desktop (macOS, Windows, Linux)"],
 "github-copilot":["IDE extension","Web"],"lm-studio":["Desktop (macOS, Windows, Linux)"],"jan":["Desktop (macOS, Windows, Linux)"]}
def platforms(x):
    if x.get("slug") in PLAT: return PLAT[x["slug"]]
    a=x.get("audience","");c=x["category"]
    if a!="ready to use" or c in("frameworks","MCP servers","agent infra","evals & observability","memory & RAG","security & governance","sandboxes & code execution","models & local runtimes","DevOps & cloud","QA & testing","data & analytics","robotics & physical AI"): return ["Developer (API/SDK)"]+(["Self-host"] if "open" in x["pricing"].lower() else [])
    return ["Web"]
GOALS={"coding":["coding","app builders","sandboxes & code execution","DevOps & cloud","QA & testing","data & analytics"],"research":["research","browser/computer use","education & tutoring"],"crypto":["crypto"],"writing":["productivity","models & local runtimes"],"media":["voice","vision","film & TV production","video generation","film & TV audio","music production","image generation","graphic design & branding","3D & concept art","photography & photo editing"],"automation":["no-code builders","browser/computer use","personal agents","frameworks","MCP servers","agent infra","memory & RAG","finance & accounting","legal & compliance","HR & recruiting","e-commerce & retail","healthcare & biotech","robotics & physical AI"],"support":["customer support","sales & marketing","business agents"]}
KW={"crypto":["crypto","wallet","trading","defi","onchain","token"],"support":["support","customer","helpdesk"],"writing":["writ","content","copy"],"media":["video","voice","image","speech"]}
def goals(x):
    txt=(x["name"]+" "+x["description"]).lower()
    out=sorted({g for g,c in GOALS.items() if x["category"] in c}|{g for g,k in KW.items() if any(w in txt for w in k)})
    # Nov 9 2026: "Supports selected … integrations" is not a customer-support product.
    if x.get("slug")=="1zheai": out=[g for g in out if g!="support"]
    return out
# DIY hardware/firmware projects: real voice projects, but not ready-made voice agents, so free-tool picks rank them after software.
HW={"xiaozhi-esp32","elatoai"}
DEV_CATS=("coding","frameworks","MCP servers","agent infra","DevOps & cloud","QA & testing")  # always developer tools, even when "ready to use" (Cursor is not "no code needed")
def skill(x):
    if x["category"] in DEV_CATS: return "developer"
    return "no-code" if x.get("audience")=="ready to use" or x["category"] in("no-code builders","app builders","personal agents","business agents","customer support","sales & marketing") else "developer"
LIC=__import__("re").compile(r"\b(AGPL[- ]?v?3(?:\.0)?|LGPL[- ]?v?[23](?:\.\d)?|GPL[- ]?v?[23](?:\.0)?|Apache[- ]?2(?:\.0)?|MIT|BSD[- ]?[23]-?Clause|BSD|MPL[- ]?2(?:\.0)?|Elastic License(?: 2\.0)?|SSPL)\b",2)
def lic(x):
    m=LIC.search((x.get("pricing_detail") or "")+" "+x.get("description",""))
    if not m: return ""
    v=m.group(1).replace(" ","-")
    return "Apache-2.0" if v.lower().startswith("apache") else v
def build(t):
    os.makedirs("api",exist_ok=True)
    import sys
    from pathlib import Path
    _scripts=str(Path(__file__).resolve().parent/"scripts")
    if _scripts not in sys.path: sys.path.insert(0,_scripts)
    import link_health as _lh
    _hidden=_lh.hidden_slugs()
    tools=[]
    for x in t:
        if x.get("slug") in _hidden: continue
        f=[x["pricing_detail"] or x["pricing"]]
        if x.get("maturity"): f.append(x["maturity"])
        if x.get("github_stars"): f.append(f"{x['github_stars']:,} GitHub stars")
        f+= [u.capitalize() for u in x.get("use_cases",[]) if u!=x["category"]]
        _dead=str(x.get("link_status") or "").strip().lower()=="dead"
        item={"name":x["name"],"slug":x["slug"],"url":"" if _dead else x["url"],"website":"" if _dead else x.get("website",""),"github":x.get("github",""),"category":x["category"],
          "description":x["description"],"key_features":f,"pricing":x.get("pricing_detail") or x["pricing"],
          "price_tag":tag(x["pricing"]),"platforms":platforms(x),"date_added":x.get("added") or x.get("verified"),"added":x.get("added"),"source":x.get("source"),
          "goals":goals(x),"skill":skill(x),"weekly_pick":bool(x.get("featured")),"new":bool(x.get("new")),"seed":bool(x.get("seed")),"new_this_week":(not x.get("seed")) and (x.get("added") or "")>=(datetime.datetime.now(__import__("zoneinfo").ZoneInfo("America/Los_Angeles")).date()-datetime.timedelta(days=6)).isoformat(),"repo":x.get("repo"),"github_stars":x.get("github_stars"),"open_source":x["pricing"].lower().startswith("open"),"license":lic(x),"tags":x.get("use_cases",[])+x.get("tags",[])+(["hardware"] if x.get("slug") in HW else []),"hybrid":"hybrid" in x.get("tags",[]),"logo":(f"https://agentscouthq.com/{x['logo']}" if x.get("logo") else None),
          "page":f"https://agentscouthq.com/tools/{x['slug']}.html"}
        if x.get("maker_submitted"):
            item["maker_submitted"]=True
            item["submitted"]=x.get("submitted") or x.get("added")
        if _dead:
            item["link_status"]="dead"
            if x.get("checked"): item["checked"]=x["checked"]
        tools.append(item)
    lc=max((x.get("verified") or "") for x in t)
    json.dump({"version":1,"generated":pacific.iso(),"updated":pacific.iso(),"last_checked":lc,"count":len(tools),"total_tools":len(tools),"tools":tools},open("api/tools.json","w"),indent=1,ensure_ascii=False)
    # small file for the homepage "Recently added" stats (stats.js.html), so the homepage doesn't download the full 1.5 MB API
    stats=[]
    for x in t:
        row={"category":x.get("category"),"added":x.get("added"),"seed":bool(x.get("seed"))}
        if x.get("catalog_only"): row["catalog_only"]=True
        stats.append(row)
    json.dump({"last_checked":lc,"tools":stats},open("api/stats.json","w"),separators=(",",":"),ensure_ascii=False)
if __name__=="__main__": build(json.load(open("tools.json")))
