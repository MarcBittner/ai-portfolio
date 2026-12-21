export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shift dispatch fill-rate lab</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f5f6f8;color:#1b1f24}
main{max-width:980px;margin:0 auto;padding:20px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:0 0 8px}
.lead{color:#444;margin:0 0 16px}
.card{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:14px;margin-bottom:14px}
.row{display:flex;gap:14px;flex-wrap:wrap}.row>*{flex:1 1 220px}
label{display:block;font-size:13px;color:#444;margin-bottom:8px}
input[type=range]{width:100%}
button{font:inherit;padding:7px 12px;border-radius:6px;border:1px solid #2b5fd9;background:#2b5fd9;color:#fff;cursor:pointer;margin-right:6px}
button.alt{background:#fff;color:#2b5fd9}button:disabled{opacity:.45;cursor:not-allowed}
table{border-collapse:collapse;width:100%}td,th{padding:5px 8px;border-bottom:1px solid #eceff2;text-align:left;font-size:14px}
.pass{color:#0a7a3b}.fail{color:#b3261e}.muted{color:#667}
.bar{height:10px;background:#e3e7ec;border-radius:5px;overflow:hidden}.bar i{display:block;height:100%;background:#2b5fd9}
.bar.base i{background:#8892a0}
code{background:#eef0f3;padding:1px 4px;border-radius:3px}
</style></head><body><main>
<h1>Shift dispatch fill-rate lab</h1>
<p class="lead">A two-sided marketplace turns jobs into shifts and has to fill them with workers who say yes and then show up. Tune the dispatch algorithm on a simulated day, put the change through a technical review, and promote it to the live configuration only if the guardrails hold.</p>

<div class="card" id="tour"><h2>Try this (3 minutes)</h2>
<ol><li>Press <b>Run experiment</b> with the tuned defaults and compare the fill-rate bars to the nearest-6 broadcast.</li>
<li>Read the <b>Technical review</b>: each guardrail passes or fails on its own numbers.</li>
<li>Press <b>Promote to production</b>. Then set <i>Offer cap per worker</i> to 12, run again and try to promote: the review rejects it and the decision is logged.</li></ol></div>

<div class="card"><h2>1. Tune the dispatch algorithm</h2>
<div class="row">
<label>Workers offered per wave: <b id="v_waveSize">3</b><input id="waveSize" type="range" min="1" max="10" value="3"></label>
<label>Waves per shift: <b id="v_waves">3</b><input id="waves" type="range" min="1" max="5" value="3"></label>
<label>Reliability weight: <b id="v_reliabilityWeight">0.6</b><input id="reliabilityWeight" type="range" min="0" max="1" step="0.05" value="0.6"></label>
<label>Offer cap per worker per day: <b id="v_offerCap">4</b><input id="offerCap" type="range" min="1" max="12" value="4"></label>
<label>Market seed: <b id="v_seed">7</b><input id="seed" type="range" min="1" max="50" value="7"></label>
</div>
<button id="run">Run experiment</button><span class="muted"> 400 workers, 260 shifts, one day. Baseline: offer the 6 nearest qualified workers at once.</span></div>

<div class="card" id="result" hidden><h2>2. Result</h2>
<table id="metrics"></table></div>

<div class="card" id="reviewcard" hidden><h2>3. Technical review</h2><div id="review"></div>
<p><button id="promote">Promote to production</button><span id="promomsg" class="muted"></span></p></div>

<div class="card"><h2>4. Production configuration and decision log</h2><div id="prod"></div><table id="log"></table></div>

<div class="card muted">Every worker and shift here is synthetic. Behind this page: a Node.js service with document-style collections for experiments, decisions and production configs, in memory (rebuilt on restart). <code>GET /api/state</code>, <code>POST /api/experiments</code>, <code>POST /api/promote</code>.</div>
</main>
<script>
const $=id=>document.getElementById(id);
const IDS=["waveSize","waves","reliabilityWeight","offerCap","seed"];
IDS.forEach(i=>$(i).addEventListener("input",()=>$("v_"+i).textContent=$(i).value));
let last=null;
const pct=x=>(x*100).toFixed(1)+"%";
async function api(path,body){const r=await fetch(path,body?{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)}:{});return {status:r.status,data:await r.json()}}
function bar(x,cls){return '<div class="bar '+cls+'"><i style="width:'+Math.round(x*100)+'%"></i></div>'}
function cfgText(c){return c.waveSize+" per wave x "+c.waves+" waves, reliability weight "+c.reliabilityWeight+", cap "+c.offerCap+" offers/worker"}
async function refresh(){
  const {data}=await api("/api/state");
  $("prod").innerHTML='<p>Live: <b>'+cfgText(data.production.config)+'</b><br><span class="muted">set by '+data.production.by+(data.production.note?" ("+data.production.note+")":"")+'</span></p>';
  $("log").innerHTML='<tr><th>When</th><th>Experiment</th><th>Decision</th><th>Reason</th></tr>'+data.decisions.map(d=>'<tr><td>'+d.at.slice(11,19)+'</td><td>'+d.experiment+'</td><td class="'+(d.decision==="promoted"?"pass":"fail")+'">'+d.decision+'</td><td>'+(d.reason.join("; ")||"all guardrails passed")+'</td></tr>').join("");
}
$("run").onclick=async()=>{
  const body={};IDS.forEach(i=>body[i]=+$(i).value);
  $("run").disabled=true;
  const {data}=await api("/api/experiments",body);last=data;$("run").disabled=false;
  const b=data.baseline,r=data.result;
  const row=(n,x,y,f)=>'<tr><td>'+n+'</td><td>'+f(x)+'</td><td>'+f(y)+'</td></tr>';
  $("metrics").innerHTML='<tr><th>Metric</th><th>Baseline</th><th>This experiment</th></tr>'+
   '<tr><td>Fill rate (shift covered by a worker who shows)</td><td>'+pct(b.fillRate)+bar(b.fillRate,"base")+'</td><td>'+pct(r.fillRate)+bar(r.fillRate,"")+'</td></tr>'+
   row("No-show rate of accepted shifts",b.noShowRate,r.noShowRate,pct)+
   row("Offers sent per covered shift",b.offersPerCovered,r.offersPerCovered,x=>x.toFixed(2))+
   row("Most offers to one worker",b.maxOffersPerWorker,r.maxOffersPerWorker,x=>x)+
   '<tr><td>Average fill rate over 8 other markets</td><td>'+pct(data.sweep.baseline)+'</td><td>'+pct(data.sweep.candidate)+'</td></tr>';
  $("result").hidden=false;
  $("review").innerHTML='<table>'+data.review.checks.map(c=>'<tr><td class="'+(c.pass?"pass":"fail")+'">'+(c.pass?"PASS":"FAIL")+'</td><td>'+c.text+'</td></tr>').join("")+'</table><p><b>'+(data.review.ready?"Ready to ship.":"Not ready: fix the failing guardrails.")+'</b></p>';
  $("reviewcard").hidden=false;$("promomsg").textContent="";
};
$("promote").onclick=async()=>{
  if(!last)return;
  const {status,data}=await api("/api/promote",{id:last._id});
  $("promomsg").textContent=status===200?" Promoted: this configuration is now live.":" Rejected by review: "+data.failed.join("; ");
  refresh();
};
refresh();
</script></body></html>`;
