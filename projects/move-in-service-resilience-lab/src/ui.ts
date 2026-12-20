export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Move-in service resilience lab</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#1b1f24}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:22px 0 8px}
.sub{color:#555;margin:0 0 16px}
.steps{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
button{font:inherit;padding:8px 12px;border:1px solid #2b5fd9;background:#fff;color:#2b5fd9;border-radius:6px;cursor:pointer}
button.primary{background:#2b5fd9;color:#fff}button:disabled{opacity:.5;cursor:wait}
label{margin-right:14px;white-space:nowrap}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #d6dae0;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f3f5f8}.ok{color:#0a7a2f;font-weight:600}.bad{color:#b3261e;font-weight:600}
.kpi{display:flex;flex-wrap:wrap;gap:10px}.kpi div{border:1px solid #d6dae0;border-radius:6px;padding:8px 12px;min-width:120px}
.kpi b{display:block;font-size:20px}
.bar{height:14px;background:#2b5fd9;display:inline-block;vertical-align:middle}
.note{background:#f3f5f8;border-radius:6px;padding:8px 12px;margin:10px 0}
</style></head><body>
<h1>Move-in service resilience lab</h1>
<p class="sub">A resident moves in. The backend must set up power, internet, renters insurance, air filters and pest control with five different partners. Run a burst of move-ins, break a partner, and see which architecture decisions hold under measured load.</p>

<h2>Try this (3 minutes)</h2>
<div class="steps">
<button class="primary" data-s="normal">1. Normal day: 200 move-ins</button>
<button data-s="outage">2. Insurance partner down</button>
<button data-s="nobreaker">3. Same outage, circuit breaker off</button>
<button data-s="lost">4. Lost replies, idempotency off</button>
</div>
<div class="note" id="what">Step 1 sends 200 move-ins at once with every partner healthy. Four architecture decisions are then checked against the numbers.</div>

<h2>Settings</h2>
<div>
<label>Move-ins <input id="count" type="number" min="1" max="400" value="200" style="width:70px"></label>
<label>Down partner <select id="outage"><option value="none">none</option><option>power</option><option>internet</option><option>insurance</option><option>filters</option><option>pest</option></select></label>
<label><input id="breaker" type="checkbox" checked> circuit breaker</label>
<label><input id="idem" type="checkbox" checked> idempotency keys</label>
<label><input id="lost" type="checkbox"> lost replies from power partner</label>
<button id="run">Run with these settings</button>
</div>

<div id="out" hidden>
<h2>Result</h2>
<div class="kpi" id="kpi"></div>
<h2>Move-in time distribution (ms)</h2>
<div id="hist"></div>
<h2>Architecture decisions checked against this run</h2>
<table id="adr"><thead><tr><th>Decision</th><th>Requirement</th><th>Target</th><th>Measured</th><th>Result</th></tr></thead><tbody></tbody></table>
<h2>Partners</h2>
<table id="partners"><thead><tr><th>Partner</th><th>Calls</th><th>Failures</th><th>Breaker</th></tr></thead><tbody></tbody></table>
</div>
<p id="err" class="bad"></p>

<script>
const S={
 normal:{c:{count:200,outage:"none",breaker:true,idempotency:true,lostReply:false},t:"Every partner healthy. Expect all four decisions met."},
 outage:{c:{count:200,outage:"insurance",breaker:true,idempotency:true,lostReply:false},t:"The insurance partner hangs. The breaker opens after fifteen straight failures, insurance tasks are queued for later and the other four tasks per move-in finish."},
 nobreaker:{c:{count:200,outage:"insurance",breaker:false,idempotency:true,lostReply:false},t:"Same outage without the breaker. Every move-in waits out three timeouts and p95 breaks the target: decision 2 fails."},
 lost:{c:{count:200,outage:"none",breaker:true,idempotency:false,lostReply:true},t:"The power partner commits but its reply is lost, so the retry charges again. Without idempotency keys decision 1 fails; tick the box and run again to see it hold."}
};
const $=id=>document.getElementById(id);
function apply(c){$("count").value=c.count;$("outage").value=c.outage;$("breaker").checked=c.breaker;$("idem").checked=c.idempotency;$("lost").checked=c.lostReply}
function cfg(){return{count:+$("count").value,outage:$("outage").value,breaker:$("breaker").checked,idempotency:$("idem").checked,lostReply:$("lost").checked}}
async function run(){
 const b=document.querySelectorAll("button");b.forEach(x=>x.disabled=true);$("err").textContent="";
 try{
  const r=await fetch("/api/run",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(cfg())});
  const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);show(j);
 }catch(e){$("err").textContent="Run failed: "+e.message}
 b.forEach(x=>x.disabled=false);
}
function show({report:r,adrs}){
 $("out").hidden=false;
 const k=(l,v)=>"<div>"+l+"<b>"+v+"</b></div>";
 $("kpi").innerHTML=k("Move-ins",r.moveIns)+k("Fully set up",r.completed)+k("Partly set up",r.partial)+k("p50 ms",r.p50)+k("p95 ms",r.p95)+k("p99 ms",r.p99)+k("Partner calls",r.partnerCalls)+k("Duplicate charges",r.duplicateCharges)+k("Breaker trips",r.breakerTrips)+k("Calls skipped",r.shortCircuited)+k("Run time ms",r.wallMs);
 const max=Math.max(1,...r.histogram.map(h=>h.count));
 $("hist").innerHTML=r.histogram.map((h,i)=>{const lo=i?(r.histogram[i-1].upTo):0;const label=h.upTo===null?"over "+lo:lo+" to "+h.upTo;return "<div><code style='display:inline-block;width:110px'>"+label+"</code><span class='bar' style='width:"+Math.round(h.count/max*360)+"px'></span> "+h.count+"</div>"}).join("");
 $("adr").tBodies[0].innerHTML=adrs.map(a=>"<tr><td><b>"+a.id+"</b> "+a.title+"<br><small>"+a.decision+"</small></td><td>"+a.nfr+"</td><td>"+a.target+"</td><td>"+a.measured+"</td><td class='"+(a.met?"ok":"bad")+"'>"+(a.met?"Met":"Not met")+(a.met?"":"<br><small>"+a.causedBy+"</small>")+"</td></tr>").join("");
 $("partners").tBodies[0].innerHTML=r.perPartner.map(p=>"<tr><td>"+p.task+"</td><td>"+p.calls+"</td><td>"+p.failures+"</td><td>"+p.breaker+"</td></tr>").join("");
}
document.querySelectorAll("[data-s]").forEach(b=>b.onclick=()=>{const s=S[b.dataset.s];apply(s.c);$("what").textContent=s.t;run()});
$("run").onclick=run;
</script></body></html>`;
