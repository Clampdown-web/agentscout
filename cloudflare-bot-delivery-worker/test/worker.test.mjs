import {test} from "node:test"; import assert from "node:assert";
import worker, {verifyStripeSignature} from "../src/index.js";
async function sign(secret, t, payload){
  const key=await crypto.subtle.importKey("raw",new TextEncoder().encode(secret),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
  const sig=await crypto.subtle.sign("HMAC",key,new TextEncoder().encode(`${t}.${payload}`));
  return [...new Uint8Array(sig)].map(b=>b.toString(16).padStart(2,"0")).join("");
}
test("signature verify + replay rejection",async()=>{
  const t=1700000000, payload='{"id":"evt_test"}';
  const v1=await sign("whsec_test",t,payload);
  assert.equal(await verifyStripeSignature(payload,`t=${t},v1=${v1}`,"whsec_test",t+10),true);
  assert.equal(await verifyStripeSignature(payload,`t=${t},v1=${v1}`,"whsec_test",t+10000),false);
  assert.equal(await verifyStripeSignature(payload,`t=${t},v1=${"0".repeat(64)}`,"whsec_test",t+10),false);});
test("webhook paid test-mode payload + KV idempotency",async()=>{
  const kv=new Map(); let posts=0;
  const env={STRIPE_WEBHOOK_SECRET:"whsec_test",DELIVERY_WEBHOOK_URL:"https://example.invalid/hook",DELIVERY_WEBHOOK_SECRET:"s",
    DOWNLOAD_SIGNING_SECRET:"dl_secret_test",
    DELIVERY_KV:{get:async k=>kv.get(k),put:async(k,v)=>kv.set(k,v)}};
  const orig=globalThis.fetch; globalThis.fetch=async()=>{posts++;return new Response("ok");};
  try{
    const t=Math.floor(Date.now()/1000);
    const payload=JSON.stringify({id:"evt_1",type:"checkout.session.completed",livemode:false,data:{object:{payment_status:"paid",client_reference_id:"graphic-designer",customer_details:{email:"buyer@example.com"},amount_total:3500,currency:"usd"}}});
    const v1=await sign("whsec_test",t,payload);
    const req=()=>new Request("https://delivery.agentscouthq.com/stripe-webhook",{method:"POST",headers:{"stripe-signature":`t=${t},v1=${v1}`},body:payload});
    let r=await worker.fetch(req(),env); assert.equal(r.status,200); assert.equal((await r.json()).zips,1);
    r=await worker.fetch(req(),env); assert.equal((await r.json()).duplicate,true); assert.equal(posts,1);
  } finally { globalThis.fetch=orig; }});

import {slugsForSession} from "../src/index.js";
const sess=(ref,cents,extra={})=>({client_reference_id:ref,amount_total:cents,currency:"usd",...extra});
test("underpaid spoofed refs deliver nothing",()=>{
  assert.equal(slugsForSession(sess("all25",3500)),null);
  assert.equal(slugsForSession(sess("bundle-4",3500)),null);
  assert.equal(slugsForSession(sess("accountant_copywriter",7000)),null);
  assert.equal(slugsForSession(sess("accountant_accountant_accountant_accountant_accountant",11900)),null);
  assert.equal(slugsForSession(sess("graphic-designer",3500,{currency:"eur"})),null);});
test("all25 via payment_link with blank ref",()=>{
  assert.equal(slugsForSession(sess("",34900,{payment_link:"plink_1UVgv8KVzDFIUga83wEaqIPN"})).length,25);
  assert.equal(slugsForSession(sess("all25",34900,{payment_link:"plink_1UVgsdKVzDFIUga8BkjhzuB0"})),null);});
test("multiple v1 sigs, bad json 400, missing webhook 500 no KV",async()=>{
  const t=Math.floor(Date.now()/1000), payload='{"id":"evt_x"}';
  const v1=await sign("whsec_test",t,payload);
  assert.equal(await verifyStripeSignature(payload,`t=${t},v1=${"0".repeat(64)},v1=${v1}`,"whsec_test",t+5),true);
  const bad="not json"; const bv=await sign("whsec_test",t,bad);
  let r=await worker.fetch(new Request("https://x/stripe-webhook",{method:"POST",headers:{"stripe-signature":`t=${t},v1=${bv}`},body:bad}),{STRIPE_WEBHOOK_SECRET:"whsec_test"});
  assert.equal(r.status,400);
  const kv=new Map();
  const p2=JSON.stringify({id:"evt_2",type:"checkout.session.completed",livemode:false,data:{object:{payment_status:"paid",client_reference_id:"accountant",amount_total:3500,currency:"usd"}}});
  const v2=await sign("whsec_test",t,p2);
  r=await worker.fetch(new Request("https://x/stripe-webhook",{method:"POST",headers:{"stripe-signature":`t=${t},v1=${v2}`},body:p2}),
    {STRIPE_WEBHOOK_SECRET:"whsec_test",DELIVERY_KV:{get:async k=>kv.get(k),put:async(k,v)=>kv.set(k,v)}});
  assert.equal(r.status,500); assert.equal(kv.size,0);});

import {signedDownloadUrl, verifyDownloadToken, BOT_ZIP_KEYS} from "../src/index.js";
test("signed download: valid streams zip, tampered 401, expired 403, unknown 404",async()=>{
  const now=Math.floor(Date.now()/1000);
  const env={DOWNLOAD_SIGNING_SECRET:"dl_secret_test",
    BOT_ZIPS_BUCKET:{get:async k=>k==="graphic-designer.zip"?{body:"PK-zip-bytes",size:12}:null}};
  const url=await signedDownloadUrl("graphic-designer","dl_secret_test",now,3600);
  assert.match(url,/^https:\/\/delivery\.agentscouthq\.com\/download\/graphic-designer\?exp=\d+&sig=[0-9a-f]{64}$/);
  let r=await worker.fetch(new Request(url),env);
  assert.equal(r.status,200); assert.equal(await r.text(),"PK-zip-bytes");
  assert.equal(r.headers.get("content-type"),"application/zip");
  assert.match(r.headers.get("content-disposition"),/attachment; filename="graphic-designer\.zip"/);
  assert.equal(r.headers.get("cache-control"),"private, no-store");
  const tampered=url.replace(/sig=[0-9a-f]/,m=>m.endsWith("0")?"sig=1":"sig=0");
  r=await worker.fetch(new Request(tampered),env); assert.equal(r.status,401);
  r=await worker.fetch(new Request("https://delivery.agentscouthq.com/download/graphic-designer"),env);
  assert.equal(r.status,401);
  const expired=await signedDownloadUrl("graphic-designer","dl_secret_test",now-7200,3600);
  r=await worker.fetch(new Request(expired),env); assert.equal(r.status,403);
  assert.equal(await verifyDownloadToken("graphic-designer",now-1,"0".repeat(64),"dl_secret_test",now),"invalid");
  const unknown=await signedDownloadUrl("no-such-bot","dl_secret_test",now,3600);
  r=await worker.fetch(new Request(unknown),env); assert.equal(r.status,404);
  // Known slug, valid token, object missing from bucket -> 404
  const missing=await signedDownloadUrl("copywriter","dl_secret_test",now,3600);
  r=await worker.fetch(new Request(missing),env); assert.equal(r.status,404);
  assert.equal(Object.keys(BOT_ZIP_KEYS).length,30);});
test("webhook delivers signed expiring URL when secret set",async()=>{
  let order=null;
  const env={STRIPE_WEBHOOK_SECRET:"whsec_test",DOWNLOAD_SIGNING_SECRET:"dl_secret_test",
    DELIVERY_WEBHOOK_URL:"https://example.invalid/deliver"};
  const orig=globalThis.fetch;
  globalThis.fetch=async(u,init)=>{order=JSON.parse(init.body);return new Response("ok");};
  try{
    const t=Math.floor(Date.now()/1000);
    const payload=JSON.stringify({id:"evt_dl",type:"checkout.session.completed",livemode:false,data:{object:{payment_status:"paid",client_reference_id:"ops-monitor",customer_details:{email:"buyer@example.com"},amount_total:3900,currency:"usd"}}});
    const v1=await sign("whsec_test",t,payload);
    const r=await worker.fetch(new Request("https://delivery.agentscouthq.com/stripe-webhook",{method:"POST",headers:{"stripe-signature":`t=${t},v1=${v1}`},body:payload}),env);
    assert.equal(r.status,200); assert.equal(order.zips.length,1);
    assert.match(order.zips[0],/^https:\/\/delivery\.agentscouthq\.com\/download\/ops-monitor\?exp=\d+&sig=[0-9a-f]{64}$/);
    const exp=Number(new URL(order.zips[0]).searchParams.get("exp"));
    assert.ok(exp>t+6*24*3600 && exp<=t+7*24*3600+5,"~7 day TTL");
  } finally { globalThis.fetch=orig; }});
test("download guards: malformed % 404, prototype key 404, non-digit exp 401",async()=>{
  const env={DOWNLOAD_SIGNING_SECRET:"dl_secret_test",
    BOT_ZIPS_BUCKET:{get:async()=>({body:"PK",size:2})}};
  let r=await worker.fetch(new Request("https://delivery.agentscouthq.com/download/%E0%A4%A"),env);
  assert.equal(r.status,404);
  r=await worker.fetch(new Request("https://delivery.agentscouthq.com/download/toString"),env);
  assert.equal(r.status,404);
  r=await worker.fetch(new Request("https://delivery.agentscouthq.com/download/constructor"),env);
  assert.equal(r.status,404);
  for (const bad of ["", "123.5", " 123", "12a", "-5"]) {
    r=await worker.fetch(new Request(`https://delivery.agentscouthq.com/download/copywriter?exp=${encodeURIComponent(bad)}&sig=${"0".repeat(64)}`),env);
    assert.equal(r.status,401, `exp=${JSON.stringify(bad)}`);
  }});

test("no signing secret: needs_manual, no public fallback",async()=>{
  let order=null;
  const env={STRIPE_WEBHOOK_SECRET:"whsec_test",DELIVERY_WEBHOOK_URL:"https://example.invalid/deliver"};
  const orig=globalThis.fetch;
  globalThis.fetch=async(u,init)=>{order=JSON.parse(init.body);return new Response("ok");};
  try{
    const t=Math.floor(Date.now()/1000);
    const payload=JSON.stringify({id:"evt_nosecret",type:"checkout.session.completed",livemode:false,data:{object:{payment_status:"paid",client_reference_id:"accountant",customer_details:{email:"buyer@example.com"},amount_total:3500,currency:"usd"}}});
    const v1=await sign("whsec_test",t,payload);
    const r=await worker.fetch(new Request("https://delivery.agentscouthq.com/stripe-webhook",{method:"POST",headers:{"stripe-signature":`t=${t},v1=${v1}`},body:payload}),env);
    assert.equal(r.status,200); assert.equal(order.needs_manual,true); assert.deepEqual(order.zips,[]);
  } finally { globalThis.fetch=orig; }});
