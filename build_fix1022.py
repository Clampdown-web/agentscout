"""Write category <option>s into the homepage and /search/ panels at build time,
so the Category dropdown is full before any JS or data loads (Oct 22 2026)."""
import json, re, html
NEWSLETTER_TUESDAY=(
    ("Tuesday maker brief","Wednesday maker brief"),
    ("every Tuesday","every Wednesday"),
    ("Newsletter, every Tuesday","Newsletter, every Wednesday"),
    ("want the Tuesday","want the Wednesday"),
)
def apply_wednesday_newsletter(root="."):
    """The daily build used to leave Tuesday signup copy in pages this step never rewrote."""
    import os
    n=0
    skip={".git","node_modules","pagefind","preview","bot-packages"}
    for dirpath, dirs, files in os.walk(root):
        dirs[:]=[d for d in dirs if d not in skip]
        for fn in files:
            if not fn.endswith(".html"): continue
            path=os.path.join(dirpath, fn)
            try: s=open(path,encoding="utf-8").read()
            except OSError: continue
            nxt=s
            for old, new in NEWSLETTER_TUESDAY:
                nxt=nxt.replace(old, new)
            if nxt!=s:
                open(path,"w",encoding="utf-8").write(nxt)
                n+=1
    return n
FT_PILL_STYLE='<style id="ft-link-pills">.ft-pill-list{list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:10px 0 0;padding:0;width:100%;min-width:0;box-sizing:border-box}.ft-ranked-pills{margin-bottom:20px}.ft-pill-list>li{margin:0;padding:0;min-width:0;display:flex}main .ft-pill-list>li>a.chip{display:flex;align-items:center;justify-content:center;width:100%;min-width:0;min-height:44px;height:100%;margin:0;padding:7px 8px;font-size:13px;font-weight:400;line-height:1.2;text-align:center;text-decoration:none;white-space:normal;overflow-wrap:break-word;text-wrap:balance;box-sizing:border-box}main .ft-ranked-pills>li:first-child{grid-column:1/-1}main .ft-ranked-pills>li:first-child>a.chip{min-height:60px;padding:12px 16px;font-size:16px;font-weight:550}@media(min-width:600px){.ft-pill-list{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.ft-pill-list.ft-ranked-pills{grid-template-columns:repeat(2,minmax(0,1fr))}main .ft-pill-list>li>a.chip{font-size:14px;padding:8px 16px}main .ft-ranked-pills>li:first-child>a.chip{min-height:64px;font-size:16px;padding:12px 20px}}@media(min-width:1000px){.ft-pill-list.ft-ranked-pills{grid-template-columns:repeat(4,minmax(0,1fr))}main .ft-ranked-pills>li:not(:first-child)>a.chip{padding-left:6px;padding-right:6px;font-size:13px}}</style>'
def apply_free_tools_pills(s):
    """Turn only the free-tools hub's Ranked picks and role lists into rounded pills."""
    for marker in ("fthubbest","ftroles"):
        ranked=marker=="fthubbest"
        def convert(m):
            block=m.group(1)
            ul=re.search(r'<ul class="(?:guide-list|ft-pill-list(?: ft-ranked-pills)?)">(.*?)</ul>',block,re.S)
            if not ul: return m.group(0)
            items=[]
            for item in re.findall(r'<li>(.*?)</li>',ul.group(1),re.S):
                a=re.fullmatch(r'<a (?:class="chip" )?(href="[^"]+")>(.*?)</a>',item,re.S)
                if not a: raise ValueError("Unexpected free-tools link: "+item)
                items.append('<li><a class="chip" '+a.group(1)+'>'+a.group(2)+'</a></li>')
            if ranked and not any('href="best/open-source-mcp-servers.html"' in x for x in items):
                extra='<li><a class="chip" href="best/open-source-mcp-servers.html">Best open-source MCP servers</a></li>'
                pos=next((i for i,x in enumerate(items) if 'href="best/"' in x),len(items))
                items.insert(pos,extra)
            block=re.sub(r'<style id="ft-link-pills">.*?</style>','',block,flags=re.S)
            ul=re.search(r'<ul class="(?:guide-list|ft-pill-list(?: ft-ranked-pills)?)">.*?</ul>',block,re.S)
            cls="ft-pill-list ft-ranked-pills" if ranked else "ft-pill-list"
            replacement=(FT_PILL_STYLE if ranked else "")+'<ul class="'+cls+'">'+"".join(items)+'</ul>'
            block=block[:ul.start()]+replacement+block[ul.end():]
            return '<!--xl:'+marker+'-->'+block+'<!--/xl:'+marker+'-->'
        s=re.sub(r'<!--xl:'+marker+r'-->(.*?)<!--/xl:'+marker+r'-->',convert,s,flags=re.S)
    return s

def run(t=None):
    if t is None:
        d=json.load(open("tools.json",encoding="utf-8")); t=d if isinstance(d,list) else d["tools"]
    cats=sorted({x["category"] for x in t if x.get("category")},key=str.lower)
    opts="".join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in cats)
    for f,first in (("index.html",'<option value="all">Any category</option>'),("search/index.html",'<option value="">Any category</option>')):
        s=open(f,encoding="utf-8").read()
        if f.startswith("search/") and 'id="fcat"' not in s: continue  # /search/ is a forwarder now (Oct 23 2026)
        n,k=re.subn(r'(<select id="fcat"[^>]*>)(.*?)(</select>)',lambda m:m.group(1)+first+opts+m.group(3),s,count=1,flags=re.S)
        if not k: raise SystemExit(f"build_catopts: no #fcat in {f}")
        open(f,"w",encoding="utf-8").write(n)
    lighten(); agent_json(); refresh_rest_counts()
    apply_wednesday_newsletter()
    if __import__("os").path.exists("free-tools.html"):
        s=open("free-tools.html",encoding="utf-8").read()
        n=apply_free_tools_pills(hoist_head_tags(s))
        if n!=s: open("free-tools.html","w",encoding="utf-8").write(n)
    return len(cats)
def refresh_rest_counts():
    """free-tools-rest.html is a stashed directory tail the splitter no longer rewrites.
    Its video description still has to use the live MCP total."""
    import build_counts
    path="free-tools-rest.html"
    if not __import__("os").path.exists(path):
        return
    mcp=int(build_counts.require().get("mcp_servers") or 0)
    if not mcp:
        return
    s=open(path,encoding="utf-8").read()
    n=re.sub(r"\d[\d,]*\+? MCP servers", f"{mcp} MCP servers", s, count=1)
    if n!=s:
        open(path,"w",encoding="utf-8").write(n)

ONERR=''' onerror="var i=this,n=+(i.dataset.r||0);if(n<2){i.dataset.r=n+1;setTimeout(function(){i.src=i.src.split('?')[0]+'?r='+(n+1)},1500*(n+1))}else i.remove()"'''
# one shared logo-retry handler instead of ~300 bytes inline on every <img> (same behaviour)
RETRY='<script id="fx-retry">document.addEventListener("error",function(e){var i=e.target;if(!i||i.tagName!=="IMG"||!i.closest(".ico"))return;var n=+(i.dataset.r||0);if(n<2){i.dataset.r=n+1;setTimeout(function(){i.src=i.src.split("?")[0]+"?r="+(n+1)},1500*(n+1))}else i.remove()},true)</script>'
def unwrap_fx_rest(s):
    """Put a previously stashed tail back, so a second build starts from the full list."""
    s=re.sub(r'<script id="ft-paint">.*?</script>','',s,flags=re.S)
    m=re.search(r'<template id="fx-rest"><div id="fx-hold">(.*?)</div>(.*?)</template>', s, re.S)
    if not m:
        return s
    hold, rest=m.group(1), m.group(2)
    s=s[:m.start()]+rest+s[m.end():]
    idx=s.find('<ul id="fx-first"')
    if idx>=0:
        ul_end=s.find("</ul>", idx)
        s=s[:ul_end]+hold+s[ul_end:]
        s=s.replace(' id="fx-first"','',1)
    else:
        s=s.replace("</ul><p id=\"fx-morep\"", hold+"</ul><p id=\"fx-morep\"", 1)
    return s
def hoist_head_tags(s):
    """Put title, meta description and canonical back in <head> if a later pass left them in the body."""
    head_end=s.find("</head>")
    if head_end<0: return s
    patterns=(
        r"<title>.*?</title>",
        r'<meta name="description" content="[^"]*">',
        r'<link rel="canonical" href="[^"]*">',
    )
    found=[]
    for pat in patterns:
        m=re.search(pat, s, re.S)
        if m and m.start()>head_end:
            found.append(m.group(0))
    if not found: return s
    for block in found:
        s=s.replace(block, "", 1)
    head_end=s.find("</head>")
    return s[:head_end]+"".join(found)+s[head_end:]
def lighten():
    """TASK-28: no "Load more" and no fx-tail stash on new.html /
    free-tools.html. The shared 12-per-page pager (pagination.js) pages
    the full list client-side. Old fx-morep / fx-lm scripts and any
    previously stashed free-tools tail are stripped / unwrapped so the
    rebuild starts from the full list."""
    import re
    for f in ("new.html", "free-tools.html"):
        s=open(f,encoding="utf-8").read()
        # The directory tail lives in free-tools-rest.html so the first screen is not a 1.5MB download.
        if f=="free-tools.html" and s.count('href="tools/')<80 and __import__("os").path.exists("free-tools-rest.html"):
            continue
        if f=="free-tools.html":
            s=unwrap_fx_rest(s)
        s=s.replace(ONERR,"")
        s=re.sub(r'<script id="fx-retry">.*?</script>','',s,flags=re.S)
        s=re.sub(r'<p id="fx-morep".*?</p>','',s,flags=re.S)
        s=re.sub(r'<script id="fx-lm">.*?</script>','',s,flags=re.S)
        s=re.sub(r'<style id="fx-css">.*?</style>','',s,flags=re.S)
        s=re.sub(r'<script id="fx-boot">.*?</script>','',s,flags=re.S)
        s=re.sub(r'(<main\b[^>]*>)',lambda m:m.group(1)+RETRY,s,count=1)
        open(f,"w",encoding="utf-8").write(s)
def agent_json():
    import shutil; shutil.copyfile(".well-known/agent.json","agent.json")
if __name__=="__main__": print(run())
