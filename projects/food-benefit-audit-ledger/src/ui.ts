export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Food-is-medicine benefit authorizations: audit ledger</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f6f7f4;color:#1d2a22}
header{background:#1f4d3a;color:#fff;padding:18px 24px}header h1{margin:0 0 4px;font-size:20px}header p{margin:0;opacity:.9;max-width:900px}
main{display:grid;grid-template-columns:minmax(300px,420px) 1fr;gap:16px;padding:16px 24px}
@media(max-width:900px){main{grid-template-columns:1fr}}
section{background:#fff;border:1px solid #d9ded6;border-radius:8px;padding:14px}
h2{font-size:15px;margin:0 0 8px}ol{padding-left:18px;margin:0}li{margin-bottom:10px}
button{background:#1f4d3a;color:#fff;border:0;border-radius:5px;padding:6px 10px;cursor:pointer;margin:4px 4px 0 0}
button.warn{background:#a33}button.alt{background:#566}
.msg{background:#eef4ee;border-left:4px solid #1f4d3a;padding:6px 10px;margin:8px 0;font-size:13px;min-height:18px}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{border-bottom:1px solid #e3e6df;padding:4px 6px;text-align:left;vertical-align:top}
code{background:#eef0ea;padding:0 3px;border-radius:3px;font-size:12px}
.ok{color:#14733f;font-weight:600}.bad{color:#b02020;font-weight:600}
</style></head><body>
<header><h1>Food-is-medicine benefit authorizations: audit ledger</h1>
<p>A dietitian requests medically tailored meals for a member. The system approves within plan limits, hands the order to a meal vendor over an at-least-once queue, records every step in a hash-chained ledger, and can show an auditor exactly what happened without storing the member's name.</p></header>
<main>
<div>
<section><h2>Guided path (about 3 minutes)</h2><ol>
<li><b>Request.</b> Same idempotency key is sent twice, so a double-click cannot create two authorizations.<br>
<button id="b1">Request 21 meals</button><button id="b1b" class="alt">Send the same request again</button></li>
<li><b>Hand off to the vendor.</b> The approval put an order message on the queue.<br><button id="b2">Process one message</button></li>
<li><b>Vendor reports a delivery twice.</b> The retry carries the same shipment id.<br><button id="b3">Vendor: 7 meals delivered</button><button id="b3b" class="alt">Vendor retries same shipment</button><button id="b3c">Process queue</button></li>
<li><b>Worker crashes after applying.</b> The message comes back after the visibility timeout and is acknowledged without a second ledger entry.<br><button id="b4" class="warn">Process, then crash before ack</button><button id="b4b" class="alt">Advance 31 s</button><button id="b4c">Process again</button></li>
<li><b>Tamper.</b> Someone edits an approved quantity after the fact.<br><button id="b5" class="warn">Edit event #2</button></li>
<li><b>Audit.</b> <button id="b6">Open audit packet</button></li>
</ol><div class="msg" id="msg">Press the first button.</div><button id="reset" class="alt">Reset demo</button></section>
<section style="margin-top:16px"><h2>Reconciliation</h2><div id="rec"></div><div id="queue"></div></section>
</div>
<div>
<section><h2>Ledger <span id="chain"></span></h2><div id="ledger"></div></section>
<section style="margin-top:16px"><h2>Audit packet</h2><pre id="packet" style="white-space:pre-wrap;font-size:12px;margin:0">Nothing opened yet.</pre></section>
</div></main>
<script>
const $=id=>document.getElementById(id);
let key="req-"+Math.random().toString(36).slice(2,8);
const say=t=>{$("msg").textContent=t};
async function api(path,method,b,h){const r=await fetch(path,{method,headers:{"content-type":"application/json",...(h||{})},body:b?JSON.stringify(b):undefined});return r.json()}
const req=()=>api("/api/authorizations","POST",{memberName:"Dana Reyes",plan:"medicaid-mco",condition:"type 2 diabetes",meals:21},{"Idempotency-Key":key});
$("b1").onclick=async()=>{key="req-"+Math.random().toString(36).slice(2,8);const r=await req();say(r.ok?"Created "+r.auth.id+" for member token "+r.auth.memberToken+", approved "+r.auth.mealsApproved+" meals.":r.error);load()};
$("b1b").onclick=async()=>{const r=await req();say(r.ok?(r.replayed?"Replayed: "+r.auth.id+" returned, no second authorization created.":"Created "+r.auth.id):r.error);load()};
$("b2").onclick=async()=>{const r=await api("/api/queue/process","POST",{});say(r.detail);load()};
const ship=()=>api("/api/vendor/deliveries","POST",{authId:"AUTH-0001",meals:7,shipmentId:"ship-1001"});
$("b3").onclick=async()=>{const r=await ship();say(r.queued?"Delivery message queued.":"Delivery message queued.");load()};
$("b3b").onclick=async()=>{const r=await ship();say(r.queued?"Queued again.":"Same shipment id: the queue dropped the duplicate.");load()};
$("b3c").onclick=async()=>{const r=await api("/api/queue/process","POST",{});say(r.detail);load()};
$("b4").onclick=async()=>{await api("/api/vendor/deliveries","POST",{authId:"AUTH-0001",meals:7,shipmentId:"ship-1002"});const r=await api("/api/queue/process","POST",{crash:true});say(r.detail);load()};
$("b4b").onclick=async()=>{await api("/api/queue/advance","POST",{});say("Clock advanced 31 seconds.");load()};
$("b4c").onclick=async()=>{const r=await api("/api/queue/process","POST",{});say(r.detail);load()};
$("b5").onclick=async()=>{const r=await api("/api/ledger/tamper","POST",{index:1});say(r.error||"Edited "+r.changed+" ("+r.field+" set to 999). Look at the chain status.");load()};
$("b6").onclick=async()=>{const r=await api("/api/authorizations/AUTH-0001/audit-packet","GET");$("packet").textContent=JSON.stringify(r,null,1);say(r.error||"Packet shows chain status "+(r.chain.ok?"intact":"BROKEN at event "+r.chain.brokenAtSeq)+".")};
$("reset").onclick=async()=>{await api("/api/reset","POST",{});key="req-"+Math.random().toString(36).slice(2,8);$("packet").textContent="Nothing opened yet.";say("Reset.");load()};
const esc=s=>String(s).replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
async function load(){const s=await api("/api/state","GET");
$("chain").innerHTML=s.chain.ok?'<span class="ok">chain intact ('+s.chain.checked+' events)</span>':'<span class="bad">chain BROKEN at event '+s.chain.brokenAtSeq+': '+esc(s.chain.reason)+'</span>';
$("ledger").innerHTML=s.events.length?'<table><tr><th>#</th><th>auth</th><th>event</th><th>actor</th><th>data</th><th>hash</th></tr>'+s.events.map(e=>'<tr><td>'+e.seq+'</td><td>'+e.authId+'</td><td>'+e.type+'</td><td>'+esc(e.actor)+'</td><td><code>'+esc(JSON.stringify(e.data))+'</code></td><td><code>'+e.hash.slice(0,10)+'</code></td></tr>').join("")+'</table>':"Empty.";
$("rec").innerHTML=s.reconciliation.length?'<table><tr><th>auth</th><th>approved</th><th>delivered</th><th>finding</th></tr>'+s.reconciliation.map(r=>'<tr><td>'+r.authId+'</td><td>'+r.approved+'</td><td>'+r.delivered+'</td><td>'+esc(r.finding)+'</td></tr>').join("")+'</table>':"No authorizations yet.";
$("queue").textContent="Queue: "+s.queue.waiting+" waiting, "+s.queue.dlq+" dead-lettered."}
load();
</script></body></html>`;
