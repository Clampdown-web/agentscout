"""Duplicate check for tools.json by normalized name, domain and GitHub repo. Exit 1 on duplicates."""
import json,re,sys,collections
from urllib.parse import urlparse
SHARED={"huggingface.co","docs.nvidia.com","open-design.ai","developer.nvidia.com","github.com","devin.ai","langchain.com","docs.langchain.com","modelcontextprotocol.io","izotope.com","borisfx.com","waves.com","adobe.com","figma.com","topazlabs.com","apple.com","3d.hunyuan.tencent.com","microsoft.com","claude.com","developers.cloudflare.com","arize.com","imagera.ai","scriptmasterlabs.com","autonomous.ai","agent-browser.dev","conecto.chat","testmuai.com","noveum.ai","agensi.io","interoperia.com"}  # hosts shared by legitimately distinct tools (agent-browser CLI vs Agent Desktop; Conecto vs Conecto Bookkeeping; LangChain framework vs Deep Agents on docs.langchain.com; KaneAI vs TestMu Embody; NovaSynth vs Noveum monitoring; Agensi skill pages vs skill bundles; Interoperia Project Context Pack vs Agent Rules Desk)
# Different products whose names match only after a parenthetical is removed.
NAME_OK={frozenset({"agent-skills","agent-skills-addy-osmani"}),frozenset({"superagent","super-agent-team"})}
def norm(s): return re.sub(r'[^a-z0-9]','',re.sub(r'\(.*?\)','',s or '').lower())
def dom(u):
  if not u: return ''
  d=urlparse(u if '//' in u else 'https://'+u).netloc.lower().removeprefix('www.')
  return '' if d in SHARED or d=='github.io' or d.endswith('.github.io') else d
def repo_of(x):
  out=set()
  for u in (x.get('github'),x.get('repo'),x.get('url')):
    host=urlparse(u if '//' in u else 'https://'+u).hostname if u else None
    if u and (host in ('github.com','www.github.com') or u.count('/')==1 and '.' not in u.split('/')[0]):
      p=urlparse(u if '//' in u else 'https://'+u).path.lower().strip('/').split('/') if host in ('github.com','www.github.com') else u.lower().strip('/').split('/')
      # A monorepo subfolder (owner/repo/tree/<branch>/<path>) is its own package, e.g. the official MCP reference servers
      out.add('/'.join(p if len(p)>4 and p[2]=='tree' else p[:2]))
  return out
def keys(t):
  K={"name":set(),"domain":set(),"repo":set()}
  for x in t:
    K["name"].add(norm(x['name']))
    for u in (x.get('url'),x.get('website')):
      d=dom(u); d and K["domain"].add(d+urlparse(u).path.rstrip('/') if d in () else d)
    K["repo"]|=repo_of(x)
  return K
if __name__=="__main__":
  t=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'tools.json')); bad=False
  for k,f in [("name",lambda x:{norm(x['name'])}),("domain",lambda x:{dom(u) for u in (x.get('url'),x.get('website'))}-{''}),("repo",repo_of),("slug",lambda x:{x['slug']}),("id",lambda x:{x['id']})]:
    if k=="name":
      groups=collections.defaultdict(list)
      for x in t:
        for v in f(x): groups[v].append(x["slug"])
      d=[v for v,slugs in groups.items() if len(slugs)>1 and frozenset(slugs) not in NAME_OK]
    else:
      c=collections.Counter(v for x in t for v in f(x)); d=[v for v,n in c.items() if n>1]
    print(k,"duplicates:",d); bad|=bool(d)
  sys.exit(1 if bad else 0)
