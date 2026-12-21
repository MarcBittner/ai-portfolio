export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Exposure alert pipeline</title>
<style>
:root{--ink:#14202b;--mut:#5b6b7a;--line:#d7dee5;--bg:#f5f7f9;--ok:#1a7f4b;--warn:#b26a00;--bad:#b3261e}
*{box-sizing:border-box}body{margin:0;font:15px/1.45 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
header{padding:18px 24px;background:#fff;border-bottom:1px solid var(--line)}h1{margin:0 0 4px;font-size:20px}
header p{margin:0;color:var(--mut);max-width:80ch}main{padding:16px 24px;display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(420px,1fr))}
section{overflow-x:auto;background:#fff;border:1px solid var(--line);border-radius:8px;padding:14px}h2{margin:0 0 8px;font-size:15px}
button,select{font:inherit;padding:6px 12px;border:1px solid var(--ink);border-radius:6px;background:#fff;cursor:pointer}
button.primary{background:var(--ink);color:#fff}button:disabled{opacity:.5}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:top}
.pill{padding:1px 8px;border-radius:10px;font-size:12px;border:1px solid var(--line)}
.critical,.dead{color:var(--bad);border-color:var(--bad)}.high,.retry{color:var(--warn);border-color:var(--warn)}.done{color:var(--ok);border-color:var(--ok)}
#log{white-space:pre-wrap;font:12px/1.4 ui-monospace,monospace;max-height:260px;overflow:auto;background:#0e1620;color:#d6e2ee;padding:10px;border-radius:6px}
.bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px}.stat{font-size:13px}.stat b{font-size:18px;display:block}
</style></head><body>
<header><h1>Exposure alert pipeline</h1>
<p>A signal that an executive's personal data is exposed (a broker listing, a breached password, a home address, malware) enters through a REST API, is de-duplicated and scored by an event-driven worker, and becomes a case routed to the right queue. Sensitive values are masked before they are stored, a flaky notifier is retried with backoff, and events that keep failing land in a dead-letter queue an analyst can replay. Members see only their own cases.</p></header>
<main>
<section><h2>1. Walk the path</h2>
<div class="bar"><label>Signed in as <select id="who"></select></label><button class="primary" id="run">Run guided scenario</button><button id="reset" title="Reload the page to start from the current state">Refresh</button></div>
<p style="color:var(--mut);font-size:13px">The scenario sends a critical device-malware alert, replays it with the same Idempotency-Key, reuses that key with a different body, reports a breached credential, re-sights it under a new key (the case is merged, not duplicated), then makes the notifier fail so you can watch retries and the dead-letter queue.</p>
<div id="log" aria-live="polite">Ready.</div></section>
<section><h2>2. Pipeline health</h2><div class="bar" id="metrics"></div>
<div class="bar"><button id="fail3">Notifier fails 2 times (recovers on retry)</button><button id="fail9">Notifier fails 4 times (dead-letter)</button><span id="faultmsg" class="stat"></span></div></section>
<section><h2>3. Cases (what this user is allowed to see)</h2><div id="cases"></div></section>
<section><h2>4. Events and dead-letter queue</h2><div id="events"></div></section>
<section><h2>5. Audit trail</h2><div id="audit"></div></section>
</main>
<script>
const TOKENS=__TOKENS__;
const $=id=>document.getElementById(id);
const who=$('who');TOKENS.forEach(t=>{const o=document.createElement('option');o.value=t;o.textContent=t;who.appendChild(o)});
async function api(method,path,body,key){
  const h={authorization:'Bearer '+who.value};if(body)h['content-type']='application/json';if(key)h['idempotency-key']=key;
  const r=await fetch(path,{method,headers:h,body:body?JSON.stringify(body):undefined});
  let j=null;try{j=await r.json()}catch(e){}return{status:r.status,body:j,replay:r.headers.get('idempotent-replay')};
}
function log(s){const l=$('log');l.textContent+='\\n'+s;l.scrollTop=l.scrollHeight}
function cell(tr,text,cls){const td=document.createElement('td');if(cls){const s=document.createElement('span');s.className='pill '+cls;s.textContent=text;td.appendChild(s)}else td.textContent=text;tr.appendChild(td);return td}
function table(el,heads,rows,empty){el.replaceChildren();if(!rows.length){el.textContent=empty;return}
  const t=document.createElement('table'),hr=document.createElement('tr');heads.forEach(h=>{const th=document.createElement('th');th.textContent=h;hr.appendChild(th)});t.appendChild(hr);rows.forEach(r=>t.appendChild(r));el.appendChild(t)}
async function refresh(){
  const m=await api('GET','/api/metrics');$('metrics').replaceChildren();
  if(m.status===200)for(const k of['queued','retry','done','dead','cases','notified']){const d=document.createElement('div');d.className='stat';const b=document.createElement('b');b.textContent=m.body[k];d.appendChild(b);d.append(k);$('metrics').appendChild(d)}
  else $('metrics').textContent='Metrics need the analyst role ('+m.status+').';
  const c=await api('GET','/api/cases');
  table($('cases'),['id','member','kind','value','severity','score','route','sightings'],(c.body||[]).map(x=>{const tr=document.createElement('tr');cell(tr,x.id);cell(tr,x.member_id);cell(tr,x.kind);cell(tr,x.masked_value);cell(tr,x.severity,x.severity);cell(tr,x.score);cell(tr,x.route);cell(tr,x.sightings);tr.title=x.reasons.join('; ');return tr}),'No cases visible to this user yet.');
  const e=await api('GET','/api/events');
  if(e.status!==200){$('events').textContent='Event queue is analyst-only ('+e.status+').';$('audit').textContent='Audit trail is analyst-only.';return}
  table($('events'),['id','member','kind','status','tries','last error',''],e.body.map(x=>{const tr=document.createElement('tr');cell(tr,x.id);cell(tr,x.member_id);cell(tr,x.kind);cell(tr,x.status,x.status);cell(tr,x.attempts);cell(tr,x.last_error||'');
    const td=cell(tr,'');if(x.status==='dead'){const b=document.createElement('button');b.textContent='Replay';b.onclick=async()=>{const r=await api('POST','/api/dlq/'+x.id+'/replay');log('replay event '+x.id+' -> '+r.status);refresh()};td.appendChild(b)}return tr}),'No events yet.');
  const a=await api('GET','/api/audit');
  table($('audit'),['at','actor','action','subject'],a.body.map(x=>{const tr=document.createElement('tr');cell(tr,new Date(x.at).toLocaleTimeString());cell(tr,x.actor);cell(tr,x.action);cell(tr,x.subject);return tr}),'Nothing audited yet.');
}
const run=Date.now().toString(36);
async function send(label,key,body){const r=await api('POST','/api/events',body,key+'-'+run);log(label+' -> '+r.status+(r.replay?' (idempotent replay)':'')+' '+JSON.stringify(r.body));return r}
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
$('run').onclick=async()=>{$('run').disabled=true;try{
  who.value='demo-analyst';
  const mal={memberId:'alice-ceo',kind:'device_malware',value:'alice.ceo@acme-corp.example',source:'endpoint-agent',financialAccount:true};
  await send('1 critical malware alert','m1',mal);
  await send('2 same key, same body','m1',mal);
  await send('3 same key, different body','m1',{...mal,value:'someone.else@acme-corp.example'});
  const bc={memberId:'bob-cfo',kind:'breached_credential',value:'bob.cfo@acme-corp.example',source:'breach-feed-7',familyMember:false};
  await send('4 breached credential','b1',bc);
  await sleep(700);await send('5 same credential seen again, new key','b2',bc);
  await sleep(700);
  const f=await api('POST','/api/faults',{failNext:4});log('6 notifier set to fail 4 times -> '+f.status);
  await send('7 address exposure while notifier is down','a1',{memberId:'alice-ceo',kind:'exposed_home_address',value:'14 Orchard Lane, Westport, CT',source:'broker-scan',familyMember:true});
  log('Watch it retry after 1s, 2s and 4s, then land in the dead-letter queue. Press Replay on it once the notifier has recovered.');
  for(let i=0;i<14;i++){await sleep(1000);await refresh()}
}finally{$('run').disabled=false;refresh()}};
$('fail3').onclick=async()=>{const r=await api('POST','/api/faults',{failNext:2});$('faultmsg').textContent=r.status===200?'next 2 sends will fail':'analyst role required ('+r.status+')'};
$('fail9').onclick=async()=>{const r=await api('POST','/api/faults',{failNext:4});$('faultmsg').textContent=r.status===200?'next 4 sends will fail':'analyst role required ('+r.status+')'};
$('reset').onclick=refresh;who.onchange=refresh;setInterval(refresh,2000);refresh();
</script></body></html>`;
