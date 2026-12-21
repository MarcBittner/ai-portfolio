export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Customer signal problem finder</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:920px;margin:0 auto;padding:20px;color:#1b2430;background:#f6f8fa}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px}
.lead{color:#445;margin:0 0 16px}
.card{background:#fff;border:1px solid #d8dee4;border-radius:8px;padding:12px 14px;margin:10px 0}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.tag{font-size:12px;padding:1px 8px;border-radius:10px;background:#e8eef7}
.warn{background:#fdecc8}.ok{background:#d6f0dc}.bad{background:#f7d4d4}
button{font:inherit;padding:5px 12px;border:1px solid #2b5fb3;background:#2b5fb3;color:#fff;border-radius:6px;cursor:pointer}
button.alt{background:#fff;color:#2b5fb3}
ul{margin:6px 0 6px 18px;padding:0}
.muted{color:#556}
</style></head><body>
<h1>Customer signal problem finder</h1>
<p class="lead">40 sample customer-success accounts. Nobody has filed a ticket about most of what is below. Step 1 reads usage for the problems worth solving, step 2 tests a product request against that evidence, step 3 ships the smallest change to three accounts and decides from the result.</p>
<h2>1. Problems worth solving, ranked</h2>
<div id="problems" class="muted">Loading...</div>
<h2>2. A product request comes in: does the evidence agree?</h2>
<div id="requests" class="muted">Loading...</div>
<div id="verdict"></div>
<h2>3. Ship small, then decide</h2>
<p class="muted">Press <b>Pilot on 3 accounts</b> under a problem above. The result states whether to ship wider, iterate or stop.</p>
<div id="pilots"></div>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function load(){
  const d=await (await fetch('/api/problems')).json();
  $('problems').innerHTML=d.problems.map((p,i)=>'<div class="card"><div class="row"><b>#'+(i+1)+' '+esc(p.title)+'</b>'
   +'<span class="tag">'+p.accounts.length+' accounts</span><span class="tag">$'+Math.round(p.arrAtRisk/1000)+'k ARR</span>'
   +'<span class="tag warn">'+p.ticketsFiled+' tickets filed</span></div>'
   +'<div class="muted">What a CSM would say: "'+esc(p.userSays)+'"</div><ul>'+p.evidence.map(e=>'<li>'+esc(e)+'</li>').join('')+'</ul>'
   +'<div>Smallest thing to ship ('+p.effortDays+' days): '+esc(p.smallestShip)+'</div>'
   +'<div class="muted">Stop if: '+esc(p.killIf)+'</div>'
   +'<div style="margin-top:8px"><button data-pilot="'+p.id+'">Pilot on 3 accounts</button></div></div>').join('');
  document.querySelectorAll('[data-pilot]').forEach(b=>b.onclick=()=>pilot(b.dataset.pilot));
  const r=await (await fetch('/api/requests')).json();
  $('requests').innerHTML=r.map(x=>'<div class="card row"><span><b>'+esc(x.by)+':</b> '+esc(x.text)+'</span><button class="alt" data-req="'+x.id+'">Check against the data</button></div>').join('');
  document.querySelectorAll('[data-req]').forEach(b=>b.onclick=()=>review(b.dataset.req));
}
async function review(id){
  const v=await (await fetch('/api/requests/'+id)).json();
  const cls=v.stance==='push back'?'bad':v.stance==='support'?'ok':'warn';
  $('verdict').innerHTML='<div class="card"><span class="tag '+cls+'" id="stance">'+esc(v.stance)+'</span> <b>'+esc(v.request.text)+'</b><ul>'
   +v.reasons.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul><div><b>Instead:</b> '+esc(v.counter)+'</div></div>';
}
async function pilot(id){
  const r=await (await fetch('/api/pilot/'+id,{method:'POST'})).json();
  const cls=r.decision==='ship wider'?'ok':r.decision==='iterate'?'warn':'bad';
  const el=document.createElement('div');el.className='card';
  el.innerHTML='<b>'+id+'</b>: '+esc(r.metric)+' went from '+r.before+' to '+r.after+' on '+r.accounts.join(', ')
   +'. Confidence '+r.confidenceBefore+' to '+r.confidenceAfter+'. <span class="tag '+cls+'">'+esc(r.decision)+'</span><div class="muted">'+esc(r.why)+'</div>';
  $('pilots').prepend(el);
}
load();
</script></body></html>`;
