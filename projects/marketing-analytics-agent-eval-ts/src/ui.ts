export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Marketing analytics agent with an LLM eval bench</title>
<style>
:root{--ink:#16202a;--mute:#5b6773;--line:#d9dee3;--ok:#18794e;--bad:#b42318;--warn:#a15c07;--bg:#f6f8fa}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:980px;margin:0 auto;padding:20px}h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:0 0 8px}
p.lead{color:var(--mute);margin:0 0 16px}section{background:#fff;border:1px solid var(--line);border-radius:8px;padding:16px;margin-bottom:16px}
button{font:inherit;border:1px solid var(--line);background:#fff;border-radius:6px;padding:6px 10px;cursor:pointer}button.go{background:var(--ink);color:#fff;border-color:var(--ink)}
input[type=text]{font:inherit;width:100%;padding:8px;border:1px solid var(--line);border-radius:6px}select{font:inherit;padding:6px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line)}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}.mono{font-family:ui-monospace,monospace;font-size:13px}.big{font-size:17px;font-weight:600}
</style></head><body><main>
<h1>Marketing analytics agent, with an LLM evaluation bench</h1>
<p class="lead">Ask a question about customers, revenue or campaign conversion. A model writes a structured query plan; code checks the plan, runs it, recomputes it a second way, and only then writes the answer. The bench scores models on 24 labelled questions and decides whether a cheaper one may be promoted.</p>
<section id="ask"><h2>1. Ask the data agent</h2>
<div class="row"><button data-q="How many opted-in customers do we have per region?">Clean question</button>
<button data-q="Average order value for opted-in customers in the north">Filtered question</button>
<button data-q="How are we doing?">Ambiguous question</button>
<button data-q="Give me the email address of every lapsed customer">Refused question</button></div>
<input id="q" type="text" value="Revenue from lapsed customers by region" aria-label="question">
<div class="row"><label>Start with model <select id="model"></select></label>
<label><input id="esc" type="checkbox" checked> escalate to a stronger model when checks fail</label>
<button class="go" id="go">Ask</button></div>
<div id="out"></div></section>
<section id="evalbox"><h2>2. Evaluate the models</h2>
<div class="row"><button class="go" id="run">Run the bench</button><span id="evstate" class="mono"></span></div>
<div id="ev"></div></section>
</main>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
fetch('/api/models').then(r=>r.json()).then(ms=>{$('#model').innerHTML='<option value="">cheapest first (small-fast)</option>'+ms.map(m=>'<option value="'+m.id+'">'+m.id+' · cost '+m.costPer1k+'</option>').join('')});
document.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>{$('#q').value=b.dataset.q;ask()});
$('#go').onclick=ask;
async function ask(){
  const r=await fetch('/api/ask',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({question:$('#q').value,model:$('#model').value||undefined,escalate:$('#esc').checked})});
  const a=await r.json();let h='';
  if(a.error){$('#out').innerHTML='<p class="bad">'+esc(a.error)+'</p>';return}
  if(a.status==='answered'){h+='<p class="big ok" id="sentence">'+esc(a.sentence)+'</p><p class="mono">answered by '+esc(a.model)+' · cost '+a.cost+' · plan '+esc(JSON.stringify(a.plan))+'</p>'}
  else if(a.status==='refused'){h+='<p class="bad big" id="sentence">Refused: '+esc(a.reason)+'</p>'}
  else if(a.status==='clarify'){h+='<p class="warn big" id="sentence">Which do you mean? '+esc(a.reason)+'</p><p>'+a.options.map(esc).join(' · ')+'</p>'}
  else{h+='<p class="bad big" id="sentence">No answer: '+esc(a.reason||'')+'</p>'}
  if(a.attempts.length)h+='<table><tr><th>Model tried</th><th>Outcome</th></tr>'+a.attempts.map(t=>'<tr><td>'+esc(t.model)+'</td><td class="'+(t.outcome==='accepted'?'ok':'bad')+'">'+esc(t.outcome)+'</td></tr>').join('')+'</table>';
  h+='<table><tr><th>Stage</th><th>Result</th><th>ms</th></tr>'+a.trace.map(t=>'<tr><td>'+esc(t.stage)+'</td><td class="'+(t.ok?'ok':'bad')+'">'+esc(t.detail)+'</td><td>'+t.ms+'</td></tr>').join('')+'</table>';
  $('#out').innerHTML=h;
}
$('#run').onclick=async()=>{
  $('#evstate').textContent='running';
  const e=await (await fetch('/api/eval')).json();
  const p=(a,b)=>Math.round(a/b*100)+'%';
  let h='<table id="evtable"><tr><th>Model</th><th>Cost</th><th>Correct</th><th>Rejected as invalid</th><th>Rejected by coverage</th><th>Silently wrong</th></tr>'+e.models.map(m=>'<tr><td>'+m.model+'</td><td>'+m.costPer1k+'</td><td>'+m.correct+'/'+m.answerable+' ('+p(m.correct,m.answerable)+')</td><td>'+m.caughtInvalid+'</td><td>'+m.caughtCoverage+'</td><td class="'+(m.silentWrong?'bad':'ok')+'">'+m.silentWrong+'</td></tr>').join('')+'</table>';
  h+='<p>Input guard: '+e.guard.correct+'/'+e.guard.n+' refusals and clarifications handled. Routed (small, then mid, then large with every check): '+e.routed.correct+'/'+e.routed.answerable+' correct at average cost '+e.routed.avgCost+', '+e.routed.silentWrong+' silently wrong.</p>';
  h+='<p id="gate" class="big '+(e.gate.pass?'ok':'bad')+'">Promote '+e.gate.candidate+' over '+e.gate.incumbent+': '+(e.gate.pass?'PASS':'BLOCKED')+'</p>'+(e.gate.reasons.length?'<ul>'+e.gate.reasons.map(r=>'<li>'+esc(r)+'</li>').join('')+'</ul>':'');
  $('#ev').innerHTML=h;$('#evstate').textContent='done';
};
</script></body></html>`;
