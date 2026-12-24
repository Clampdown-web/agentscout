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

import {zipsForSession} from "../src/index.js";
const sess=(ref,cents,extra={})=>({client_reference_id:ref,amount_total:cents,currency:"usd",...extra});
test("underpaid spoofed refs deliver nothing",()=>{
  assert.equal(zipsForSession(sess("all25",3500)),null);
  assert.equal(zipsForSession(sess("bundle-4",3500)),null);
  assert.equal(zipsForSession(sess("accountant_copywriter",7000)),null);
  assert.equal(zipsForSession(sess("accountant_accountant_accountant_accountant_accountant",11900)),null);
  assert.equal(zipsForSession(sess("graphic-designer",3500,{currency:"eur"})),null);});
test("all25 via payment_link with blank ref",()=>{
  assert.equal(zipsForSession(sess("",34900,{payment_link:"plink_1UVgv8KVzDFIUga83wEaqIPN"})).length,25);
  assert.equal(zipsForSession(sess("all25",34900,{payment_link:"plink_1UVgsdKVzDFIUga8BkjhzuB0"})),null);});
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
