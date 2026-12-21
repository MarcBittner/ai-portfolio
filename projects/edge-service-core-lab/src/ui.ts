type Key = { key: string; tenant: string; plan: string; note: string };

export function page(keys: Key[], limits: Record<string, number>): string {
  const free = keys[0]!.key;
  const pro = keys[1]!.key;
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Edge service core lab</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1b1f24}
main{max-width:980px;margin:0 auto;padding:24px 16px 60px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:0 0 8px}
.lead{color:#3a4350;max-width:760px}
section{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:16px;margin:16px 0}
button{background:#14507a;color:#fff;border:0;border-radius:6px;padding:7px 12px;margin:3px 4px 3px 0;font:inherit;cursor:pointer}
button.alt{background:#e5ebf1;color:#14324a}
pre{background:#0f1720;color:#d6e2ee;padding:10px;border-radius:6px;overflow:auto;font-size:12.5px;margin:8px 0 0;max-height:300px}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin-top:8px}td,th{border:1px solid #dde1e7;padding:4px 8px;text-align:left}
.ok{color:#1a7f37;font-weight:600}.bad{color:#b42318;font-weight:600}
code{background:#eef1f5;padding:1px 5px;border-radius:4px}
input{font:inherit;padding:5px;border:1px solid #c3cad4;border-radius:5px}
.step{display:inline-block;background:#14507a;color:#fff;border-radius:50%;width:22px;height:22px;text-align:center;line-height:22px;font-size:13px;margin-right:6px}
</style></head><body><main>
<h1>Edge service core lab</h1>
<p class="lead">A busy API needs the same four things in front of every service: <b>who is calling</b> (auth and IAM), <b>how much they may call</b> (rate limits that hold across every server, not per server), <b>not hitting the backend twice for the same answer</b> (a cache), and <b>proof it stays up</b> (a 99.99% error budget you can read). This lab is that shared layer, built once as a middleware chain in TypeScript, with a conformance suite any new service runs before it ships. Keys: free <code>${free}</code> (${limits.free}/s), pro <code>${pro}</code> (${limits.pro}/s).</p>

<section><h2><span class="step">1</span>Call the API and watch every layer decide</h2>
<button onclick="callIt('${pro}','q=flatiron','GET','/v1/geocode')">Pro key: look up "flatiron"</button>
<button onclick="callIt('${pro}','q=flatiron','GET','/v1/geocode')" class="alt">Same call again (cache hit)</button>
<button onclick="callIt('','q=flatiron','GET','/v1/geocode')" class="alt">No key</button>
<button onclick="callIt('${free}','q=flatiron','POST','/v1/export')" class="alt">Free key: try to export</button>
<button onclick="callIt('${pro}','q=restricted-site','GET','/v1/geocode')" class="alt">Pro key: restricted place</button>
<pre id="o1">Press a button. Each layer reports what it decided and how long it took.</pre></section>

<section><h2><span class="step">2</span>Rate limit across a fleet of servers</h2>
<p>Three servers share one counter. Fire 30 calls at once with the free key (limit ${limits.free}/s):</p>
<button onclick="burst()">Burst 30 calls, free key</button>
<button class="alt" onclick="fleet()">Why shared: 4 servers, per-server vs shared limit of 100</button>
<pre id="o2">Expect 5 x 200 and the rest 429, spread over node-1..3.</pre></section>

<section><h2><span class="step">3</span>Cache that survives a stampede and a dead backend</h2>
<p>The burst above sends 30 calls for 3 places: the cache collapses them to one backend call per place. Now take the backend down; cached answers keep serving while they are fresh or inside the stale window.</p>
<button onclick="up(true)">Take backend down</button><button class="alt" onclick="up(false)">Bring it back</button>
<button onclick="callIt('${pro}','q=never-seen-'+Date.now(),'GET','/v1/geocode')" class="alt">Pro key: new place</button>
<button onclick="callIt('${pro}','q=flatiron','GET','/v1/geocode')" class="alt">Pro key: "flatiron" again</button>
<pre id="o3">A new place with the backend down gives a clean 503; "flatiron" still answers from the cache.</pre></section>

<section><h2><span class="step">4</span>Conformance suite: the shared test any service runs</h2>
<button onclick="conf()">Run conformance suite</button>
<div id="o4"></div></section>

<section><h2><span class="step">5</span>99.99% monthly uptime: the error budget</h2>
<p>99.99% over 30 days allows <b>259.2 seconds</b> of full outage. Edit the incidents (minutes, share of requests failing) and see what is left.</p>
<table id="inc"><tr><th>Incident</th><th>Minutes</th><th>Failing share (0-1)</th></tr>
<tr><td><input value="bad deploy" size="14"></td><td><input value="3" size="4"></td><td><input value="0.5" size="4"></td></tr>
<tr><td><input value="cache node loss" size="14"></td><td><input value="2" size="4"></td><td><input value="0.1" size="4"></td></tr>
<tr><td><input value="DNS blip" size="14"></td><td><input value="1" size="4"></td><td><input value="1" size="4"></td></tr></table>
Error ratio now: last 5 min <input id="e5" value="0.002" size="6"> last hour <input id="e1" value="0.0016" size="6">
<button onclick="slo()">Compute</button><div id="o5"></div></section>

<p style="color:#5b6573">Counters: <a href="/metrics">/metrics</a> · health: <a href="/health">/health</a></p>
<script>
const j=(x)=>JSON.stringify(x,null,1);
async function post(p,b){const r=await fetch(p,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b)});return r.json()}
async function callIt(key,query,method,path){
 const r=await post('/api/call',{key,query,method,path});
 const t=r.trace.map(s=>s.step.padEnd(16)+' '+String(s.ms).padStart(6)+' ms  '+s.outcome).join('\\n');
 const o=document.getElementById(document.activeElement&&document.activeElement.closest('section')?document.activeElement.closest('section').querySelector('pre').id:'o1');
 o.textContent='HTTP '+r.status+'\\n'+Object.entries(r.headers).map(([k,v])=>k+': '+v).join('\\n')+'\\n\\n'+j(r.body)+'\\n\\nlayers:\\n'+t}
async function burst(){const r=await post('/api/burst',{key:'${free}',count:30});document.getElementById('o2').textContent=j(r)}
async function fleet(){const r=await (await fetch('/api/fleet?nodes=4&limit=100')).json();
 document.getElementById('o2').textContent='offered 300 calls in one second, limit 100\\nper-server counters: '+r.perNode.allowed+' allowed ('+r.perNode.overshootPct+'% over the limit), per node '+r.perNode.perNode+'\\nshared counter:      '+r.shared.allowed+' allowed ('+r.shared.overshootPct+'% over), per node '+r.shared.perNode}
async function up(d){await post('/api/upstream',{down:d});document.getElementById('o3').textContent='backend '+(d?'DOWN':'UP')}
async function conf(){const r=await (await fetch('/api/conformance')).json();
 document.getElementById('o4').innerHTML='<p><b>'+r.passed+' / '+r.total+' checks passed</b></p><table><tr><th>Check</th><th>Expected</th><th>Got</th><th></th></tr>'+r.checks.map(c=>'<tr><td>'+c.name+'</td><td>'+c.expect+'</td><td>'+c.got+'</td><td class="'+(c.pass?'ok':'bad')+'">'+(c.pass?'pass':'FAIL')+'</td></tr>').join('')+'</table>'}
async function slo(){const rows=[...document.querySelectorAll('#inc tr')].slice(1).map(tr=>{const i=tr.querySelectorAll('input');return{name:i[0].value,minutes:i[1].value,severity:i[2].value}});
 const r=await post('/api/slo',{incidents:rows,err5m:document.getElementById('e5').value,err1h:document.getElementById('e1').value});
 const p=r.report;document.getElementById('o5').innerHTML='<p>Budget '+p.budgetSec+' s · burned <b>'+p.burnedSec+' s</b> · remaining <b class="'+(p.verdict==='ok'?'ok':'bad')+'">'+p.remainingSec+' s ('+p.remainingPct+'%) '+p.verdict+'</b> · availability '+(p.availability*100).toFixed(5)+'%</p><p>Burn rate: '+r.burn.rate5m+'x over 5 min, '+r.burn.rate1h+'x over 1 h. Page the on-call (both windows above 14.4x): <b class="'+(r.burn.page?'bad':'ok')+'">'+(r.burn.page?'YES':'no')+'</b></p><table><tr><th>Incident</th><th>Budget burned (s)</th><th>% of budget</th></tr>'+p.rows.map(x=>'<tr><td>'+x.name+'</td><td>'+x.burnedSec+'</td><td>'+x.pctOfBudget+'</td></tr>').join('')+'</table>'}
</script></main></body></html>`;
}
