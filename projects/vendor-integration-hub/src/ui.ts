export const PAGE = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vendor integration hub</title>
<style>
:root{--ink:#14213d;--mut:#5b6478;--line:#d9deea;--bg:#f6f8fc;--ok:#157a4a;--warn:#b26a00;--bad:#b3261e;--acc:#2447c5}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1080px;margin:0 auto;padding:24px 16px 60px}h1{font-size:24px;margin:0 0 4px}h2{font-size:16px;margin:0 0 8px}
p.lead{color:var(--mut);margin:0 0 18px;max-width:760px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:820px){.grid{grid-template-columns:1fr}}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px}
button,select{font:inherit;padding:6px 11px;border:1px solid var(--line);border-radius:7px;background:#fff;cursor:pointer}
button.p{background:var(--acc);color:#fff;border-color:var(--acc)}button:disabled{opacity:.5}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;border:1px solid var(--line)}
.ok{color:var(--ok);border-color:var(--ok)}.warn{color:var(--warn);border-color:var(--warn)}.bad{color:var(--bad);border-color:var(--bad)}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:top}
pre{background:#10192f;color:#d7e0f5;padding:10px;border-radius:8px;overflow:auto;font-size:12px;margin:6px 0;white-space:pre-wrap}
.bar{height:8px;background:#e6eaf3;border-radius:6px;overflow:hidden}.bar i{display:block;height:100%;background:var(--acc)}
.mut{color:var(--mut);font-size:13px}.ev{font:12px ui-monospace,monospace}
</style></head><body><main>
<h1>Vendor integration hub</h1>
<p class="lead">One versioned API in front of five outside identity and risk vendors (business registry, ID scan, sanctions, device fraud, bank data). The vendors are flaky on purpose. Break one, then watch the events retry with backoff, trip a breaker, land in the dead-letter queue and replay. Everything below is live.</p>

<div class="card" style="margin-bottom:14px"><h2>Try this, 3 minutes</h2>
<ol class="mut" style="margin:0;padding-left:20px"><li>Run a check on a clean business: five vendors answer through one contract.</li>
<li>Set <b>sanctions-screen</b> to <i>down</i>, run another check, and watch retries then a dead letter. Set it back to <i>ok</i> and press Replay.</li>
<li>Fire the 60-check burst: the bus refuses new work at its high watermark instead of falling over.</li>
<li>Hit the free key 8 times fast: 429s with Retry-After. The pro key does not trip.</li></ol></div>

<div class="grid">
<section class="card"><h2>1. Run a check (API v2)</h2>
<div class="row"><select id="subj">
<option value='{"name":"Acme Freight LLC","country":"US","type":"business"}'>Acme Freight LLC (clean business)</option>
<option value='{"name":"Northwind Holdings","country":"GB","type":"business"}'>Northwind Holdings (dissolved)</option>
<option value='{"name":"Viktor Petrov","country":"CY","type":"person"}'>Viktor Petrov (sanctions possible match)</option>
<option value='{"name":"Kestrel Imports","country":"US","type":"business"}'>Kestrel Imports (device fraud)</option>
<option value='{"name":"Poison Pill Ltd","country":"ZZ","type":"business"}'>Poison Pill Ltd (unsupported jurisdiction, permanent error)</option>
</select><button class="p" id="run">Run check</button><select id="ver"><option value="2">v2</option><option value="1">v1 (deprecated)</option></select></div>
<pre id="curl">POST /api/v2/checks</pre><div id="out" class="mut">No check yet.</div></section>

<section class="card"><h2>2. Vendors and circuit breakers</h2><div id="vendors"></div>
<div class="mut">A breaker opens after 5 retryable failures in a row, then lets one trial call through after 3 s. Each vendor is capped at 3 calls in flight.</div></section>

<section class="card"><h2>3. Backpressure and rate limits</h2>
<div class="row"><button id="burst">Fire 60-check burst</button><button id="free">Hit free key 8x</button><button id="pro">Hit pro key 8x</button></div>
<div id="bp" class="mut">Bus lag <span id="lagn">0</span> of <span id="hw">40</span></div><div class="bar"><i id="lagbar" style="width:0"></i></div>
<div id="rl" class="ev" style="margin-top:8px"></div></section>

<section class="card"><h2>4. Dead letters</h2><div id="dlq" class="mut">None.</div></section>

<section class="card" style="grid-column:1/-1"><h2>Recent checks</h2><div id="recent" class="mut"></div></section>
<section class="card" style="grid-column:1/-1"><h2>Event log (retries, dead letters, rejections)</h2><div id="events" class="ev"></div></section>
</div></main>
<script>
const $=id=>document.getElementById(id);
const H=k=>({authorization:'Bearer '+k,'content-type':'application/json'});
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
async function api(m,p,b,k='demo-key-pro',x={}){const r=await fetch(p,{method:m,headers:{...H(k),...x},body:b?JSON.stringify(b):undefined});let j={};try{j=await r.json()}catch{}return{status:r.status,json:j,retry:r.headers.get('retry-after')}}
let cur=null;
$('run').onclick=async()=>{const subject=JSON.parse($('subj').value),v=$('ver').value;
 $('curl').textContent='POST /api/v'+v+'/checks\\nAuthorization: Bearer demo-key-pro\\nIdempotency-Key: ui-'+Date.now()+'\\n\\n'+JSON.stringify({subject});
 const r=await api('POST','/api/v'+v+'/checks',{subject},'demo-key-pro',{'idempotency-key':'ui-'+Date.now()});
 if(r.status>=400){$('out').innerHTML='<span class="pill bad">'+r.status+'</span> '+esc(r.json.detail||'');return}cur={id:r.json.id,v}};
async function renderCheck(){if(!cur)return;const r=await api('GET','/api/v'+cur.v+'/checks/'+cur.id);const c=r.json;
 let h='<b>'+c.id+'</b> <span class="pill '+(c.status==='completed'?'ok':c.status==='processing'?'warn':'bad')+'">'+c.status+'</span> <span class="mut">contract '+(cur.v==='2'?'verification.v2':'verification.v1')+'</span><table><tr><th>kind</th><th>vendor</th><th>decision</th><th>score</th><th>'+(cur.v==='2'?'band / evidence':'reasons')+'</th></tr>';
 for(const[k,v]of Object.entries(c.results||{}))h+='<tr><td>'+k+'</td><td>'+v.vendor+'</td><td><span class="pill '+(v.decision==='pass'?'ok':v.decision==='review'?'warn':'bad')+'">'+v.decision+'</span></td><td>'+v.score+'</td><td>'+(cur.v==='2'?v.band+' · '+v.evidence.map(e=>e.field+'='+e.value).join(', '):esc(v.reasons.join('; ')))+'</td></tr>';
 for(const[k,v]of Object.entries(c.failed||{}))h+='<tr><td>'+k+'</td><td colspan=4><span class="pill bad">dead-lettered</span> '+esc(v)+'</td></tr>';$('out').innerHTML=h+'</table>'}
$('burst').onclick=async()=>{const r=await api('POST','/api/v1/demo/burst',{n:60});$('rl').textContent='burst: accepted '+r.json.accepted+', rejected with backpressure '+r.json.rejectedWithBackpressure}
async function hit(key){const out=[];for(let i=0;i<8;i++){const r=await api('GET','/api/v2/checks/none',undefined,key);out.push(r.status===429?'429 (retry-after '+r.retry+'s)':r.status)}$('rl').textContent=key+': '+out.join(', ')}
$('free').onclick=()=>hit('demo-key-free');$('pro').onclick=()=>hit('demo-key-pro');
async function setMode(id,mode){await api('PUT','/api/v1/vendors/'+id+'/mode',{mode,failRate:0.6})}
async function replay(id){await api('POST','/api/v1/dead-letters/'+id+'/replay',{})}
window.setMode=setMode;window.replay=replay;
async function tick(){try{const s=await(await fetch('/api/v1/state')).json();
 $('lagn').textContent=s.bus.lag;$('hw').textContent=s.bus.highWatermark;$('lagbar').style.width=Math.min(100,100*s.bus.lag/s.bus.highWatermark)+'%';
 $('vendors').innerHTML='<table><tr><th>vendor</th><th>mode</th><th>breaker</th><th>calls / fails</th><th>set</th></tr>'+s.vendors.map(v=>'<tr><td>'+v.id+' <span class="mut">('+v.kind+')</span></td><td><span class="pill '+(v.mode==='ok'?'ok':v.mode==='flaky'?'warn':'bad')+'">'+v.mode+'</span></td><td><span class="pill '+(v.breaker==='closed'?'ok':v.breaker==='open'?'bad':'warn')+'">'+v.breaker+'</span></td><td>'+v.calls+' / '+v.failures+'</td><td>'+['ok','flaky','down'].map(m=>'<button onclick="setMode(\\''+v.id+'\\',\\''+m+'\\')">'+m+'</button>').join(' ')+'</td></tr>').join('')+'</table>';
 $('dlq').innerHTML=s.deadLetters.length?'<table>'+s.deadLetters.map(d=>'<tr><td>'+d.id+'</td><td>'+esc(d.subject)+' / '+d.kind+'</td><td>'+esc(d.error)+'</td><td>'+(d.permanent?'<span class="pill bad">permanent</span>':'<button onclick="replay(\\''+d.id+'\\')">Replay</button>')+'</td></tr>').join('')+'</table>':'None.';
 $('recent').innerHTML='<table>'+s.recent.map(c=>'<tr><td>'+c.id+'</td><td>'+esc(c.name)+'</td><td>'+c.status+'</td><td>'+c.done+'/'+c.of+' done, '+c.failed+' failed</td></tr>').join('')+'</table>';
 $('events').innerHTML=s.events.map(e=>'<div>'+e.time+' <b>'+e.type+'</b> '+esc(e.detail)+'</div>').join('');
 await renderCheck()}catch{}}
setInterval(tick,700);tick();
</script></body></html>`;
