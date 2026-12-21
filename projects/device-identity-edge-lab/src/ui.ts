export const PAGE = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Device identity edge lab</title>
<style>
:root{--ink:#16202b;--mut:#5b6773;--line:#d9dfe5;--bg:#f6f8fa;--ok:#0a7d4b;--bad:#b3261e;--acc:#1f5eff}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;color:var(--ink);background:var(--bg)}
header,main{max-width:1040px;margin:0 auto;padding:0 20px}header{padding-top:28px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:18px;margin:0 0 8px}p{margin:0 0 10px}.mut{color:var(--mut)}
section{background:#fff;border:1px solid var(--line);border-radius:8px;padding:18px;margin:16px 0}
button,select{font:inherit;padding:7px 12px;border:1px solid var(--line);border-radius:6px;background:#fff}
button.p{background:var(--acc);color:#fff;border-color:var(--acc);cursor:pointer}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}
pre{background:#0f1720;color:#e6edf3;padding:12px;border-radius:6px;overflow:auto;font-size:12px;max-height:320px}
.tag{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;background:#e8f0ff}.ok{color:var(--ok)}.bad{color:var(--bad)}
.heat{font-variant-numeric:tabular-nums;text-align:right}.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
</style></head><body>
<header><h1>Device identity edge lab</h1>
<p class="mut">A TypeScript Web SDK that keeps one device identifier alive across Safari, Firefox, Chrome, Brave and in-app WebViews, served through a first-party reverse proxy, with longevity and churn measured per browser and integration mode. Try it in about three minutes: steps 1 to 4 below.</p></header>
<main>
<section><h2>1 · Run the SDK in this browser</h2>
<p class="mut">The SDK reads a cookie, localStorage and IndexedDB, asks the first-party proxy path for the server cookie, picks one identifier and writes it back to every store. Reload the page: the id must not change.</p>
<div class="row"><button class="p" id="run">Run SDK</button><label><input type="checkbox" id="chips"> request a CHIPS partitioned cookie</label></div>
<div id="sdk-out" class="mut">Not run yet.</div></section>
<section><h2>2 · Which browsers keep the identifier, in each integration mode</h2>
<p class="mut">Modelled policy table (ITP 7-day caps, ETP partitioning, CHIPS, Brave script-cookie cap) replayed over 400 simulated devices visiting over 90 days. Numbers are churn: new identifiers minted per 100 visits, lower is better. These are modelled rules, not measurements of real browser builds.</p>
<div id="matrix">Loading…</div></section>
<section><h2>3 · Browser change arrives: did longevity regress?</h2>
<div class="row"><select id="scn"></select><button class="p" id="chk">Compare with today's rules</button></div>
<div id="alerts" class="mut">Pick a scenario.</div></section>
<section><h2>4 · Edge integration for one customer</h2>
<p class="mut">Each customer gets its own unguessable path for SDK loading and event ingestion, so no blocklist can match one string across customers.</p>
<div class="row"><input id="cust" value="acme-bank" style="padding:7px;border:1px solid var(--line);border-radius:6px">
<select id="plat"><option value="cloudflare">Cloudflare Worker</option><option value="lambda-edge">AWS Lambda@Edge / CloudFront</option><option value="fastly">Fastly VCL</option><option value="nginx">NGINX</option></select>
<button class="p" id="gen">Generate</button></div>
<p id="edge-path" class="mut"></p><pre id="edge-cfg">Press Generate.</pre></section>
</main>
<script type="module">
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const j=async u=>(await fetch(u)).json();
$("run").onclick=async()=>{
  $("sdk-out").textContent="Running…";
  const {path}=await j("/api/edge/path?customer=demo-site");
  const sdk=await import(path+"/sdk.js");
  const r=await sdk.identify(path,{chips:$("chips").checked});
  $("sdk-out").innerHTML='<p>Identifier <code>'+esc(r.id)+'</code> <span class="tag">'+esc(r.source)+'</span> persistence <b class="'+(r.persistence==="full"?"ok":"bad")+'">'+r.persistence+'</b> · detected <b>'+esc(r.userAgentFamily)+'</b> · '+r.ms+' ms</p>'+
  '<table><tr><th>Store</th><th>Result</th><th>Identifier read at start</th></tr>'+r.stores.map(s=>'<tr><td>'+s.store+'</td><td class="'+(s.ok?'ok':'bad')+'">'+(s.ok?'readable':esc(s.error||'failed'))+'</td><td>'+(s.id?'<code>'+esc(s.id)+'</code>':'none')+'</td></tr>').join("")+'</table>';
};
const heat=v=>{const a=Math.min(1,v/25);return 'background:rgba(179,38,30,'+(a*0.55).toFixed(2)+')'};
function matrix(cells,modes,browsers){
  return '<table><tr><th></th>'+modes.map(m=>'<th>'+m+'</th>').join("")+'</tr>'+browsers.map(b=>'<tr><td><b>'+b+'</b></td>'+modes.map(m=>{const c=cells.find(x=>x.browser===b&&x.mode===m);return '<td class="heat" style="'+heat(c.churnPct)+'" title="median identifier life '+c.medianLifeDays+' days, first id kept by '+c.retainedPct+'% of devices">'+c.churnPct+'</td>'}).join("")+'</tr>').join("")+'</table>';
}
async function boot(){
const sim=await j("/api/simulate?scenario=baseline");
$("matrix").innerHTML=matrix(sim.cells,sim.modes,sim.browsers)+'<p class="mut">Hover a cell for median identifier life and first-id retention at 90 days. Safari and iOS WebView only keep an identifier across weeks in the proxy modes, because a server-set cookie escapes the 7-day script-storage cap.</p>';
const sc=await j("/api/scenarios");$("scn").innerHTML=sc.scenarios.filter(s=>s.id!=="baseline").map(s=>'<option value="'+s.id+'">'+esc(s.title)+'</option>').join("");
}
boot();
$("chk").onclick=async()=>{
  const r=await j("/api/alerts?scenario="+$("scn").value);
  $("alerts").innerHTML=r.alerts.length?'<table><tr><th>Severity</th><th>Browser</th><th>Mode</th><th>Churn</th></tr>'+r.alerts.map(a=>'<tr><td class="bad"><b>'+a.severity+'</b></td><td>'+a.browser+'</td><td>'+a.mode+'</td><td>'+a.baselineChurnPct+' → '+a.currentChurnPct+' (+'+a.deltaPts+' pts)</td></tr>').join("")+'</table>':'<span class="ok">No regression above the threshold (+1.5 pts and +25 %).</span>';
};
$("gen").onclick=async()=>{
  const r=await j("/api/edge/config?customer="+encodeURIComponent($("cust").value)+"&platform="+$("plat").value);
  $("edge-path").textContent=r.error?r.error:"Public path for this customer: "+r.path+"/sdk.js";
  $("edge-cfg").textContent=r.config||"";
};
</script></body></html>`;
