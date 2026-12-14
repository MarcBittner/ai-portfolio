<?php
declare(strict_types=1);

namespace Club;

final class Page
{
    public static function html(): string
    {
        return <<<'HTML'
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Club platform change review</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:0 auto;padding:20px;color:#1b2a22;background:#f6f8f5}
h1{margin:0 0 4px}h2{margin:26px 0 8px;font-size:18px}.sub{color:#4a5f53;margin:0 0 18px}
section{background:#fff;border:1px solid #d6dfd8;border-radius:8px;padding:14px 16px;margin-bottom:14px}
select,textarea,button{font:inherit}select,textarea{width:100%;padding:6px;border:1px solid #b9c7bd;border-radius:6px}
textarea{height:96px;font-family:ui-monospace,monospace;font-size:13px}
button{background:#1f6b45;color:#fff;border:0;border-radius:6px;padding:7px 14px;cursor:pointer;margin:6px 6px 0 0}
table{border-collapse:collapse;width:100%}td,th{padding:5px 8px;border-bottom:1px solid #e4ebe6;text-align:left}td.n,th.n{text-align:right}
.tag{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;color:#fff}.high{background:#b3261e}.medium{background:#b26a00}.low{background:#5b6b60}.ok{background:#1f6b45}
pre{background:#14201a;color:#dff0e4;padding:12px;border-radius:6px;overflow:auto;font-size:13px;white-space:pre-wrap}
label{margin-right:16px}.note{color:#4a5f53;font-size:13px}
</style></head><body>
<h1>Club platform change review</h1>
<p class="sub">A multi-tenant tee-sheet and membership platform on PHP/Symfony, MySQL and AWS. Pick a planned change, see what it does to the monthly cloud bill and the database, and get an architecture decision record to hand the team.</p>

<section><h2>1. Pick the change</h2>
<select id="scn"></select><p id="story" class="note"></p>
<label><input type="checkbox" id="cache"> add a Redis read-through cache</label>
<label><input type="checkbox" id="sp"> 1-year compute savings plan</label>
<button id="go">Estimate cost</button>
<div id="cost"></div></section>

<section><h2>2. Review the SQL the change leans on</h2>
<select id="smp"></select><textarea id="sql" spellcheck="false"></textarea>
<button id="rev">Review query</button>
<div id="qr"></div></section>

<section><h2>3. Architecture decision record</h2>
<button id="adrb">Write the ADR for this change</button><pre id="adr">Pick a change above, then write it.</pre></section>

<p class="note">Prices are approximate us-east-1 on-demand list prices, not a quote. The query review reads SQL text against a fixed sample schema; it does not run EXPLAIN on a live MySQL.</p>
<script>
const $=id=>document.getElementById(id);let samples={};
const money=n=>'$'+Number(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
const esc=s=>String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const qs=()=>'scenario='+$('scn').value+'&cache='+($('cache').checked?1:0)+'&savings_plan='+($('sp').checked?1:0);
async function init(){
 const d=await (await fetch('/api/scenarios')).json();
 for(const [k,v] of Object.entries(d.scenarios)){$('scn').add(new Option(v.title,k))}
 for(const [k,v] of Object.entries(d.samples)){$('smp').add(new Option(v.title,k))}
 samples=d.samples;pick();story(d.scenarios);
 $('scn').onchange=()=>story(d.scenarios);$('smp').onchange=pick;
 $('go').onclick=cost;$('rev').onclick=review;$('adrb').onclick=adr;
}
function story(s){$('story').textContent=s[$('scn').value].story}
function pick(){$('sql').value=samples[$('smp').value].sql}
function col(t,rows,extra){return '<table><tr>'+t.map((h,i)=>'<th'+(i?' class="n"':'')+'>'+h+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map((c,i)=>'<td'+(i?' class="n"':'')+'>'+c+'</td>').join('')+'</tr>').join('')+'</table>'}
async function cost(){
 const d=await (await fetch('/api/estimate?'+qs())).json();
 const g=l=>Object.fromEntries(Object.entries(l).map(([k,v])=>[k.replace(/ \(.*?\)/,''),[k,v]]));
 const B=g(d.baseline.lines),P=g(d.proposed.lines);
 const keys=[...new Set([...Object.keys(B),...Object.keys(P)])];
 const rows=keys.map(k=>[esc(k)+(B[k]&&P[k]&&B[k][0]!==P[k][0]?' <span class="note">('+esc(B[k][0].replace(/^[^(]*\(/,'').replace(')',''))+' &rarr; '+esc(P[k][0].replace(/^[^(]*\(/,'').replace(')',''))+')</span>':(P[k]||B[k])[0].includes('(')&&!(B[k]&&P[k])?' <span class="note">('+esc((P[k]||B[k])[0].replace(/^[^(]*\(/,'').replace(')',''))+')</span>':''),B[k]?money(B[k][1]):'-',P[k]?money(P[k][1]):'-']);
 if(d.proposed.savings_plan_discount>0)rows.push(['Savings plan discount','-','-'+money(d.proposed.savings_plan_discount)]);
 rows.push(['<b>Monthly total</b>','<b>'+money(d.baseline.monthly_total)+'</b>','<b>'+money(d.proposed.monthly_total)+'</b>']);
 $('cost').innerHTML=col(['Component','Today','With the change'],rows)+
  '<p><b>Delta: '+(d.delta_monthly>=0?'+':'-')+money(Math.abs(d.delta_monthly))+' per month</b> ('+d.proposed.tasks+' tasks, '+d.proposed.rds_class+', about '+d.proposed.db_qps+' queries/s on the primary). Without the cache and savings plan: '+(d.delta_without_levers>=0?'+':'-')+money(Math.abs(d.delta_without_levers))+'.</p>';
}
async function review(){
 const r=await fetch('/api/query-review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sql:$('sql').value})});
 const d=await r.json();
 if(d.error){$('qr').innerHTML='<p class="note">'+esc(d.error)+'</p>';return}
 let h='<p>Table <b>'+d.table+'</b> (~'+d.table_rows.toLocaleString()+' rows). Verdict: <b>'+d.verdict+'</b></p>';
 h+=d.findings.map(f=>'<p><span class="tag '+f.severity+'">'+f.severity+'</span> <b>'+esc(f.title)+'</b> - '+esc(f.detail)+'</p>').join('');
 if(d.suggested_index)h+='<pre>'+esc(d.suggested_index.ddl)+'</pre><p class="note">'+esc(d.suggested_index.why)+' '+esc(d.suggested_index.online)+'</p>';
 $('qr').innerHTML=h;
}
async function adr(){const d=await (await fetch('/api/adr?'+qs())).json();$('adr').textContent=d.markdown}
init();
</script></body></html>
HTML;
    }
}
