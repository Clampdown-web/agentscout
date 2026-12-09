"""Verify and append tools to tools.json.
Input TSV columns: repo_or_blank  category  pricing  audience  description  [name]  [website]  [icon_url]
  - repo: owner/name on GitHub (or blank for closed products; then name+website required)
Checks: GitHub repo exists & not archived, website returns 200 (bot-blocked 403 => website dropped, github kept),
logo = site apple-touch-icon / icon >=64px, else a logo/icon file in the repo, else the GitHub owner avatar ONLY if the owner is an Organization (never a personal User avatar); dedupe by name/domain/repo against tools.json.
Usage: python3 scripts/add_tools.py batch.tsv [--source="GitHub"|"MCP registry"|"awesome lists"|...] [--catalog-only] [--maker-submitted] [--dry]
Each new tool is stamped added=today and source; build_site.py then refreshes the homepage Recently added section, new.html and llms.txt.
A submit-form source ("Submission" or "Maker submission", any case) always sets maker_submitted and submitted (Pacific YYYY-MM-DD). --maker-submitted does the same for any other source. --catalog-only cannot be combined with either.
 [--cache=discovered.json from discover_github.py]"""
import os,sys,json,re,io,requests,concurrent.futures as cf
from urllib.parse import urljoin,urlparse
sys.path.insert(0,'scripts'); from dedupe_check import norm,dom,keys
from takedown_blocklist import blocked as _takedown_blocked
from declined_tools import log_line as _declined_log, match_tool as _declined_match
from maker_flag import is_submission_source, stamp_new
from check_mcp_links import public
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
GH={"Accept":"application/vnd.github+json","User-Agent":"agentscout"}
def _gh_token():
  import os,subprocess
  t=os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
  if not t:
    try: t=subprocess.check_output(["gh","auth","token"],text=True,stderr=subprocess.DEVNULL).strip()
    except Exception: t=""
  return t
_tok=_gh_token()
if _tok: GH["Authorization"]=f"Bearer {_tok}"
BADHOST=re.compile(r'(linkedin|discord|deepwiki|arxiv|twitter|x\.com|youtube|aka\.ms|bilibili|notion\.site|go\.novu)',re.I)
def _host_is(url, root):
    raw = str(url or "").strip()
    if "://" not in raw:
        raw = "https://" + raw
    host = (urlparse(raw).hostname or "").lower().rstrip(".")
    return host == root or host.endswith("." + root)
CATS={"frameworks","coding","MCP servers","agent infra","evals & observability","voice","browser/computer use","research","no-code builders","business agents","personal agents","app builders","vision","games","crypto","productivity","models & local runtimes","memory & RAG","customer support","sales & marketing","security & governance","sandboxes & code execution","film & TV production","video generation","film & TV audio","music production","image generation","graphic design & branding","3D & concept art","photography & photo editing","data & analytics","DevOps & cloud","QA & testing","finance & accounting","legal & compliance","HR & recruiting","education & tutoring","healthcare & biotech","e-commerce & retail","robotics & physical AI"}
PRICES={"Open source","Freemium","Open source + cloud","Paid","Usage-based","Enterprise","See site","Open weights","Open standard"}
def is_identicon(im):
  """GitHub default avatar: #f0f0f0 background + one flat colour in a 5x5 grid."""
  from PIL import Image
  import collections
  px=list(im.convert('RGB').resize((64,64),Image.NEAREST).getdata())
  near=lambda a,b,d:all(abs(p-q)<=d for p,q in zip(a,b))
  if sum(near(p,(240,240,240),8) for p in px)<0.2*len(px): return False
  rest=[p for p in px if not near(p,(240,240,240),14)]
  if not rest: return False
  fg=collections.Counter(rest).most_common(1)[0][0]
  if sum(near(p,fg,30) for p in rest)<0.85*len(rest): return False
  g=im.convert('L').resize((64,64)); f=g.transpose(Image.FLIP_LEFT_RIGHT)  # identicons are mirror-symmetric
  return sum(abs(a-b)<24 for a,b in zip(g.getdata(),f.getdata()))>=0.95*64*64
def open_public(u, timeout):
  """GET a public http(s) URL. Redirects are followed only when public() accepts the next hop."""
  if not public(u): return None
  r=requests.get(u,headers=UA,timeout=timeout,allow_redirects=False)
  hops=0
  while r.is_redirect and hops<3:
    loc=r.headers.get("Location") or ""
    nxt=urljoin(getattr(r,"url",None) or u, loc)
    if not public(nxt): return None
    u=nxt; hops+=1
    r=requests.get(u,headers=UA,timeout=timeout,allow_redirects=False)
  return None if r.is_redirect else r
def getimg(u):
  from PIL import Image
  try:
    r=open_public(u,12)
    if r is None: return None
    if r.status_code!=200: return None
    data=r.content
    if u.split('?')[0].endswith('.svg') or data.lstrip()[:5] in (b'<svg ',b'<?xml'):
      import cairosvg; data=cairosvg.svg2png(bytestring=data,output_width=128,output_height=128)
    im=Image.open(io.BytesIO(data))
    if im.format=='ICO': im.size=max(im.ico.sizes())
    im.load()
    if min(im.size)<64: return None
    ex=im.convert('RGB').getextrema()
    if all(a==b for a,b in ex): return None  # reject blank single-color images
    return None if is_identicon(im) else im  # reject GitHub default identicons (logo audit Oct 18 2026)
  except Exception: return None
def save_logo(im, path):
  """RGB or RGBA PNG, at least 64px, at most 20 KB. Flattened so palette transparency cannot blank it."""
  from PIL import Image
  im=im.convert("RGBA")
  bg=Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); im=bg.convert("RGB")
  im.thumbnail((128,128), Image.LANCZOS)
  if min(im.size)<64:
    im=im.resize((64,64), Image.LANCZOS)
  for side in (128,112,96,80,72,64):
    trial=im.copy(); trial.thumbnail((side,side), Image.LANCZOS)
    if min(trial.size)<64: trial=trial.resize((64,64), Image.LANCZOS)
    buf=io.BytesIO(); trial.save(buf, format="PNG", optimize=True)
    if buf.tell()<=20480 and not all(a==b for a,b in trial.getextrema()):
      open(path,"wb").write(buf.getvalue()); return
  trial=im.copy(); trial.thumbnail((64,64), Image.LANCZOS)
  buf=io.BytesIO(); trial.save(buf, format="PNG", optimize=True)
  open(path,"wb").write(buf.getvalue())
def verify(row):
  row+=['']*(8-len(row)); repo,cat,pr,aud,desc,name,site,icon=row[:8]; o={"err":None}
  assert cat in CATS and pr in PRICES, (cat,pr)
  stars=None;owner_avatar=None
  if repo:
    j=CACHE.get(repo.lower())
    if not j:
      r=requests.get(f"https://api.github.com/repos/{repo}",headers=GH,timeout=15)
      if r.status_code!=200: return {"err":f"github {r.status_code}","repo":repo}
      j=r.json(); j["owner_login"]=j["owner"]["login"]
    elif requests.head(f"https://github.com/{j['full_name']}",headers=UA,timeout=15,allow_redirects=True).status_code!=200: return {"err":"github dead","repo":repo}
    if j.get("archived"): return {"err":"archived","repo":repo}
    repo=j["full_name"]; stars=j["stargazers_count"]; owner_avatar=f"https://github.com/{j.get('owner_login') or j.get('owner')}.png?size=200"
    name=name or j["name"]; site=site or (j.get("homepage") or "")
  if site and not site.startswith('http'): site='https://'+site
  if site and (BADHOST.search(site) or _host_is(site, "github.com") or (_host_is(site, "github.io") and not repo)): site=""
  html=""
  if site:
    try:
      r=open_public(site,15)
      if r is not None and r.status_code==200: site=r.url; html=r.text
      else: site=""
    except Exception: site=""
  if not repo and not site: return {"err":"no live link","name":name}
  cands=[]
  for m in re.finditer(r'<link[^>]+>',html,re.I):
    t=m.group(0)
    if re.search(r'rel=["\'][^"\']*(apple-touch-icon|icon)',t,re.I):
      h=re.search(r'href=["\']([^"\']+)',t)
      if h: cands.append(urljoin(site,h.group(1)))
  cands.sort(key=lambda u:0 if 'apple' in u else 1)
  if icon and public(icon): cands.insert(0, icon)
  if site: cands+= [urljoin(site,'/apple-touch-icon.png'),urljoin(site,'/favicon.ico')]
  if repo and not icon:  # official logo files in the repo itself, before any avatar. A supplied icon is already the maker's logo.
    try:
      tr=requests.get(f"https://api.github.com/repos/{repo}/git/trees/HEAD?recursive=1",headers=GH,timeout=15).json().get("tree",[])
      hits=sorted([x["path"] for x in tr if re.search(r'(^|/)(logo|icon|brand)[^/]*\.(png|svg|jpg|webp)$',x["path"],re.I) and not re.search(r'node_modules|test|vendor|third_party|templates?/icons',x["path"],re.I)],key=lambda q:(q.count('/'),len(q)))
      cands+=[f"https://raw.githubusercontent.com/{repo}/HEAD/{q}" for q in hits[:4]]
    except Exception: pass
  # GitHub owner avatar ONLY for organisation accounts. A User account's avatar is a personal photo, not a logo
  # (logo audit Oct 18 2026: 43 tools had a maintainer's face/landscape as their logo). Users -> "no logo" -> review by hand.
  if owner_avatar and not icon:
    login=owner_avatar.split("github.com/")[1].split(".png")[0]
    try: otype=requests.get(f"https://api.github.com/users/{login}",headers=GH,timeout=15).json().get("type")
    except Exception: otype=None
    if otype=="Organization": cands.append(owner_avatar)
  logo=None
  if re.search(r'hf\.space|huggingface\.co/spaces',site): cands=[c for c in cands if 'huggingface' not in c and 'hf.space' not in c]
  cands=[c for c in cands if not re.search(r'github\.com/fluidicon|githubassets|figma\.com|google\.com/favicon',c)]
  for c in cands:
    im=getimg(c)
    if im: logo=(im,c);break
  if not logo: return {"err":"no logo","name":name}
  pretty=name if (not repo or row[5] or any(ch.isupper() for ch in name)) else name.replace('-',' ').replace('_',' ').title()
  e={"name":pretty,"url":site or f"https://github.com/{repo}","description":desc,"category":cat,"pricing":pr,
     "maturity":"Mature" if (stars or 0)>=5000 else "Active","audience":aud,"featured":False,"new":True,
     "verified":__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat(),"added":__import__('datetime').datetime.now(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat(),"source":SOURCE,"pricing_detail":"","use_cases":[],
     "website":site,"github":f"https://github.com/{repo}" if repo else ""}
  listing_flags(e)
  if repo: e["repo"]=repo; e["github_stars"]=stars
  return {"err":None,"e":e,"logo":logo}
CACHE={};SOURCE="manual";CATALOG_ONLY=False;MAKER=False
def listing_flags(e):
  """catalog_only and a submit-form listing are different rows. A submission source is enough; --maker-submitted covers any other source."""
  if CATALOG_ONLY: e["catalog_only"]=True
  elif MAKER or is_submission_source(SOURCE): stamp_new(e)
  # copy_source is the quality-gate hold key. maker_submitted is not.
  _gate_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)),"guards")
  if _gate_dir not in sys.path: sys.path.insert(0,_gate_dir)
  import listing_quality_gate as _lqg
  _lqg.stamp_copy_source(e, SOURCE)
  return e
def guard_import_flags():
  if CATALOG_ONLY and (MAKER or is_submission_source(SOURCE)):
    raise SystemExit("catalog-only imports are not submit-form listings; do not pass --maker-submitted or a submission source with --catalog-only")
if __name__=="__main__":
  for a in sys.argv:
    if a=="--catalog-only": CATALOG_ONLY=True
    elif a=="--maker-submitted": MAKER=True
    elif a.startswith("--source="): SOURCE=a[9:]
    elif a.startswith("--cache=") and SOURCE=="manual": SOURCE="GitHub"
  for a in sys.argv:
    if a.startswith("--cache="): CACHE={i["full_name"].lower():i for i in json.load(open(a[8:]))}
  guard_import_flags()
  rows=[l.rstrip('\n').split('\t') for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
  t=json.load(open('tools.json')); K=keys(t); slugs={x["slug"] for x in t}
  with cf.ThreadPoolExecutor(12) as ex: res=list(ex.map(verify,rows))
  nid=max(x['id'] for x in t); added=[]; skipped={}
  for r in res:
    if r["err"]: skipped.setdefault(r["err"],[]).append(r.get("repo") or r.get("name")); continue
    e=r["e"]; e["slug"]=re.sub(r"[^a-z0-9]+","-",e["name"].lower()).strip("-") or ""
    ks=keys([e])
    if _takedown_blocked(name=e.get("name",""), url=e.get("url",""), website=e.get("website",""), slug=e.get("slug",""), repo=e.get("repo") or e.get("github") or ""):
      skipped.setdefault("blocklist",[]).append(e["name"]); continue
    _declined=_declined_match(e)
    if _declined:
      print(_declined_log({"name":e.get("name") or "","slug":e.get("slug") or "","why":_declined["why"],"reason":_declined["reason"]}))
      skipped.setdefault("declined",[]).append(e["name"]); continue
    if not e["slug"] or e["slug"] in slugs or ks["name"]&K["name"] or ks["domain"]&K["domain"] or ks["repo"]&K["repo"]:
      skipped.setdefault("duplicate",[]).append(e["name"]); continue
    for k in K: K[k]|=ks[k]
    slugs.add(e["slug"])
    nid+=1; e["id"]=nid; e["logo"]=f"assets/logos/{e['slug']}.png"
    if "--dry" not in sys.argv:
      save_logo(r["logo"][0], e["logo"])
      try:
        from PIL import Image
        flat=Image.open(e["logo"]).convert("RGBA")
        bg=Image.new("RGBA", flat.size, "white"); bg.alpha_composite(flat)
        if all(a==b for a,b in bg.convert("RGB").getextrema()):
          os.remove(e["logo"]); skipped.setdefault("no logo",[]).append(e["name"]); continue
      except Exception:
        try: os.remove(e["logo"])
        except OSError: pass
        skipped.setdefault("no logo",[]).append(e["name"]); continue
    added.append(e)
  if "--dry" not in sys.argv:
    if added:
      _gate_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)),"guards")
      if _gate_dir not in sys.path: sys.path.insert(0,_gate_dir)
      import listing_quality_gate as _lqg
      _blocked=[]
      for _e in added: _blocked.extend(_lqg.blocks_for_new_listing(_e))
      if _blocked:
        print("Listing quality gate blocked a new listing. tools.json was not changed.")
        print("\n".join(_blocked))
        sys.exit(1)
    t+=added; json.dump(t,open('tools.json','w'),indent=2,ensure_ascii=False)
  print(json.dumps({"added":len(added),"total":len(t),"skipped":{k:len(v) for k,v in skipped.items()},"skipped_detail":skipped},indent=1))
