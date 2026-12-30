/* Shared helpers: local-only upvotes and saves (localStorage). No server.
   The first block stores only an external http(s) referrer and the landing path for the submit form. */
/* as-referrer:start */
/* First-touch external referrer. localStorage for 30 days, sessionStorage only if that throws.
   Stored fields: url, path, exp. Not our own host. No other personal data. */
(function(root){
  var KEY="as_ext_ref";
  var TTL=30*24*60*60*1000;
  var MAX=300;
  function hostName(h){return String(h||"").toLowerCase().replace(/\.$/,"")}
  function ownHost(h, pageHost){
    h=hostName(h);
    if(!h)return true;
    if(h==="agentscouthq.com"||h==="www.agentscouthq.com"||h.slice(-17)===".agentscouthq.com")return true;
    if(pageHost&&h===hostName(pageHost))return true;
    return false;
  }
  function cleanUrl(raw, pageHost){
    var s=String(raw==null?"":raw).replace(/[\u0000-\u001f\u007f]/g,"").trim();
    if(!s)return "";
    try{
      var u=new URL(s);
      if(u.protocol!=="http:"&&u.protocol!=="https:")return "";
      if(ownHost(u.hostname, pageHost))return "";
      u.username="";u.password="";u.hash="";
      var out=u.toString();
      if(out.length>MAX)out=out.slice(0,MAX);
      if(/[\r\n]/.test(out))return "";
      var again=new URL(out);
      if(again.protocol!=="http:"&&again.protocol!=="https:")return "";
      if(ownHost(again.hostname, pageHost))return "";
      return out;
    }catch(e){return ""}
  }
  function landingPath(path){
    var p=String(path||"/").split("?")[0].split("#")[0];
    if(!p||p.charAt(0)!=="/")p="/"+(p||"");
    return p.slice(0,200);
  }
  function storages(){
    var out=[];
    try{if(root.localStorage)out.push(root.localStorage)}catch(e){}
    try{if(root.sessionStorage)out.push(root.sessionStorage)}catch(e2){}
    return out;
  }
  function readStore(storage, now, pageHost){
    var raw;
    try{raw=storage.getItem(KEY)}catch(e){return null}
    if(!raw)return null;
    try{
      var j=JSON.parse(raw);
      if(!j||typeof j.url!=="string"||typeof j.exp!=="number"||!isFinite(j.exp))return null;
      if(now>=j.exp){try{storage.removeItem(KEY)}catch(e2){}return null}
      var url=cleanUrl(j.url, pageHost);
      if(!url){try{storage.removeItem(KEY)}catch(e3){}return null}
      var path=typeof j.path==="string"?landingPath(j.path):"/";
      return {url:url, path:path, exp:j.exp};
    }catch(e4){return null}
  }
  function writeStore(storage, url, path, now){
    storage.setItem(KEY, JSON.stringify({url:url, path:landingPath(path), exp:now+TTL}));
  }
  function pageOf(doc){
    var pageHost="", path="/", ref="";
    try{pageHost=doc.location.hostname||"";path=doc.location.pathname||"/";ref=doc.referrer||""}catch(e){}
    return {pageHost:pageHost, path:path, ref:ref};
  }
  function remember(doc, now){
    now=now||Date.now();
    var page=pageOf(doc);
    var url=cleanUrl(page.ref, page.pageHost);
    var bins=storages();
    for(var i=0;i<bins.length;i++){
      var hit=readStore(bins[i], now, page.pageHost);
      if(hit)return hit.url;
    }
    if(!url)return "";
    for(var j=0;j<bins.length;j++){
      try{writeStore(bins[j], url, page.path, now);return url}catch(e){}
    }
    return url;
  }
  function current(doc, now){
    now=now||Date.now();
    var page=pageOf(doc||{});
    var bins=storages();
    for(var i=0;i<bins.length;i++){
      var hit=readStore(bins[i], now, page.pageHost);
      if(hit)return hit.url;
    }
    return cleanUrl(page.ref, page.pageHost);
  }
  var api={
    KEY:KEY, TTL:TTL, MAX:MAX,
    ownHost:ownHost, cleanUrl:cleanUrl, landingPath:landingPath,
    readStore:readStore, writeStore:writeStore, remember:remember, current:current
  };
  root.ASReferrerCapture=api;
  root.ASReferrer=function(){try{return api.current(root.document, Date.now())}catch(e){return ""}};
  try{if(root.document)api.remember(root.document, Date.now())}catch(e){}
})(typeof globalThis!=="undefined"?globalThis:this);
/* as-referrer:end */

/* Logo img error: retry twice with a cache-busting query, then show the letter (Oct 18 2026 logo fix). */
function ASimgErr(i){var n=+(i.dataset.r||0);if(n<2){i.dataset.r=n+1;setTimeout(function(){i.src=i.src.split('?')[0]+'?r='+(n+1)},1500*(n+1))}else i.remove()}
const ASe=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function asListingHttp(u){
  var s=String(u==null?"":u).trim();
  if(!s)return "";
  try{
    var x=new URL(s);
    if((x.protocol!=="http:"&&x.protocol!=="https:")||x.username||x.password)return "";
    return s;
  }catch(e){return ""}
}
function asListingLogo(u){
  var raw=String(u==null?"":u).trim().replace(/^https:\/\/clampdown-web\.github\.io\/agentscout\//,"assets/");
  if(!raw||raw.indexOf("..")>=0)return "";
  if(/^https?:\/\//i.test(raw)){
    try{
      var x=new URL(raw);
      if(x.protocol!=="https:"||x.username||x.password)return "";
      if(x.hostname!=="agentscouthq.com"&&x.hostname!=="www.agentscouthq.com")return "";
      if(!/^\/assets\/[A-Za-z0-9._/-]+$/.test(x.pathname))return "";
      return raw;
    }catch(e){return ""}
  }
  if(!/^\/?assets\/[A-Za-z0-9._/-]+$/.test(raw))return "";
  if(/\.png$/i.test(raw))return raw.replace(/\.png$/i,".webp");
  return raw;
}
const AS={
  get(k){try{return JSON.parse(localStorage.getItem(k)||"{}")}catch{return{}}},
  set(k,v){localStorage.setItem(k,JSON.stringify(v))},
  voted(s){return!!AS.get("as_votes")[s]},saved(s){return!!AS.get("as_saves")[s]},
  toggle(k,s){const o=AS.get(k);o[s]?delete o[s]:o[s]=1;AS.set(k,o);return!!o[s]},
  savedCount(){return Object.keys(AS.get("as_saves")).length},
  up:'<svg viewBox="0 0 16 16" fill="currentColor"><path d="M8 3l5 7H3z"/></svg>',
  bm:'<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"><path d="M8 13.6S2 10.1 2 5.9A3.1 3.1 0 0 1 8 4.3a3.1 3.1 0 0 1 6 1.6c0 4.2-6 7.7-6 7.7z"/></svg>',
  voteBtn(s){const on=AS.voted(s);return`<button class="vote ${on?"on":""}" data-vote="${ASe(s)}" aria-pressed="${on}" title="Upvote (one per visitor per day)">${AS.up}<span>0</span></button>`},
  saveBtn(s,label){const on=AS.saved(s);return`<button class="save ${on?"on":""}" data-save="${ASe(s)}" aria-pressed="${on}" title="Save to favorites (this device)" aria-label="Save to favorites">${AS.bm}${label?`<span>${on?"Saved":"Save"}</span>`:""}</button>`},
  /* Defer a large catalog fetch until after first paint: idle after load, or the first search/filter gesture. */
  deferCatalog(url, onData){
    var started=false, p=null;
    function go(){ if(started)return p; started=true; p=fetch(url,{cache:"no-cache"}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}).then(function(d){onData(d);return d}).catch(function(){ var L=document.getElementById("list"); if(L&&!L.querySelector(".card")) L.innerHTML='<div class="empty">Could not load tools.json. Serve this folder over HTTP.</div>'; }); return p; }
    function kick(){ go(); }
    ["q","fcat","fprice","sort","fos"].forEach(function(id){ var el=document.getElementById(id); if(!el)return; el.addEventListener("focus",kick); el.addEventListener("input",kick); el.addEventListener("change",kick); });
    var fr=document.getElementById("freset"), sp=document.getElementById("spanel");
    if(fr) fr.addEventListener("click",kick);
    if(sp) sp.addEventListener("submit",kick);
    if(/[?&](q|cat|price|os|sort|aud|uc|saved)=/.test(location.search)){ kick(); return p; }
    /* Start only after first paint. A fetch that finishes before observed LCP is treated as render-blocking. */
    var armed=false;
    function arm(){ if(armed)return; armed=true; if(window.requestIdleCallback) requestIdleCallback(function(){go()},{timeout:1500}); else setTimeout(go,1); }
    try{ var po=new PerformanceObserver(function(list){ var es=list.getEntries(); for(var i=0;i<es.length;i++) if(es[i].name==="first-contentful-paint") arm(); }); po.observe({type:"paint",buffered:true}); }catch(e){}
    addEventListener("load", function(){ setTimeout(arm, 5000); });
    return p;
  },
  bind(root,onchange){if(root===document){if(AS._bound&&!onchange)return;AS._bound=1}root.addEventListener("click",e=>{const v=e.target.closest("[data-vote]"),s=e.target.closest("[data-save]");if(!v&&!s)return;e.preventDefault();e.stopPropagation();
    if(v){AS.castVote(v);return}
    if(s){const on=AS.toggle("as_saves",s.dataset.save);document.querySelectorAll(`[data-save="${CSS.escape(s.dataset.save)}"]`).forEach(b=>{b.classList.toggle("on",on);b.setAttribute("aria-pressed",on);const sp=b.querySelector("span");if(sp)sp.textContent=on?"Saved":"Save"})}
    document.querySelectorAll("[data-saved-count]").forEach(n=>n.textContent=AS.savedCount());onchange&&onchange()})}
};
AS.VOTE_API="https://votes.agentscouthq.com";
AS.paintVote=function(btn,row){if(!row)return;var sp=btn.querySelector("span");if(sp)sp.textContent=String(row.votes||0);var on=!!row.yours;btn.classList.toggle("on",on);btn.setAttribute("aria-pressed",on?"true":"false");btn.title="Upvote (one per visitor per day)";var td=btn.parentNode&&btn.parentNode.querySelector("[data-today]");if(td)td.textContent="+"+(row.today||0)+" today"};
AS.hydrateVotes=function(root){var btns=[].slice.call((root||document).querySelectorAll("[data-vote]"));if(!btns.length)return;var slugs=[];btns.forEach(function(b){if(slugs.indexOf(b.dataset.vote)<0)slugs.push(b.dataset.vote)});slugs=slugs.slice(0,400);fetch(AS.VOTE_API+"/votes?slugs="+encodeURIComponent(slugs.join(","))).then(function(r){return r.json()}).then(function(j){var tools=j.tools||{};btns.forEach(function(b){AS.paintVote(b,tools[b.dataset.vote]||{votes:0,today:0})});var banner=document.querySelector("[data-today-total]");if(banner&&typeof j.today_total==="number")banner.textContent=String(j.today_total)}).catch(function(){})};
AS.castVote=function(btn){var slug=btn.dataset.vote;if(btn.disabled)return;btn.disabled=true;fetch(AS.VOTE_API+"/vote",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({slug:slug})}).then(function(r){return r.json().then(function(j){if(!r.ok)throw j;return j})}).then(function(j){document.querySelectorAll('[data-vote="'+CSS.escape(slug)+'"]').forEach(function(b){AS.paintVote(b,{votes:j.votes,today:j.today,yours:true})})}).catch(function(){}).finally(function(){btn.disabled=false})};
AS.hydrateVotes(document);
(function(){if(window.__bdTabs)return;window.__bdTabs=1;
function bdGo(b){var box=b.closest("[data-badgebox]");if(!box)return;var th=b.getAttribute("data-bd");box.querySelectorAll("[data-bd]").forEach(function(x){var on=x===b;x.classList.toggle("on",on);if(x.getAttribute("role")==="tab"){x.setAttribute("aria-selected",on?"true":"false");x.tabIndex=on?0:-1}});box.querySelectorAll("[data-bdpanel]").forEach(function(p){p.hidden=p.getAttribute("data-bdpanel")!=="launch"&&p.getAttribute("data-bdpanel")!==th})}
function bdPrepare(box){var tabs=[].slice.call(box.querySelectorAll("[data-bd]"));var list=box.querySelector(".bdtabs");if(list){if(!list.getAttribute("role"))list.setAttribute("role","tablist");if(!list.getAttribute("aria-label"))list.setAttribute("aria-label","Badge color")}var n=0;tabs.forEach(function(x){var th=x.getAttribute("data-bd");var on=x.classList.contains("on");if(!x.id)x.id="bd-tab-"+th+"-"+n;x.setAttribute("role","tab");x.setAttribute("aria-selected",on?"true":"false");x.tabIndex=on?0:-1;n++});box.querySelectorAll("[data-bdpanel]").forEach(function(p){var th=p.getAttribute("data-bdpanel");if(th==="launch")return;if(!p.getAttribute("role"))p.setAttribute("role","tabpanel");var tab=box.querySelector('[data-bd="'+th+'"]');if(tab){p.id=p.id||("bd-panel-"+th+"-"+tab.id);tab.setAttribute("aria-controls",p.id);p.setAttribute("aria-labelledby",tab.id)}})}
function bdAll(){document.querySelectorAll("[data-badgebox]").forEach(bdPrepare)}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-bd]");if(!b||!b.closest("[data-badgebox]"))return;bdGo(b)});
document.addEventListener("keydown",function(e){var b=e.target.closest&&e.target.closest('[role="tab"][data-bd]');if(!b)return;var k=e.key;if(k!=="ArrowRight"&&k!=="ArrowLeft"&&k!=="Home"&&k!=="End")return;var tabs=[].slice.call(b.closest("[data-badgebox]").querySelectorAll('[role="tab"][data-bd]'));var i=tabs.indexOf(b);if(i<0)return;e.preventDefault();var n=k==="Home"?0:k==="End"?tabs.length-1:k==="ArrowRight"?(i+1)%tabs.length:(i+tabs.length-1)%tabs.length;bdGo(tabs[n]);tabs[n].focus()});
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",bdAll):bdAll();
})();
/* Scroll buttons (top + bottom). Injected on every page that loads app.js; no inline script needed. */
(function(){if(window.__asScroll)return;window.__asScroll=1;
function init(){document.querySelectorAll(".scrollbtns").forEach(function(n){n.remove()});var w=document.createElement("div");w.className="scrollbtns";
w.innerHTML='<button type="button" class="scrollbtn up" aria-label="Back to top" title="Back to top"><span aria-hidden="true">↑</span></button><button type="button" class="scrollbtn down" aria-label="Scroll to bottom" title="Scroll to bottom"><span aria-hidden="true">↓</span></button>';
document.body.appendChild(w);var up=w.querySelector(".up"),dn=w.querySelector(".down"),q=0;
/* phone: hide the floating buttons while a search/filter panel is on screen so they never cover its controls (Oct 23 2026) */
try{var NP=document.querySelectorAll("#spanel,.spanel,#filters,.filters,#sf-turnstile"),vis=new Set();if(NP.length&&"IntersectionObserver" in window){var io=new IntersectionObserver(function(es){es.forEach(function(e){e.isIntersecting?vis.add(e.target):vis.delete(e.target)});w.classList.toggle("nearpanel",vis.size>0&&innerWidth<768)});NP.forEach(function(n){io.observe(n)})}}catch(_){}
/* One smooth glide to the true top/bottom: own rAF animation that re-reads the page height every frame (lazy images/cards can grow the page mid-scroll, which made native smooth scroll stop short). window.__asJump tells lazy loaders (homepage directory) not to add cards during the glide. Any wheel/touch/key cancels. Oct 19 2026 */
var raf=0;function stop(){if(raf){cancelAnimationFrame(raf);raf=0}window.__asJump=0}
["wheel","touchstart","keydown","mousedown"].forEach(function(t){addEventListener(t,function(e){if(raf&&!(e.target.closest&&e.target.closest(".scrollbtns")))stop()},{passive:true})});
function yPos(){var se=document.scrollingElement||document.documentElement,vv=window.visualViewport,y=window.scrollY||window.pageYOffset||0;
if(se&&se.scrollTop)y=Math.max(y,se.scrollTop);if(document.body&&document.body.scrollTop)y=Math.max(y,document.body.scrollTop);
if(vv&&typeof vv.pageTop==="number")y=Math.max(y,vv.pageTop);return y}
function pageBox(){var se=document.scrollingElement||document.documentElement,h=Math.max(se.scrollHeight||0,document.documentElement.scrollHeight||0,document.body?document.body.scrollHeight:0);
return {y:yPos(),h:h,v:window.innerHeight||document.documentElement.clientHeight||0}}
function maxY(){var m=pageBox();return Math.max(0,m.h-m.v)}
function place(top){var y=Math.max(0,top);try{window.scrollTo({top:y,left:0,behavior:"instant"})}catch(e){window.scrollTo(0,y)}
if(Math.abs(yPos()-y)>2){var se=document.scrollingElement||document.documentElement;if(se)se.scrollTop=y;document.documentElement.scrollTop=y;if(document.body)document.body.scrollTop=y}}
function glide(down){stop();window.__asJump=down?1:0;var y0=yPos(),t0=performance.now();
var dist=Math.abs((down?maxY():0)-y0),dur=Math.min(1100,Math.max(350,dist/6));
if(matchMedia("(prefers-reduced-motion: reduce)").matches)dur=1;
function step(now){var k=Math.min(1,(now-t0)/dur),e=k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2;
place(y0+((down?maxY():0)-y0)*e);
if(k<1){raf=requestAnimationFrame(step)}else{var n=0;function settle(){place(down?maxY():0);if(++n<8){raf=requestAnimationFrame(settle)}else{raf=0;setTimeout(function(){window.__asJump=0;sch()},400)}}settle()}}
raf=requestAnimationFrame(step)}
up.onclick=function(){glide(false)};
dn.onclick=function(){glide(true)};
var phoneT=0,hideT=0;
function hidePhone(){up.classList.remove("show");dn.classList.remove("show")}
/* True when a visible button would sit on a link, control, or text. Empty page padding does not count. */
function overlapsContent(){
var pu=up.style.pointerEvents,pd=dn.style.pointerEvents,pw=w.style.pointerEvents;
up.style.pointerEvents="none";dn.style.pointerEvents="none";w.style.pointerEvents="none";
var bad=false,nodes=[up,dn];
for(var i=0;i<nodes.length&&!bad;i++){
var r=nodes[i].getBoundingClientRect();
if(r.width<2||r.height<2)continue;
var pts=[[r.left+6,r.top+6],[r.right-6,r.top+6],[r.left+6,r.bottom-6],[r.right-6,r.bottom-6],[(r.left+r.right)/2,(r.top+r.bottom)/2]];
for(var j=0;j<pts.length;j++){
var el=document.elementFromPoint(pts[j][0],pts[j][1]);
if(!el||el===document.body||el===document.documentElement)continue;
if(el.closest&&el.closest(".scrollbtns,.as-bar"))continue;
if(el.closest&&el.closest("a,button,input,select,textarea,summary,p,h1,h2,h3,h4,li,td,th,label,.card,.st-pill,table,.cmpscroll,aside.panel,footer,.footpop,.footspan,.footgrid")){bad=true;break}
}}
up.style.pointerEvents=pu;dn.style.pointerEvents=pd;w.style.pointerEvents=pw;
if(bad)return true;
var foot=document.querySelector("footer");
if(!foot)return false;
var fr=foot.getBoundingClientRect(),nodes2=[up,dn];
for(var k=0;k<nodes2.length;k++){
var b=nodes2[k].getBoundingClientRect();
if(b.width<2||b.height<2)continue;
if(b.bottom>fr.top+4&&b.top<fr.bottom-4&&b.right>fr.left+4&&b.left<fr.right-4)return true;
}
return false}
function upd(){q=0;var m=pageBox(),fromBottom=m.h-(m.y+m.v);
if(matchMedia("(max-width:640px)").matches){
hidePhone();clearTimeout(phoneT);clearTimeout(hideT);
if(m.y<=48)return;
phoneT=setTimeout(function(){var n=pageBox(),fb=n.h-(n.y+n.v);if(n.y<=48)return;
var showUp=n.y>400&&!overlapsContent(),showDn=n.h>n.v+300&&fb>300&&!overlapsContent();
up.classList.toggle("show",showUp);dn.classList.toggle("show",showDn);
if(showUp||showDn)hideT=setTimeout(hidePhone,2000)},220);return}
clearTimeout(phoneT);clearTimeout(hideT);
var scrolled=m.y>48,clear=!overlapsContent();
up.classList.toggle("show",scrolled&&m.y>400&&clear);dn.classList.toggle("show",scrolled&&m.h>m.v+300&&fromBottom>300&&clear)}
function sch(){if(!q){q=1;requestAnimationFrame(upd)}}
addEventListener("scroll",sch,{passive:true,capture:true});addEventListener("resize",sch);addEventListener("load",sch);addEventListener("pageshow",sch);
addEventListener("touchmove",sch,{passive:true});addEventListener("touchend",sch,{passive:true});addEventListener("touchcancel",sch,{passive:true});
if(window.visualViewport){visualViewport.addEventListener("scroll",sch,{passive:true});visualViewport.addEventListener("resize",sch,{passive:true})}
if(window.ResizeObserver)new ResizeObserver(sch).observe(document.body);upd()}
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init()})();
/* Short landscape: text links in one scroll row, pills + Submit in a second. Portrait DOM is left as built. */
(function(){var mq=window.matchMedia("(orientation: landscape) and (max-height: 500px)");
function links(){return document.querySelector("nav .links")}
function pack(){var box=links();if(!box||box.querySelector(":scope>.navscroll-text"))return;
var text=document.createElement("div"),pills=document.createElement("div");
text.className="navscroll-text";pills.className="navscroll-pills";
Array.prototype.slice.call(box.children).forEach(function(el){(el.classList.contains("navpills")||el.classList.contains("btn")?pills:text).appendChild(el)});
box.appendChild(text);box.appendChild(pills)}
function unpack(){var box=links();if(!box)return;var text=box.querySelector(":scope>.navscroll-text"),pills=box.querySelector(":scope>.navscroll-pills");if(!text||!pills)return;
Array.prototype.slice.call(text.children).concat(Array.prototype.slice.call(pills.children)).forEach(function(el){box.insertBefore(el,text)});
text.remove();pills.remove()}
function sync(){if(!document.querySelector("nav .navscroll-text"))pack()}
sync();if(mq.addEventListener)mq.addEventListener("change",sync);window.addEventListener("resize",sync);
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",sync):0})();
/* Heart (favorite) button on every static tool card; binds document clicks if the page didn't. */
(function(){function hearts(root){(root||document).querySelectorAll('a.card[href*="tools/"]').forEach(function(a){if(a.querySelector(".save"))return;var m=a.getAttribute("href").match(/tools\/([^\/]+)\.html/);if(!m)return;a.classList.add("hashrt");a.insertAdjacentHTML("beforeend",AS.saveBtn(m[1]).replace('class="save','class="save heart'))})}
window.ASHearts=hearts;
function menuToolkit(home){var card=home.parentNode;if(card.querySelector('a[href$="toolkit.html"]'))return card.querySelector('a[href$="toolkit.html"]');var base=(home.getAttribute("href")||"./").replace(/[^/]*$/,"");var t=document.createElement("a");t.className="mrow";t.href=base+"toolkit.html";t.innerHTML='<span class="mico" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.1L3 17.7 6.3 21l6.3-6.3a4 4 0 0 0 5.1-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/></svg></span><span>Creator Toolkit</span>';home.after(t);return t}
function footerToolkit(){var cols=document.querySelectorAll("footer .footcol");for(var i=0;i<cols.length;i++){var h=cols[i].querySelector("h2");if(h&&h.textContent.trim()==="Resources"&&!cols[i].querySelector('a[href$="toolkit.html"]')){var free=cols[i].querySelector('a[href$="free-tools.html"]');var base=free?(free.getAttribute("href")||"").replace(/free-tools\.html$/,""):"";var a=document.createElement("a");a.href=base+"toolkit.html";a.textContent="Creator Toolkit";if(free)free.before(a);else cols[i].appendChild(a);break}}}
function footerAdPolicy(){var cols=document.querySelectorAll("footer .footcol");for(var i=0;i<cols.length;i++){var h=cols[i].querySelector("h2");if(h&&h.textContent.trim()==="Company"&&!cols[i].querySelector('a[href$="ad-policy.html"]')){var refunds=cols[i].querySelector('a[href$="refunds.html"]');var base=refunds?(refunds.getAttribute("href")||"").replace(/refunds\.html$/,""):"";var a=document.createElement("a");a.href=base+"ad-policy.html";a.textContent="Ad Policy";if(refunds)refunds.after(a);else cols[i].appendChild(a);break}}}
function menuPricing(){var box=document.querySelector(".mcta-acts");if(!box||box.dataset.pricingMenu)return;box.dataset.pricingMenu="1";var featured=box.querySelector("a.navsp");var sponsor=box.querySelector('a.btn[href$="sponsor.html"]');if(featured)featured.remove();if(sponsor)sponsor.remove();var pricing=box.querySelector('a.btn.primary[href$="submit.html"]');if(pricing){pricing.textContent="Pricing"}else{var a=document.createElement("a");a.className="btn primary";var any=document.querySelector('a[href*="submit.html"]');var href=any?(any.getAttribute("href")||"submit.html"):"submit.html";a.href=href.replace(/submit\.html.*$/,"submit.html");a.textContent="Pricing";box.appendChild(a);pricing=a}var nav=box.closest("nav");if(nav&&nav.textContent.indexOf("Submit a tool")<0){var hide=document.createElement("a");hide.className="hide";hide.href=pricing.getAttribute("href")||"submit.html";hide.textContent="Submit a tool";box.parentNode.insertBefore(hide,box.nextSibling)}}
function footerPricing(){var cols=document.querySelectorAll("footer .footcol");for(var i=0;i<cols.length;i++){var h=cols[i].querySelector("h2");if(!h||h.textContent.trim()!=="Company")continue;var links=cols[i].querySelectorAll("a");for(var j=0;j<links.length;j++){var t=(links[j].textContent||"").trim();var href=links[j].getAttribute("href")||"";if(t==="Get Featured"&&/sponsor\.html/.test(href))links[j].remove()}}}
function retargetSponsorLinks(){document.querySelectorAll('a[href*="sponsor.html"]').forEach(function(a){var href=a.getAttribute("href")||"";a.setAttribute("href",href.replace(/sponsor\.html(?:#packages)?/,"submit.html"))})}
function menuSaved(){menuPricing();footerToolkit();footerAdPolicy();footerPricing();retargetSponsorLinks();var a=document.querySelector('nav a.hide[href$="saved.html"]');if(!a||a.dataset.savedMenu)return;a.dataset.savedMenu="1";a.className="mrow";a.innerHTML='<span class="mico" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/></svg></span><span>Saved (<span data-saved-count>0</span>)</span>';var rows=a.parentNode.querySelectorAll(":scope > a.mrow");for(var i=0;i<rows.length;i++){if(rows[i]!==a&&rows[i].textContent.trim()==="Home"){menuToolkit(rows[i]).after(a);break}}}
function init(){menuSaved();hearts();if(!AS._bound)AS.bind(document);document.querySelectorAll("[data-saved-count]").forEach(function(n){n.textContent=AS.savedCount()})}
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init()})();
/* Standard site tool card for JS-rendered lists (quiz, saved, free-tools). Same markup as the built category/task cards.
   AS.sponsored is the slug set in data/sponsored_links.json. */
AS.sponsored={"botpress":1,"sendblox":1,"lazy-ads":1,"mailveri-mcp":1,"swipeharbor":1,"deed-page":1};
AS.wk=function(){var t;try{t=new Intl.DateTimeFormat("en-CA",{timeZone:"America/Los_Angeles",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date())}catch(e){t=new Date(Date.now()-7*36e5).toISOString().slice(0,10)}var d=new Date(t+"T00:00:00Z");d.setUTCDate(d.getUTCDate()-6);return d.toISOString().slice(0,10)};
AS.card=function(t,extra){var logo=asListingLogo(t.logo);var slug=String(t.slug||"");if(!/^[a-z0-9][a-z0-9-]{0,80}$/.test(slug))slug="";
var sponsored=AS.sponsored&&AS.sponsored[slug]?' <span class="b">Affiliate link</span>':"";
return '<a class="card tile" href="'+(slug?"tools/"+slug+".html":"#")+'">'+(extra||"")+'<div class="ct"><span class="ico "><span aria-hidden="true" data-l="'+ASe((t.name||"?")[0].toUpperCase())+'"></span>'+(logo?'<img src="'+ASe(logo)+'" alt="'+ASe(t.name)+' logo" width="40" height="40" loading="lazy" decoding="async" onerror="ASimgErr(this)">':"")+'</span><div class="tn"><h3>'+ASe(t.name)+'</h3><div class="badges">'+((t.added||"")>=AS.wk()?'<span class="b new">New</span>':"")+'<span class="b cat">'+ASe(t.category)+'</span><span class="b">'+ASe(t.pricing)+'</span>'+sponsored+(t.moves_funds?'<span class="b funds" title="Can move money: this tool can sign or send crypto transactions from a connected wallet. Use spend limits, a separate wallet and human approval for large amounts.">⚠ Moves funds</span>':'')+'</div></div></div><p class="hook">'+ASe(t.description)+'</p></a>'};
AS.fixImgs=function(root){root.querySelectorAll(".ico img").forEach(function(i){i.addEventListener("error",function(){i.remove()})})};
/* On-site newsletter. Posts to Beehiiv's public subscribe action (the same /create
   form as agentscout.beehiiv.com/subscribe). No API key. utm_source=agentscout.
   Off-site Beehiiv hrefs on a[data-nl] navigate in the same tab;
   in-page data-nl links still focus the on-site form. */
(function(){
if(window.__asNl)return;window.__asNl=1;
var EMAIL=/^[^\s@]+@[^\s@]+\.[^\s@]+$/;
function msgEl(form){
  var box=form.closest(".nlsign")||form.parentNode;
  var m=box.querySelector(".nlmsg");
  if(!m){m=document.createElement("p");m.className="nlmsg";m.setAttribute("role","status");m.setAttribute("aria-live","polite");form.insertAdjacentElement("afterend",m)}
  return m;
}
function show(form,kind,text){
  var m=msgEl(form);
  m.className="nlmsg nlmsg-"+kind;
  m.textContent=text;
}
function focusForm(){
  var input=document.querySelector("form[data-nlform] input[type=email]");
  if(!input)return;
  var box=input.closest(".nlsign")||input;
  box.scrollIntoView({behavior:"smooth",block:"center"});
  input.focus();
}
function wire(form){
  form.addEventListener("submit",function(e){
    e.preventDefault();
    var email=(form.email&&form.email.value||"").trim();
    if(!EMAIL.test(email)){show(form,"err","Enter a valid email address.");if(form.email)form.email.focus();return}
    var btn=form.querySelector("button");
    if(btn)btn.disabled=true;
    var body=new URLSearchParams(new FormData(form));
    fetch(form.action,{method:"POST",body:body,mode:"cors",credentials:"omit",headers:{Accept:"application/json, text/html"}}).then(function(r){
      if(btn)btn.disabled=false;
      if(r.ok||r.status===302||r.status===303){show(form,"ok","You're subscribed. Check your inbox to confirm.");form.reset();return}
      show(form,"err","Beehiiv didn't accept that signup ("+r.status+"). Use the Beehiiv link below.");
    }).catch(function(){
      if(btn)btn.disabled=false;
      var frame=form.parentNode.querySelector("iframe.nlframe");
      if(!frame){show(form,"err","Couldn't reach Beehiiv from this page. Use the Beehiiv link below.");return}
      var once=function(){frame.removeEventListener("load",once);show(form,"ok","Sent to Beehiiv. Check your inbox to confirm. If nothing arrives, use the Beehiiv link.");};
      frame.addEventListener("load",once);
      HTMLFormElement.prototype.submit.call(form);
    });
  });
}
document.addEventListener("click",function(e){
  var a=e.target.closest("a[data-nl]");
  if(!a||a.classList.contains("nl-fallback"))return;
  var href=a.getAttribute("href")||"";
  if(/^(https?:)?\/\//i.test(href))return;
  if(document.querySelector("form[data-nlform]")){e.preventDefault();focusForm()}
});
function init(){document.querySelectorAll("form[data-nlform]").forEach(wire)}
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init();
})();
/* Category icons (Lucide-style inline SVG, stroke currentColor). Mirrors app v10 catIcons.js; unknown categories fall back to "tag". */
(function(){var P={"image generation":'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',"graphic design & branding":'<path d="m12 19 7-7 3 3-7 7-3-3z"/><path d="m18 13-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/><path d="m2 2 7.6 7.6"/><circle cx="11" cy="11" r="2"/>',"3d & concept art":'<path d="M21 16V8a2 2 0 0 0-1-1.7l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.7l7 4a2 2 0 0 0 2 0l7-4a2 2 0 0 0 1-1.7z"/><path d="M3.3 7 12 12l8.7-5M12 22V12"/>',"photography & photo editing":'<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',games:'<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 12h4M8 10v4M15 13h.01M18 11h.01"/>',coding:'<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',voice:'<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M19 10v1a7 7 0 0 1-14 0v-1M12 18v4"/>',vision:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',research:'<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',frameworks:'<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',"mcp servers":'<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v4M12 11l-6 6M12 11l6 6"/>',"agent infra":'<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/>',"mcp & infra":'<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v4M12 11l-6 6M12 11l6 6"/>',"evals & observability":'<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/>',"browser/computer use":'<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',"no-code builders":'<path d="m15 4 5 5L9 20H4v-5z"/><path d="M12 7l5 5"/>',"business agents":'<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2M2 13h20"/>',"personal agents":'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',"app builders":'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',productivity:'<path d="M18 6 7 17l-5-5M22 10l-7.5 7.5L13 16"/>',models:'<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4"/>',"memory & rag":'<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',"customer support":'<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>',"sales & marketing":'<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',"sandboxes & code execution":'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m6 9 3 3-3 3M12 15h5"/>',"security & governance":'<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',"film & tv production":'<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9M12.4 3.4l3.1 4M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',"video generation":'<path d="m16 13 5.2 3.5a.5.5 0 0 0 .8-.4V7.9a.5.5 0 0 0-.8-.4L16 11"/><rect x="2" y="6" width="14" height="12" rx="2"/>',"film & tv audio":'<path d="M2 13a2 2 0 0 0 2-2V7a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0V4a2 2 0 0 1 4 0v13a2 2 0 0 0 4 0v-4a2 2 0 0 1 2-2"/>',"music production":'<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',"models & local runtimes":'<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4"/>',crypto:'<circle cx="12" cy="12" r="10"/><path d="M9 8h4.5a2 2 0 0 1 0 4H9h5a2 2 0 0 1 0 4H9zM9 8v8M11 6v2M11 16v2"/>',"data & analytics":'<path d="M3 3v18h18"/><path d="m7 14 4-4 3 3 5-6"/>',"devops & cloud":'<path d="M17.5 19a4.5 4.5 0 0 0 .4-9 6 6 0 0 0-11.6-1.5A4.5 4.5 0 0 0 6.5 19z"/>',"qa & testing":'<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',"finance & accounting":'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M8 4v4M16 4v4"/>',"legal & compliance":'<path d="M12 3v18M4 8h16M6 8l-2 8a4 4 0 0 0 8 0L10 8M14 8l-2 8a4 4 0 0 0 8 0l-2-8"/>',"hr & recruiting":'<circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0"/><path d="m16 11 2 2 4-4"/>',"education & tutoring":'<path d="M22 10 12 5 2 10l10 5 10-5z"/><path d="M6 12v5c0 1 2.7 3 6 3s6-2 6-3v-5"/>',"healthcare & biotech":'<path d="M11 2a2 2 0 0 0-2 2v5H4a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h5v5a2 2 0 0 0 2 2h2a2 2 0 0 0 2-2v-5h5a2 2 0 0 0 2-2v-2a2 2 0 0 0-2-2h-5V4a2 2 0 0 0-2-2h-2z"/>',"e-commerce & retail":'<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',"robotics & physical ai":'<rect x="4" y="8" width="16" height="10" rx="2"/><path d="M12 8V5M9 5h6M8 13h.01M16 13h.01M9 18v2M15 18v2"/>',image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-5-5L5 21"/>'},FB='<path d="M12 2H2v10l9.3 9.3a1 1 0 0 0 1.4 0l8.6-8.6a1 1 0 0 0 0-1.4z"/><circle cx="7" cy="7" r="1.5"/>';
var S={};Object.keys(P).forEach(function(k){S[k.replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")]=k});
function svg(c){c=(c||"").trim().toLowerCase();return '<svg class="cico" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+(P[c]||FB)+'</svg>'}
window.AS=window.AS||{};AS.catIcon=svg;
function slugCat(h,abs){var m=/categories\/([a-z0-9-]+)\.html/.exec(abs||h||"");return m&&m[1]!=="index"?(S[m[1]]||m[1].replace(/-/g," ")):null}
function add(el,c){if(!el)return;for(var i=0;i<el.children.length;i++)if((el.children[i].getAttribute("class")||"").indexOf("cico")>-1)return;el.insertAdjacentHTML("afterbegin",svg(c));el.classList.add("has-cico")}
function run(root){root=root||document;
 root.querySelectorAll(".b.cat").forEach(function(b){add(b,b.textContent)});
 root.querySelectorAll(".chip[data-c]").forEach(function(b){if(b.dataset.c!=="all")add(b,b.dataset.c)});
 root.querySelectorAll(".cattile[data-cat]").forEach(function(a){add(a,a.dataset.cat)});
 root.querySelectorAll('a[href$=".html"]').forEach(function(a){var c=slugCat(null,a.href);if(!c)return;if(a.classList.contains("b")||a.classList.contains("chip"))add(a,c);else if(a.classList.contains("card"))add(a.querySelector(".ct h3"),c)})}
function hdr(){var c=slugCat(location.pathname);if(c){var h=document.querySelector("main h1, section h1, h1");add(h,c)}}
function init(){run();hdr();new MutationObserver(function(ms){var R=[];ms.forEach(function(m){m.addedNodes.forEach(function(n){if(n.nodeType!==1||(n.getAttribute("class")||"").indexOf("cico")>-1)return;var p=n.parentNode||n;if(R.indexOf(p)<0)R.push(p)})});R.forEach(function(p){if(p.isConnected)run(p)})}).observe(document.body,{childList:true,subtree:true})}
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",init):init()})();

/* Relative "Added X days ago" for <time class="ago" datetime="YYYY-MM-DD"> (static date stays as fallback/tooltip) */
(function(){function ago(r){(r||document).querySelectorAll("time.ago:not([data-ago])").forEach(function(t){var d=t.getAttribute("datetime");if(!/^\d{4}-\d{2}-\d{2}$/.test(d))return;var p=d.split("-"),then=new Date(+p[0],p[1]-1,+p[2]),now=new Date(),n=Math.round((new Date(now.getFullYear(),now.getMonth(),now.getDate())-then)/864e5);if(n<0)return;t.title=t.textContent;t.textContent=n===0?"today":n===1?"yesterday":n<60?n+" days ago":n<730?Math.round(n/30.4)+" months ago":Math.round(n/365)+" years ago";t.setAttribute("data-ago","1")})}
document.readyState==="loading"?document.addEventListener("DOMContentLoaded",function(){ago()}):ago();window.asAgo=ago})();

/* Icon-only hamburger at every width. Full-height sheet, focus trap, Escape closes. */
(function(){
  if(window.__asNav)return;
  window.__asNav=1;
  var nav=document.querySelector("nav.sitenav");
  if(!nav)return;
  var btn=nav.querySelector(".navburger");
  var panel=nav.querySelector(".navlinks");
  var closer=nav.querySelector(".mclose");
  var groups=Array.prototype.slice.call(nav.querySelectorAll(".navgroup"));
  var lock=false;
  var lastFocus=null;
  function items(){
    if(!panel)return [];
    return Array.prototype.slice.call(panel.querySelectorAll("a[href], button:not([disabled]), summary, input:not([type=hidden])")).filter(function(el){
      return el.offsetParent!==null||el===document.activeElement;
    });
  }
  function sync(){
    groups.forEach(function(d){
      var s=d.querySelector("summary");
      if(s)s.setAttribute("aria-expanded",d.open?"true":"false");
    });
  }
  function openMenu(){
    lastFocus=document.activeElement;
    nav.classList.add("is-open");
    document.body.classList.add("as-nav-open");
    if(btn)btn.setAttribute("aria-expanded","true");
    if(panel)panel.setAttribute("aria-hidden","false");
    var start=closer||items()[0];
    if(start)start.focus();
  }
  function closeMenu(restore){
    nav.classList.remove("is-open");
    document.body.classList.remove("as-nav-open");
    if(btn)btn.setAttribute("aria-expanded","false");
    if(panel)panel.setAttribute("aria-hidden","true");
    lock=true;
    groups.forEach(function(d){d.open=false});
    lock=false;
    sync();
    if(restore){
      var back=(lastFocus&&lastFocus.focus)?lastFocus:btn;
      if(back)back.focus();
    }
  }
  groups.forEach(function(d){d.addEventListener("toggle",function(){if(!lock)sync()})});
  if(btn)btn.addEventListener("click",function(){
    if(nav.classList.contains("is-open"))closeMenu(true);
    else openMenu();
  });
  if(closer)closer.addEventListener("click",function(){closeMenu(true)});
  document.addEventListener("keydown",function(e){
    if(e.key!=="Escape"||!nav.classList.contains("is-open"))return;
    e.preventDefault();
    closeMenu(true);
  });
  document.addEventListener("click",function(e){
    if(!nav.classList.contains("is-open"))return;
    if(e.target.closest(".navsheet")||e.target.closest(".navburger"))return;
    closeMenu(false);
  });
  if(panel)panel.addEventListener("keydown",function(e){
    if(e.key!=="Tab"||!nav.classList.contains("is-open"))return;
    var list=items();
    if(!list.length)return;
    var first=list[0],last=list[list.length-1];
    if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
    else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
  });
  sync();
  if(panel)panel.setAttribute("aria-hidden","true");
  try{
    var q=new URLSearchParams(location.search);
    if(q.get("menu")==="open")openMenu();
  }catch(e){}
})();

/* TASK-65 sponsor rails: 46px scrolling top/bottom tapes from data/sponsor_rail.json.
   Embedded fallback mirrors the config so the rails render even if the fetch fails;
   the fetch (same-origin) picks up slot changes without an app.js edit. */
(function(){
  if(window.__asSponsorRail)return;
  window.__asSponsorRail=1;
  var FALLBACK={price_usd:39,billing:"month",slots:[
    {id:"T1",rail:"top",name:"",category:"",url:"",logo:""},
    {id:"T2",rail:"top",name:"",category:"",url:"",logo:""},
    {id:"T3",rail:"top",name:"",category:"",url:"",logo:""},
    {id:"B1",rail:"bottom",name:"",category:"",url:"",logo:""},
    {id:"B2",rail:"bottom",name:"",category:"",url:"",logo:""},
    {id:"B3",rail:"bottom",name:"",category:"",url:"",logo:""}]};
  var base="";
  try{
    var src=(document.currentScript&&document.currentScript.getAttribute("src"))||"";
    base=src.replace(/app\.js(\?.*)?$/,"");
  }catch(e){}
  /* Per-slot checkout_url (live $39/month Stripe links) is used only by submit.html; ignore it here. */
  function railView(slots){return (slots||[]).map(function(s){return [s.id,s.rail,s.name||"",s.category||"",s.url||"",s.logo||""];});}
  function item(cfg,slot,dup){
    var a=document.createElement("a");
    a.className="sp-tape-item"+(slot.name?"":" open");
    /* TASK-67 FOUC guard: layout only, never colours (theme toggle stays in CSS). */
    a.style.display="flex";a.style.alignItems="center";a.style.height="46px";a.style.whiteSpace="nowrap";
    if(dup){a.setAttribute("aria-hidden","true");a.tabIndex=-1;}
    if(slot.name){
      a.href=slot.url;a.target="_blank";a.rel="sponsored nofollow noopener noreferrer";
      a.setAttribute("aria-label","Sponsored: "+slot.name);
      if(slot.logo){
        var img=document.createElement("img");
        img.src=base+slot.logo;img.alt="";img.width=20;img.height=20;img.loading="lazy";
        a.appendChild(img);
      }
      var label=document.createElement("span");
      label.className="sp-tape-label";label.textContent=slot.name;
      a.appendChild(label);
      if(slot.category){
        var cat=document.createElement("span");
        cat.className="sp-tape-label sp-tape-cat";cat.textContent="· "+slot.category;
        cat.style.opacity=".65";cat.style.fontWeight="400";
        a.appendChild(cat);
      }
    }else{
      a.href=base+"submit.html#rail-slots";
      var cta=document.createElement("span");
      cta.className="sp-tape-label";
      cta.textContent="+ your product · $"+(cfg.price_usd||39)+"/month + FAST-TRACK";
      a.appendChild(cta);
    }
    return a;
  }
  function rail(cfg,which){
    var slots=(cfg.slots||[]).filter(function(s){return s.rail===which;});
    if(!slots.length)return null;
    var rm=!!(window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    var tape=document.createElement("div");
    tape.className="sp-tape "+which;
    tape.style.boxSizing="border-box";tape.style.height="46px";
    if(rm){tape.style.overflowX="auto";tape.style.overflowY="hidden";}else{tape.style.overflow="hidden";}
    tape.setAttribute("role","complementary");
    tape.setAttribute("aria-label","Sponsors");
    var track=document.createElement("div");
    track.className="sp-tape-track";
    track.style.display="flex";track.style.width="max-content";track.style.whiteSpace="nowrap";
    for(var h=0;h<2;h++){
      var half=document.createElement("div");
      half.className="sp-tape-half";
      half.style.display=(h===1&&rm)?"none":"flex";half.style.height="46px";half.style.flex="none";half.style.alignItems="center";half.style.whiteSpace="nowrap";
      if(h===1)half.setAttribute("aria-hidden","true");
      /* Repeat the slot sequence so one half always fills wide screens. */
      for(var r=0;r<4;r++){
        for(var i=0;i<slots.length;i++)half.appendChild(item(cfg,slots[i],h===1||r>0));
      }
      track.appendChild(half);
    }
    tape.addEventListener("touchend",function(ev){var t=ev.target&&ev.target.closest?ev.target.closest(".sp-tape-item"):null;if(t)setTimeout(function(){if(document.activeElement===t)t.blur();},0);},{passive:true});
    tape.appendChild(track);
    return tape;
  }
  function render(cfg){
    if(!cfg||!cfg.slots||document.querySelector(".sp-tape"))return;
    var top=rail(cfg,"top"),bottom=rail(cfg,"bottom");
    if(!top&&!bottom)return;
    if(top)document.body.insertBefore(top,document.body.firstChild);
    if(bottom)document.body.appendChild(bottom);
    document.body.classList.add("has-sp-tape");
  }
  function start(){
    render(FALLBACK);
    try{
      fetch(base+"data/sponsor_rail.json",{cache:"no-cache"})
        .then(function(r){return r.ok?r.json():null;})
        .then(function(cfg){
          if(!cfg||JSON.stringify([cfg.price_usd,railView(cfg.slots)])===JSON.stringify([FALLBACK.price_usd,railView(FALLBACK.slots)]))return;
          document.querySelectorAll(".sp-tape").forEach(function(el){el.remove();});
          render(cfg);
        }).catch(function(){});
    }catch(e){}
  }
  document.readyState==="loading"?document.addEventListener("DOMContentLoaded",start):start();
})();

/* Dec 30 2026: labeled Sponsored slot on /best/ and /compare/. Separate from the editorial list. Hidden when no active $49/$99 buyer is related to the page. */
(function sponsoredSlot(){
  var path=location.pathname||"";
  if(!/\/(best|compare)\//.test(path))return;
  function todayPT(){
    try{return new Date().toLocaleDateString("en-CA",{timeZone:"America/Los_Angeles"});}catch(e){return new Date().toISOString().slice(0,10);}
  }
  function isTopTier(entry){
    var note=String(entry&&entry.note||"");
    var amount=Number(entry&&entry.amount);
    return amount===49||amount===99||/\$49|\$99/.test(note);
  }
  function active(entry, today){
    if(!entry||!entry.paid||!entry.slug||!isTopTier(entry))return false;
    if(entry.expires&&String(entry.expires)<today)return false;
    return true;
  }
  function pageSlugs(){
    var set={};
    document.querySelectorAll('a[href*="tools/"]').forEach(function(a){
      var m=(a.getAttribute("href")||"").match(/tools\/([a-z0-9-]+)\.html/i);
      if(m)set[m[1]]=1;
    });
    return set;
  }
  function anchor(){
    return document.querySelector(".cmpwrap")||document.querySelector(".tablewrap")||document.querySelector("table.cmptbl")||document.querySelector("table.cmp");
  }
  function render(items, names){
    var host=anchor();
    if(!host||!items.length||document.querySelector(".sponsored-slot"))return;
    var box=document.createElement("aside");
    box.className="sponsored-slot";
    box.setAttribute("aria-label","Sponsored");
    var lab=document.createElement("p");
    lab.className="sponsored-label";
    lab.textContent="Sponsored";
    box.appendChild(lab);
    items.forEach(function(entry){
      var a=document.createElement("a");
      a.className="sponsored-slot-item";
      var prefix=path.indexOf("/best/")>=0||path.indexOf("/compare/")>=0?"../":"";
      a.href=prefix+"tools/"+entry.slug+".html";
      a.textContent=names[entry.slug]||entry.slug;
      box.appendChild(a);
    });
    host.parentNode.insertBefore(box, host);
  }
  function start(){
    var today=todayPT();
    fetch("/featured.json",{credentials:"same-origin"}).then(function(r){return r.ok?r.json():[];}).then(function(rows){
      if(!Array.isArray(rows))rows=[];
      var slugs=pageSlugs();
      var items=rows.filter(function(entry){return active(entry, today)&&slugs[entry.slug];});
      if(!items.length)return;
      return fetch("/api/tools.json",{credentials:"same-origin"}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;}).then(function(data){
        var names={};
        var list=Array.isArray(data)?data:(data&&Array.isArray(data.tools)?data.tools:[]);
        list.forEach(function(t){if(t&&t.slug)names[t.slug]=t.name||t.slug;});
        render(items, names);
      });
    }).catch(function(){});
  }
  document.readyState==="loading"?document.addEventListener("DOMContentLoaded",start):start();
})();
