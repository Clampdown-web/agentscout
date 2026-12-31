/* Homepage v2: Ask calls /api/ask, then falls back to directory search. */
(function(){
  if(!document.body.classList.contains("home-v2")) return;
  var LAST_KEY="as_home_last_visit";
  var FEED_N=24;
  var esc=function(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
  var fmt=function(n){return Number(n).toLocaleString("en-US")};
  var catslug=function(c){return String(c||"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")};
  var catLabel=function(c){c=String(c||""); if(c==="browser/computer use") return "Browser & computer use"; if(c==="MCP servers") return "MCP servers"; return c?c.charAt(0).toUpperCase()+c.slice(1):c};
  var page=function(t){var s=t&&t.slug;return typeof s==="string"&&/^[a-z0-9][a-z0-9-]{0,80}$/.test(s)?"tools/"+encodeURIComponent(s)+".html":""};
  var logo=function(t){var u=t&&t.logo||"";return /^(https?:\/\/|assets\/)/i.test(u)?u:""};
  var short=function(s,n){s=String(s||"");return s.length<=n?s:s.slice(0,n).replace(/\s+\S*$/,"")+"…"};
  var N=function(x){return String(x||"").toLowerCase().replace(/[\s._\-]+/g,"")};
  var STOP={a:1,an:1,the:1,for:1,to:1,of:1,and:1,or:1,in:1,on:1,with:1,that:1,can:1,me:1,my:1,i:1,which:1,what:1,best:1,give:1,how:1,does:1,is:1,are:1};
  function score(t,q){
    if(!q) return 1;
    var nq=N(q), words=q.toLowerCase().split(/[^a-z0-9]+/).filter(function(w){return w&&!STOP[w]&&w.length>1});
    var n=N(t.name), sl=N(t.slug);
    if(n===nq||sl===nq) return 1000;
    if(nq&&n.indexOf(nq)===0) return 800-n.length;
    if(nq&&(n.indexOf(nq)>=0||sl.indexOf(nq)>=0)) return 600-n.length;
    var tg=N([t.category].concat(t.use_cases||[]).join(" "));
    var d=N([t.description,t.pricing,t.pricing_detail,t.audience].join(" "));
    if(nq&&tg.indexOf(nq)>=0) return 300;
    if(nq&&d.indexOf(nq)>=0) return 200;
    var text=[t.name,t.slug,t.description,t.category,t.pricing,t.pricing_detail,t.audience].concat(t.use_cases||[]).join(" ").toLowerCase();
    if(!words.length) return 0;
    var hits=0;
    for(var i=0;i<words.length;i++) if(new RegExp("(?:^|[^a-z0-9])"+words[i]+"(?:$|[^a-z0-9])").test(text)) hits++;
    if(!hits) return 0;
    var coverage=hits/words.length;
    if(coverage<0.5&&hits<2) return 0;
    return Math.round(40+coverage*160+hits*8);
  }
  function newest(a,b){return String(b.added||"").localeCompare(String(a.added||""))||((b.id||0)-(a.id||0))}
  function listed(tools, hidden){
    return (tools||[]).filter(function(t){return t&&t.slug&&!(hidden&&hidden[t.slug])});
  }
  function freshNew(tools){
    return listed(tools).filter(function(t){return !t.catalog_only&&!t.seed}).sort(newest);
  }
  function ptDate(iso){
    try{return new Intl.DateTimeFormat("en-CA",{timeZone:"America/Los_Angeles",year:"numeric",month:"2-digit",day:"2-digit"}).format(iso?new Date(iso):new Date())}
    catch(e){return (iso?new Date(iso):new Date()).toISOString().slice(0,10)}
  }
  function fmtDay(d){
    try{return new Date(d+"T12:00:00").toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric",timeZone:"America/Los_Angeles"})}
    catch(e){return d}
  }
  function boosts(featured){
    var today=ptDate();
    var out={};
    (featured||[]).forEach(function(f){
      if(!f||!f.paid||!f.slug) return;
      if(f.expires && f.expires<today) return;
      var note=String(f.note||"");
      var amt=Number(f.amount||15);
      if(amt===15 || /fast-track|launch boost/i.test(note)) out[f.slug]=1;
    });
    return out;
  }
  function bay(r){return r&&r.count?(r.avg*r.count+12)/(r.count+3):0}
  function lovedTop(tools, reviews){
    var by={}; tools.forEach(function(t){by[t.slug]=t});
    var R=reviews&&reviews.tools||{};
    var keys=Object.keys(R).filter(function(k){return by[k]&&R[k]&&R[k].count});
    keys.sort(function(a,b){return bay(R[b])-bay(R[a])||R[b].count-R[a].count||by[a].name.localeCompare(by[b].name)});
    return keys.slice(0,10).map(function(k,i){return {rank:i+1,tool:by[k],count:R[k].count}});
  }
  function lastVisitPrev(){
    var prev=null;
    try{prev=localStorage.getItem(LAST_KEY)}catch(e){}
    try{localStorage.setItem(LAST_KEY,new Date().toISOString())}catch(e){}
    return prev;
  }
  function isSince(tool, prev){
    if(!prev||!tool||!tool.added) return false;
    var prevDay=ptDate(prev);
    return String(tool.added)>prevDay;
  }
  function rowHtml(t, prev, boost){
    var href=page(t);
    var img=logo(t)?'<img src="'+esc(logo(t))+'" alt="" width="36" height="36" loading="lazy" decoding="async">':"";
    var meta="";
    if(isSince(t, prev)) meta+='<span class="since">New since your last visit</span>';
    if(boost[t.slug]) meta+='<span class="boost">Launch Boost</span>';
    meta+='<span class="tag">'+esc(t.category)+'</span><span class="tag">'+esc(t.pricing||"")+'</span>';
    var inner='<div>'+img+'</div><div><b>'+esc(t.name)+'</b><small>'+esc(short(t.description,140))+'</small><div class="meta">'+meta+'</div></div>';
    return href?'<a class="fr" href="'+href+'">'+inner+'</a>':'<div class="fr">'+inner+'</div>';
  }
  function lbHtml(rows, phone){
    var lis=rows.map(function(r){
      var t=r.tool, href=page(t);
      var medal=r.rank<=3?" lb"+r.rank:"";
      var img=logo(t)?'<img src="'+esc(logo(t))+'" alt="'+esc(t.name)+' logo" width="28" height="28" loading="lazy" decoding="async">':"";
      var votes=r.count===1?"1 rating":fmt(r.count)+" ratings";
      return '<li class="lbr'+medal+'"><span class="lbn">'+r.rank+'</span><span class="ico sm">'+img+'</span><a class="lbcopy" href="'+(href||"#")+'"><b>'+esc(t.name)+'</b><span class="lbinfo">'+esc(t.category)+'</span></a><span class="lbvotes">'+votes+'</span></li>';
    }).join("");
    return '<div class="lbprev'+(phone?" phoneonly":"")+'"><h3 class="lbprev-h">Most <span class="hl">loved</span></h3><ol class="lbl">'+lis+'</ol><a class="lbprev-more" href="leaderboard/">See full leaderboard</a></div>';
  }
  function sideHtml(id, phone){
    var row=(state.sides&&state.sides[id])||{};
    if(row.name&&row.url){
      var mark=logo(row)?'<img src="'+esc(logo(row))+'" alt="" width="28" height="28">':'<span class="sidelogo">'+esc(id)+'</span>';
      return '<article class="sidecard'+(phone?" phoneonly":"")+'"><div class="sidetop"><span class="splab">SPONSORED</span><span class="sid">'+esc(id)+'</span></div><div class="sidebody">'+mark+'<div><b>'+esc(row.name)+'</b><small>'+esc(row.pitch||row.description||"")+'</small></div></div><a class="visit" href="'+esc(row.url)+'" rel="sponsored nofollow noopener noreferrer">Visit</a></article>';
    }
    return "";
  }
  function fitSideColumn(){
    var side=document.getElementById("feedside");
    if(!side) return;
    var fit=function(){
      side.classList.remove("feedside-static");
      var rail=document.querySelector(".sp-tape.bottom");
      var railH=rail?rail.getBoundingClientRect().height:46;
      if(window.matchMedia("(min-width:980px)").matches && side.scrollHeight+112+railH+8>window.innerHeight){
        side.classList.add("feedside-static");
      }
    };
    fit();
    setTimeout(fit, 400);
    if(!fitSideColumn.bound){
      fitSideColumn.bound=true;
      fitSideColumn.width=window.innerWidth;
      var timer=0;
      var onResize=function(){
        var w=window.innerWidth;
        if(w===fitSideColumn.width) return;
        fitSideColumn.width=w;
        clearTimeout(timer);
        timer=setTimeout(fit, 160);
      };
      window.addEventListener("resize", onResize);
      window.addEventListener("orientationchange", function(){
        fitSideColumn.width=0;
        onResize();
      });
    }
  }
  function renderSides(){
    var side=document.getElementById("feedside");
    if(!side) return;
    side.querySelectorAll(".sidecard").forEach(function(card){ card.remove(); });
    var note=side.querySelector(".ranknote");
    var html=sideHtml("S1", false)+sideHtml("S2", false);
    if(note) note.insertAdjacentHTML("beforebegin", html);
    else side.insertAdjacentHTML("beforeend", html);
  }
  var state={tools:[], hidden:{}, featured:[], reviews:{}, home:null, prev:null, chip:"latest", sides:{}};
  function chipMatch(t, chip){
    if(chip==="latest") return true;
    if(chip==="mcp") return t.category==="MCP servers";
    if(chip==="coding") return t.category==="coding";
    if(chip==="browser") return t.category==="browser/computer use";
    if(chip==="voice") return t.category==="voice";
    if(chip==="video") return t.category==="video generation";
    return true;
  }
  function renderCats(){
    var box=document.getElementById("feedcats");
    if(!box||!state.home||!Array.isArray(state.home.categories)) return;
    var cats=state.home.categories.slice(0,10);
    var n=state.home.categories_count||state.home.categories.length;
    box.innerHTML='<h3>Categories</h3>'+cats.map(function(c){
      return '<a href="categories/'+catslug(c.name)+'.html"><span>'+esc(catLabel(c.name))+'</span><b>'+fmt(c.count)+'</b></a>';
    }).join("")+'<a class="allc" href="categories/">All '+fmt(n)+' categories →</a>';
  }
  function renderFeed(){
    var box=document.getElementById("feed-rows");
    if(!box) return;
    var boost=boosts(state.featured);
    var rows=freshNew(listed(state.tools, state.hidden)).filter(function(t){return chipMatch(t, state.chip)}).slice(0, FEED_N);
    var loved=lovedTop(listed(state.tools, state.hidden), state.reviews);
    var html="";
    rows.forEach(function(t,i){
      html+=rowHtml(t, state.prev, boost);
      if(i===5){
        html+=lbHtml(loved, true);
        html+=sideHtml("S1", true);
        html+=sideHtml("S2", true);
      }
    });
    box.innerHTML=html;
    var sub=document.getElementById("new-today-sub");
    if(sub && state.home && state.home.stats){
      var st=state.home.stats;
      var day=st.last||"";
      var n=st.lastN||st.today||0;
      sub.textContent="The newest AI agent tools and MCP servers, from "+fmtDay(day)+". "+fmt(n)+" added that day.";
    }
    var upd=document.getElementById("feed-updated");
    if(upd && state.home && state.home.stats && state.home.stats.last) upd.textContent="Updated "+fmtDay(state.home.stats.last);
    var side=document.getElementById("feedside-lb");
    if(side) side.innerHTML=lbHtml(loved, false);
    renderSides();
  }
  var ASK_URL="https://votes.agentscouthq.com/api/ask";
  var askSeq=0;
  function hasWord(t,w){
    var text=[t.name,t.slug,t.description,t.category,t.pricing,t.pricing_detail,t.audience].concat(t.use_cases||[]).join(" ").toLowerCase();
    return new RegExp("(?:^|[^a-z0-9])"+w+"(?:$|[^a-z0-9])").test(text);
  }
  function localMatches(q){
    var tools=listed(state.tools, state.hidden);
    var words=String(q||"").toLowerCase().split(/[^a-z0-9]+/).filter(function(w){return w&&!STOP[w]&&w.length>1});
    var df={}, i, w;
    for(i=0;i<words.length;i++){
      w=words[i]; df[w]=0;
      for(var j=0;j<tools.length;j++) if(hasWord(tools[j], w)) df[w]++;
    }
    var present=words.filter(function(word){return df[word]>0}).sort(function(a,b){return df[a]-df[b]||b.length-a.length});
    var generic={agent:1,agents:1,tool:1,tools:1,open:1,source:1,server:1,servers:1};
    var distinctive=present.filter(function(word){return !generic[word]});
    var required=distinctive[0]||present[0]||"";
    var ranked=[];
    tools.forEach(function(t){
      var s=score(t,q);
      if(s<=0) return;
      if(required && !hasWord(t, required)) return;
      words.forEach(function(word){
        if(df[word]>0 && hasWord(t, word)) s+=Math.round(40*Math.log((tools.length+1)/df[word]));
      });
      var category=String(t.category||"").toLowerCase();
      if(distinctive.some(function(word){return category.indexOf(word)>=0})) s+=120;
      ranked.push([t,s]);
    });
    ranked.sort(function(a,b){return b[1]-a[1]||newest(a[0],b[0])});
    return ranked.map(function(x){return x[0]});
  }
  function markAskOverflow(){
    var ans=document.getElementById("ask-ans");
    if(!ans) return;
    ans.classList.toggle("is-overflow", ans.scrollHeight>ans.clientHeight+1);
  }
  function directoryScore(t, q){
    if(!q) return 1;
    var nq=N(q), words=String(q).toLowerCase().split(/[\s._\-]+/).filter(Boolean);
    var n=N(t.name), sl=N(t.slug);
    if(n===nq||sl===nq) return 1000;
    if(n.indexOf(nq)===0) return 800-n.length;
    if(n.indexOf(nq)>=0||sl.indexOf(nq)>=0) return 600-n.length;
    var tg=N([t.category].concat(t.use_cases||[]).join(" "));
    var d=N([t.description,t.pricing,t.pricing_detail,t.audience].join(" "));
    if(tg.indexOf(nq)>=0) return 300;
    if(d.indexOf(nq)>=0) return 200;
    var all=N([t.name,t.description,t.category,t.pricing,t.pricing_detail,t.audience].concat(t.use_cases||[]).join(" "));
    return words.length>1&&words.every(function(w){return all.indexOf(N(w))>=0})?100:0;
  }
  function directoryMatchCount(q){
    var tools=listed(state.tools, state.hidden);
    var n=0;
    for(var i=0;i<tools.length;i++) if(directoryScore(tools[i], q)>0) n++;
    return n;
  }
  function applyDirectoryQuery(q){
    q=String(q||"").trim();
    var input=document.getElementById("q");
    if(input){
      input.value=q;
      input.dispatchEvent(new Event("input",{bubbles:true}));
    }
    var form=document.getElementById("spanel");
    if(form){
      if(typeof form.requestSubmit==="function") form.requestSubmit();
      else form.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}));
    }
    var directory=document.getElementById("directory");
    if(directory) directory.scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth", block:"start"});
  }
  function renderAsk(q, matches, answer, ai){
    var ans=document.getElementById("ask-ans");
    if(!ans) return;
    ans.hidden=false;
    var cards=(matches||[]).slice(0,4).map(function(t){
      var href=page(t);
      var img=logo(t)?'<span class="ico sm"><img src="'+esc(logo(t))+'" alt="" width="28" height="28" loading="lazy"></span>':"<span></span>";
      return '<a class="ac" href="'+(href||"#")+'">'+img+'<div><b>'+esc(t.name)+'</b></div><span class="tag">'+esc(t.pricing||"")+'</span></a>';
    }).join("");
    var total=directoryMatchCount(q);
    var empty=total?"":'<p>No tools match that search. Try a different phrase, or browse all tools.</p>';
    var label=ai?"AI answer · picks come from our directory":"Top matches";
    var text=answer?'<p>'+esc(answer)+'</p>':"";
    var more=total
      ? '<a class="browse-all" href="#directory" data-see-all="'+esc(q)+'">See all '+fmt(total)+' matches →</a>'
      : '<a class="browse-all" href="#directory">Or browse all tools →</a>';
    ans.innerHTML='<p class="ans-k">'+label+'</p>'+text+empty+'<div class="ans-cards">'+cards+'</div>'+more;
    markAskOverflow();
  }
  function renderAskLoading(){
    var ans=document.getElementById("ask-ans");
    if(!ans) return;
    ans.hidden=false;
    ans.innerHTML='<p class="ans-k">Ask AgentScout</p><p class="ask-load">Looking through the directory…</p>';
    markAskOverflow();
  }
  function runAsk(q){
    q=String(q||"").trim().slice(0,300);
    if(!q) return;
    var input=document.getElementById("ask-q");
    if(input) input.value=q;
    var dir=document.getElementById("q");
    if(dir){dir.value=q; dir.dispatchEvent(new Event("input",{bubbles:true}))}
    var local=localMatches(q);
    var seq=++askSeq;
    renderAskLoading();
    var ctrl=typeof AbortController==="function"?new AbortController():null;
    var timer=setTimeout(function(){ if(ctrl) ctrl.abort(); }, 12000);
    fetch(ASK_URL,{
      method:"POST",
      headers:{"content-type":"application/json"},
      body:JSON.stringify({q:q}),
      signal:ctrl?ctrl.signal:undefined
    }).then(function(r){return r.ok?r.json():null}).then(function(doc){
      if(seq!==askSeq) return;
      if(doc && doc.mode==="ai" && doc.answer){
        var tools=Array.isArray(doc.tools)&&doc.tools.length?doc.tools:local;
        renderAsk(q, tools, doc.answer, true);
        return;
      }
      var tools=doc&&Array.isArray(doc.tools)&&doc.tools.length?doc.tools:local;
      renderAsk(q, tools, doc&&doc.answer||"", false);
    }).catch(function(){
      if(seq!==askSeq) return;
      renderAsk(q, local, "", false);
    }).then(function(){ clearTimeout(timer); });
  }
  function bindAsk(){
    var form=document.getElementById("ask-form");
    if(form) form.addEventListener("submit", function(e){e.preventDefault(); runAsk((document.getElementById("ask-q")||{}).value)});
    var ans=document.getElementById("ask-ans");
    if(ans) ans.addEventListener("click", function(e){
      var link=e.target.closest("[data-see-all]");
      if(!link) return;
      e.preventDefault();
      applyDirectoryQuery(link.getAttribute("data-see-all")||"");
    });
    document.querySelectorAll("#ask-agentscout .ask-chips button").forEach(function(btn){
      btn.addEventListener("click", function(){
        document.querySelectorAll("#ask-agentscout .ask-chips button").forEach(function(b){b.classList.toggle("on", b===btn)});
        runAsk(btn.getAttribute("data-q")||btn.textContent);
      });
    });
    document.querySelectorAll("#new-today .feed-chips button").forEach(function(btn){
      btn.addEventListener("click", function(){
        state.chip=btn.getAttribute("data-chip")||"latest";
        document.querySelectorAll("#new-today .feed-chips button").forEach(function(b){b.classList.toggle("on", b===btn)});
        renderFeed();
      });
    });
  }
  function applyHealth(doc){
    state.hidden={};
    var bag=(doc&&doc.tools)||{};
    Object.keys(bag).forEach(function(slug){
      var row=bag[slug]||{};
      if(row.resolved_on||row.classification==="ok") return;
      if(row.hidden_since) state.hidden[slug]=1;
    });
  }
  state.prev=lastVisitPrev();
  bindAsk();
  markAskOverflow();
  var askWidth=window.innerWidth;
  addEventListener("resize", function(){
    if(window.innerWidth===askWidth) return;
    askWidth=window.innerWidth;
    markAskOverflow();
  });
  Promise.all([
    fetch("tools.json").then(function(r){return r.ok?r.json():[]}),
    fetch("data/link_health.json").then(function(r){return r.ok?r.json():{}}).catch(function(){return {}}),
    fetch("featured.json").then(function(r){return r.ok?r.json():[]}).catch(function(){return []}),
    fetch("reviews.json").then(function(r){return r.ok?r.json():{}}).catch(function(){return {}}),
    fetch("api/home.json").then(function(r){return r.ok?r.json():null}).catch(function(){return null}),
    fetch("api/metrics.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).catch(function(){return null}),
    fetch("data/side_spots.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():{}}).catch(function(){return {}})
  ]).then(function(pair){
    var tools=pair[0];
    state.tools=Array.isArray(tools)?tools:(tools&&tools.tools)||[];
    applyHealth(pair[1]);
    state.featured=Array.isArray(pair[2])?pair[2]:[];
    state.reviews=pair[3]||{};
    state.home=pair[4];
    state.sides={};
    ((pair[6]&&pair[6].slots)||[]).forEach(function(row){ if(row&&row.id) state.sides[row.id]=row; });
    if(pair[5]&&state.home){
      if(pair[5].categories_count) state.home.categories_count=pair[5].categories_count;
    }
    renderCats();
    renderFeed();
    fitSideColumn();
    var p=new URLSearchParams(location.search);
    if(p.get("q")) runAsk(p.get("q"));
  }).catch(function(){});
})();
