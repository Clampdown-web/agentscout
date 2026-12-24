import {test} from "node:test"; import assert from "node:assert";
import worker, {zipsForReference, verifyStripeSignature} from "../src/index.js";
async function sign(secret, t, payload){
  const key=await crypto.subtle.importKey("raw",new TextEncoder().encode(secret),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
  const sig=await crypto.subtle.sign("HMAC",key,new TextEncoder().encode(`${t}.${payload}`));
  return [...new Uint8Array(sig)].map(b=>b.toString(16).padStart(2,"0")).join("");
}
test("role lookup incl graphic-designer",()=>{assert.deepEqual(zipsForReference("graphic-designer"),["https://agentscouthq.com/bot-packages/25-agent-packs/zips/graphic-designer.zip"]);});
test("5-pack joined slugs, all25, flagship, bundle, unknown",()=>{
  assert.equal(zipsForReference("accountant_copywriter_lead-gen_recruiter_translator").length,5);
  assert.equal(zipsForReference("all25").length,25);
  assert.match(zipsForReference("seo-aeo")[0],/seo-aeo-auditor/);
  assert.match(zipsForReference("bundle-4")[0],/4-bot-team/);
  assert.equal(zipsForReference("nope"),null); assert.equal(zipsForReference(""),null);});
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
