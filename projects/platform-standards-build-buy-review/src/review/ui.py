PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Platform architecture review</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:0 auto;padding:20px;color:#1b1f24}
h1{margin-bottom:0}.sub{color:#555;margin-top:4px}
.card{border:1px solid #d0d7de;border-radius:8px;padding:14px;margin:14px 0}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #eee;padding:5px 8px;text-align:left}
input[type=number]{width:70px}button,select{font:inherit;padding:6px 12px}
.win{background:#e6f4ea}.step{font-weight:600}pre{background:#f6f8fa;padding:12px;overflow:auto;white-space:pre-wrap}
</style></head><body>
<h1>Platform architecture review</h1>
<p class="sub">Three jobs for a platform architect across several product lines: (A) decide build versus buy with the cost of reversing it in view, (B) gate an AI model before it reaches production, (C) find the engineering-standards gaps worth fixing once as a shared capability. Work top to bottom, about three minutes.</p>
<h2>A. Architecture and build-versus-buy decision</h2>
<div class="card"><span class="step">1. Pick a decision</span>
<select id="sc"></select> <button id="load">Load</button>
<p id="ctx"></p></div>
<div class="card"><span class="step">2. Weigh the horizon</span>
<label>Weight on long-term fit: <input id="hw" type="range" min="0" max="1" step="0.1" value="0.5"> <span id="hwv">0.5</span></label>
<table id="opts"></table></div>
<div class="card"><span class="step">3. Capacity and reliability</span>
<table><tr><td>Peak requests / s <input id="rps" type="number" value="40"></td><td>Tokens / request <input id="tpr" type="number" value="900"></td>
<td>Tokens / s per replica <input id="tps" type="number" value="2500"></td></tr>
<tr><td>Replica availability <input id="ra" type="number" step="0.001" value="0.99"></td><td>SLO <input id="slo" type="number" step="0.0001" value="0.999"></td>
<td>Growth / quarter <input id="gr" type="number" step="0.1" value="0.5"></td></tr></table></div>
<button id="go">Evaluate and write the decision record</button>
<div id="out"></div>
<h2>B. AI model lifecycle gate</h2>
<div class="card" id="lc"><span class="step">Pick a model release</span> <select id="ms"></select>
<table id="gt"></table><label>Eval score <input id="es" type="number" step="0.01" min="0" max="1" value="0.9"></label> <label>threshold <input id="et" type="number" step="0.01" min="0" max="1" value="0.85"></label>
<button id="lcgo">Run the gate</button><div id="lcout"></div></div>
<h2>C. Engineering standards across product lines</h2>
<div class="card" id="st"><table id="sv"></table><button id="stgo">Check conformance</button><div id="stout"></div></div>
<script>
let SM={};
async function init2(){SM=await (await fetch('/api/samples')).json();
 $('ms').innerHTML=Object.entries(SM.models).map(([k,v])=>`<option value="${k}">${v.model}</option>`).join('');$('ms').onchange=loadm;loadm();
 $('sv').innerHTML='<tr><th>Service</th><th>Product line</th>'+SM.standards.map(x=>`<th title="${x.text}">${x.id}</th>`).join('')+'</tr>'+
  Object.entries(SM.services).map(([n,v])=>`<tr data-n="${n}" data-p="${v.product_line}"><td>${n}</td><td>${v.product_line}</td>`+SM.standards.map(x=>`<td><input type="checkbox" data-s="${x.id}" ${v.checks.includes(x.id)?'checked':''}></td>`).join('')+'</tr>').join('');}
function loadm(){const m=SM.models[$('ms').value];$('es').value=m.eval_score;$('et').value=m.eval_threshold;
 $('gt').innerHTML=SM.gates.map(g=>`<tr><td><input type="checkbox" data-g="${g.id}" ${m.checks[g.id]?'checked':''}></td><td>${g.text}</td></tr>`).join('');}
$('lcgo').onclick=async()=>{const m=SM.models[$('ms').value];const checks={};document.querySelectorAll('[data-g]').forEach(e=>checks[e.dataset.g]=e.checked);
 const j=await (await fetch('/api/lifecycle',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({model:m.model,stage:m.stage,checks,eval_score:+$('es').value,eval_threshold:+$('et').value})})).json();
 $('lcout').innerHTML=`<p id="lcverdict"><span class="step">Verdict: ${j.verdict}.</span> ${j.reason}</p>`+'<table>'+j.gates.map(g=>`<tr class="${g.passed?'win':''}"><td>${g.passed?'pass':'FAIL'}${g.blocking?' (blocking)':''}</td><td>${g.text}</td></tr>`).join('')+'</table>';};
$('stgo').onclick=async()=>{const services=[...document.querySelectorAll('#sv tr[data-n]')].map(r=>({name:r.dataset.n,product_line:r.dataset.p,checks:[...r.querySelectorAll('[data-s]')].filter(e=>e.checked).map(e=>e.dataset.s)}));
 const j=await (await fetch('/api/standards',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({services})})).json();
 $('stout').innerHTML='<table><tr><th>Service</th><th>Product line</th><th>Conformance</th><th>Missing</th></tr>'+j.services.map(r=>`<tr><td>${r.name}</td><td>${r.product_line}</td><td>${r.score}</td><td>${r.missing.join(', ')||'none'}</td></tr>`).join('')+'</table><p><span class="step">By product line:</span> '+Object.entries(j.by_product_line).map(([k,v])=>`${k} ${v}%`).join(' | ')+'</p><ul id="advice">'+j.advice.map(a=>`<li>${a}</li>`).join('')+'</ul>';};
init2();
</script>
<script>
let SC={};const C=["speed","cost","scale","reliability","evolvability"];
const $=i=>document.getElementById(i);
async function init(){SC=await (await fetch('/api/scenarios')).json();
 $('sc').innerHTML=Object.entries(SC).map(([k,v])=>`<option value="${k}">${v.title}</option>`).join('');load();}
function load(){const s=SC[$('sc').value];$('ctx').textContent=s.context;
 $('opts').innerHTML='<tr><th>Option</th>'+C.map(c=>`<th>${c}</th>`).join('')+'<th>reversibility</th></tr>'+
 s.options.map((o,i)=>`<tr><td>${o.name}</td>`+C.map(c=>`<td><input type="number" min="1" max="5" data-i="${i}" data-c="${c}" value="${o.scores[c]}"></td>`).join('')+`<td><input type="number" min="1" max="5" data-i="${i}" data-c="rev" value="${o.reversibility}"></td></tr>`).join('');}
$('load').onclick=load;$('hw').oninput=e=>$('hwv').textContent=e.target.value;
$('go').onclick=async()=>{const s=SC[$('sc').value];
 const options=s.options.map((o,i)=>{const sc={};C.forEach(c=>sc[c]=+document.querySelector(`[data-i="${i}"][data-c="${c}"]`).value);
  return {name:o.name,scores:sc,reversibility:+document.querySelector(`[data-i="${i}"][data-c="rev"]`).value};});
 const body={decision:{title:s.title,context:s.context,options,horizon_weight:+$('hw').value},
  capacity:{peak_rps:+$('rps').value,tokens_per_request:+$('tpr').value,tokens_per_sec_per_replica:+$('tps').value,replica_availability:+$('ra').value,slo:+$('slo').value,growth_per_quarter:+$('gr').value}};
 const r=await fetch('/api/evaluate',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json();if(!r.ok){$('out').innerHTML='<div class="card">Input rejected: '+JSON.stringify(j.detail)+'</div>';return;}
 const R=j.result,K=j.capacity;
 $('out').innerHTML=`<div class="card" id="verdict"><span class="step">Recommendation:</span> <b>${R.recommended}</b><p>${R.reason}</p>
 <table><tr><th>Option</th><th>Speed now</th><th>Long-term fit</th><th>Blended</th><th>Reversibility</th></tr>`+
 R.rows.map(x=>`<tr class="${x.name===R.recommended?'win':''}"><td>${x.name}</td><td>${x.now}</td><td>${x.later}</td><td>${x.blended}</td><td>${x.reversibility}</td></tr>`).join('')+
 `</table><p>Revisit triggers:</p><ul>`+R.revisit.map(t=>`<li>${t}</li>`).join('')+`</ul></div>
 <div class="card" id="cap"><span class="step">Capacity:</span> ${K.replicas_for_load} replicas for ${K.load_tokens_per_sec} tokens/s at 70% target utilisation, plus ${K.spare_for_slo} spare to hold the ${(+$('slo').value*100).toFixed(2)}% target (${K.replicas_total} total, ${K.slo_met?'target met':'target NOT met'}). Error budget ${K.error_budget_minutes_per_month} min/month.
 <table><tr><th>Quarter</th><th>Tokens/s</th><th>Replicas needed</th></tr>`+K.horizon.map(h=>`<tr><td>+${h.quarter}</td><td>${h.tokens_per_sec}</td><td>${h.replicas_needed}</td></tr>`).join('')+`</table></div>
 <div class="card"><span class="step">Decision record</span><pre id="rec"></pre></div>`;$('rec').textContent=j.record;};
init();
</script></body></html>"""
