<?php
declare(strict_types=1);

namespace Mpi;

final class Page
{
    public static function html(): string
    {
        return <<<'HTML'
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inspection approval call desk</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#1b2430}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:22px 0 8px}.sub{color:#58667a;margin:0 0 16px}
.card{border:1px solid #d8dee8;border-radius:8px;padding:12px 14px;margin:8px 0;background:#fff}
button{font:inherit;padding:6px 12px;border:1px solid #2b5cd6;background:#2b5cd6;color:#fff;border-radius:6px;cursor:pointer}
button.alt{background:#fff;color:#2b5cd6}select,input[type=text]{font:inherit;padding:5px;border:1px solid #b9c3d3;border-radius:6px}
.agent{background:#eef3ff}.customer{background:#f4f4f4}.turn{padding:8px 10px;border-radius:8px;margin:6px 0}
.who{font-size:12px;color:#58667a;text-transform:uppercase}.ms{float:right;font-size:12px;color:#58667a}.bad{color:#b3261e;font-weight:600}.ok{color:#1b7a3d;font-weight:600}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:4px 8px;border-bottom:1px solid #e6eaf0;font-size:14px}
.chips button{margin:2px 4px 2px 0;font-size:13px}code{background:#f0f2f6;padding:1px 4px;border-radius:4px}
</style></head><body>
<h1>Inspection approval call desk</h1>
<p class="sub">A finished vehicle inspection triggers a call that walks the customer through the findings and collects approvals, so no advisor has to make it. This desk runs that flow on sample repair orders: the call script, how each reply is understood, the write-back to the dealership system, and the numbers you would watch in production. Replies are typed here; no phone line or model is called.</p>

<div class="card"><b>1. Pick a repair order</b> <select id="ro"></select>
<label style="margin-left:12px"><input type="checkbox" id="flaky"> dealership API fails the first write</label>
<label style="margin-left:12px"><input type="checkbox" id="night"> customer is at 2 a.m. local</label>
<div id="items"></div></div>

<div class="card"><b>2. What the customer says</b> (one line per reply; presets add a line)
<div class="chips" id="chips"></div>
<textarea id="replies" rows="4" style="width:100%;font:inherit;margin-top:6px"></textarea>
<p><button onclick="run()">Place the call</button> <button class="alt" onclick="document.getElementById('replies').value=''">Clear</button></p></div>

<h2>Call</h2><div id="call" class="card">No call yet.</div>
<h2>Production view</h2><div id="metrics" class="card">No calls recorded yet.</div>

<script>
const $=id=>document.getElementById(id);let DATA;
const money=n=>'$'+Number(n).toFixed(2);
async function init(){DATA=await (await fetch('/api/inspections')).json();
 $('ro').innerHTML=Object.entries(DATA.inspections).map(([k,v])=>`<option value="${k}">${k}: ${v.customer}, ${v.vehicle}</option>`).join('');
 $('ro').onchange=pick;pick();metrics();}
function pick(){const ro=DATA.inspections[$('ro').value];
 $('items').innerHTML='<table><tr><th>Finding</th><th>Severity</th><th>Price</th></tr>'+ro.items.map(i=>`<tr><td>${i.name}</td><td>${i.severity}</td><td>${money(i.price)}</td></tr>`).join('')+'</table>';
 $('chips').innerHTML=DATA.presets[$('ro').value].map(t=>`<button class="alt" data-t="${t.replace(/"/g,'&quot;')}">${t}</button>`).join('');
 document.querySelectorAll('#chips button').forEach(b=>b.onclick=()=>{const r=$('replies');r.value=(r.value?r.value+'\n':'')+b.dataset.t});
 $('replies').value=DATA.presets[$('ro').value][0];}
async function run(){
 const replies=$('replies').value.split('\n').map(s=>s.trim()).filter(Boolean);
 const body={ro_id:$('ro').value,replies,flaky_dms:$('flaky').checked};if($('night').checked)body.utc_hour=(2-DATA.inspections[$('ro').value].tz_offset+24)%24;
 const r=await fetch('/api/calls',{method:'POST',body:JSON.stringify(body)});const d=await r.json();
 if(d.error){$('call').innerHTML='<span class="bad">'+d.error+'</span>';return}
 let h=`<p><b>Outcome:</b> <span id="outcome">${d.outcome}</span> · approved ${d.approved.length} (${money(d.approved_total)}) · declined ${d.declined.length}</p>`;
 if(d.note)h+=`<p>${d.note}</p>`;
 h+=d.turns.map(t=>`<div class="turn ${t.who}"><span class="who">${t.who}${t.intent?' · understood as '+t.intent:''}</span>${t.ms?`<span class="ms">${t.ms} ms</span>`:''}<br>${t.text}</div>`).join('');
 h+=`<p>Slowest turn <span class="${d.over_budget?'bad':'ok'}">${d.max_turn_ms} ms</span> against a ${d.turn_budget_ms} ms budget (simulated).</p>`;
 h+=`<p><b>Write-back to the dealership system:</b> <span id="dms">${d.dms.status}</span>`+(d.dms.idempotency_key?` · key <code>${d.dms.idempotency_key}</code>`:'')+'<br>'+d.dms.attempts.map(a=>`attempt ${a.n}: HTTP ${a.http}`+(a.wait_ms?` after ${a.wait_ms} ms`:'')).join(' → ')+'</p>';
 h+='<p><button class="alt" onclick="run()">Place the same call again</button> A repeat is not applied twice: the key is the same.</p>';
 $('call').innerHTML=h;metrics();}
async function metrics(){const m=await (await fetch('/api/metrics')).json();if(!m.calls)return;
 $('metrics').innerHTML=`<p><b>${m.calls}</b> calls · slowest-turn p50 ${m.turn_latency_p50_ms} ms · p95 ${m.turn_latency_p95_ms} ms · over budget: ${m.over_latency_budget}</p>
 <table><tr><th>Outcome</th><th>Calls</th><th>Approved</th></tr>${m.by_outcome.map(o=>`<tr><td>${o.outcome}</td><td>${o.calls}</td><td>${money(o.approved_total)}</td></tr>`).join('')}</table>`;}
init();
</script></body></html>
HTML;
    }
}
