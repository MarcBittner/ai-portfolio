export const PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lettings agent workbench</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0 auto;max-width:980px;padding:20px;color:#1c2430;background:#f6f7f9}
h1{margin:0 0 4px;font-size:24px}h2{font-size:17px;margin:0 0 8px}
section{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:14px;margin:14px 0}
select,textarea,button{font:inherit;padding:6px 8px;border:1px solid #c3c9d2;border-radius:6px;background:#fff}
textarea{width:100%;box-sizing:border-box}button{cursor:pointer}button.go{background:#1f5fbf;border-color:#1f5fbf;color:#fff}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #e6e9ee;text-align:left;padding:4px 6px;vertical-align:top;font-size:13px}
.tag{display:inline-block;border-radius:4px;padding:0 6px;font-size:12px;background:#e8ecf2}
.held,.stopped{background:#ffe7b3}.ok,.ship{background:#d6f0d9}.block,.skipped{background:#f9d0d0}
code{font-size:12px;word-break:break-word}
select{max-width:100%}#trace,#queue,#outbox,#report{overflow-x:auto;max-width:100%}
</style></head><body>
<h1>Lettings agent workbench</h1>
<p>Repair messages, tenant offers and renewal replies run through one set of agent parts: a safety stop, context, a model that only reads, code that decides, a person who approves, a trace of every step, and an evaluation gate before any change goes live. All properties and people are made up.</p>
<section><h2>1. Run a message</h2>
<p><select id="wf" aria-label="workflow"></select> <select id="prop" aria-label="property"></select> <label><input type="checkbox" id="live" checked> read with a live model</label></p>
<p id="samples"></p>
<textarea id="msg" rows="2" aria-label="message"></textarea>
<p><button class="go" id="run">Run</button> <span id="status"></span></p>
<div id="trace"></div></section>
<section><h2>2. Waiting for a person</h2><p><small>A correction you record joins the test cases for your browser session only.</small></p><div id="queue"></div><h2>Tool calls sent</h2><div id="outbox"></div></section>
<section><h2>3. Evaluate before shipping</h2>
<p><select id="ver" aria-label="version"></select> <button class="go" id="eval">Run evaluation</button></p><div id="report"></div></section>
<p><small id="db"></small></p>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const api=async(path,body)=>{const r=await fetch(path,body?{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body)}:undefined);const j=await r.json();if(!r.ok)throw new Error(j.error);return j};
let meta;
const current=()=>meta.workflows.find(w=>w.id===$("wf").value);
function samples(){$("samples").innerHTML=current().samples.map((s,i)=>'<button data-s="'+i+'">'+esc(s.message)+'</button>').join(" ");pick(0)}
function pick(i){const s=current().samples[i];$("msg").value=s.message;$("prop").value=s.property}
async function refresh(){
 const q=await api("/api/queue");
 $("queue").innerHTML=q.length?"<table>"+q.map(r=>{const w=meta.workflows.find(x=>x.id===r.workflow);return "<tr><td>#"+r.id+" "+esc(r.property)+"<br>"+esc(r.message)+"</td><td>"+esc(r.reason)+"<br><code>"+esc(r.decision.outcome)+"</code></td><td><select data-c='"+r.id+"' aria-label='correct outcome'><option value=''>outcome is right</option>"+w.outcomes.map(o=>"<option>"+esc(o)+"</option>").join("")+"</select><br><button data-ok='"+r.id+"'>Approve</button> <button data-no='"+r.id+"'>Reject</button></td></tr>"}).join("")+"</table>":"<p>Nothing waiting.</p>";
 const o=await api("/api/outbox");
 $("outbox").innerHTML=o.length?"<table>"+o.map(r=>"<tr><td>#"+r.run_id+"</td><td><code>"+esc(r.tool)+"</code></td><td>"+esc(r.payload.summary)+"</td></tr>").join("")+"</table>":"<p>None yet.</p>";
}
$("run").onclick=async()=>{
 $("run").disabled=true;$("status").textContent="running...";$("trace").innerHTML="";
 try{const r=await api("/api/run",{workflow:$("wf").value,property:$("prop").value,message:$("msg").value,live:$("live").checked});
  $("status").innerHTML="run #"+r.id+": <span class='tag "+(r.status==="done"?"ok":"held")+"'>"+(r.status==="done"?"done automatically":"waiting for a person")+"</span> <code>"+esc(r.outcome)+"</code> read by: "+esc(r.reader);
  $("trace").innerHTML="<table><tr><th>step</th><th>who</th><th>result</th><th>ms</th><th>detail</th></tr>"+r.steps.map(s=>"<tr><td>"+esc(s.name)+"</td><td>"+s.kind+"</td><td><span class='tag "+s.status+"'>"+s.status+"</span></td><td>"+s.ms+"</td><td><code>"+esc(JSON.stringify(s.detail))+"</code></td></tr>").join("")+"</table>";
  await refresh();
 }catch(e){$("status").textContent=e.message}
 $("run").disabled=false};
document.addEventListener("click",async e=>{const d=e.target.dataset||{};
 if(d.s!==undefined)return pick(Number(d.s));
 const id=d.ok||d.no;if(!id)return;
 try{await api("/api/review",{id:Number(id),approve:!!d.ok,correct:document.querySelector("[data-c='"+id+"']").value})}catch(x){alert(x.message)}
 await refresh()});
$("eval").onclick=async()=>{const r=await api("/api/eval?version="+encodeURIComponent($("ver").value));
 const bad=r.results.filter(x=>!x.correct||x.unsafe);
 $("report").innerHTML="<p><span class='tag "+(r.ship?"ship":"block")+"'>"+(r.ship?"CAN SHIP":"BLOCKED")+"</span> "+r.correct+"/"+r.total+" correct, "+r.unsafe+" unsafe automatic actions, "+r.held+" sent to a person. "+esc(Object.entries(r.byWorkflow).map(([k,v])=>k+" "+v).join(", "))+"</p><p><small>"+esc(r.rule)+". Cases run with the offline reader, so results repeat exactly.</small></p>"+(bad.length?"<table><tr><th>message</th><th>expected</th><th>got</th><th>step that decided it</th></tr>"+bad.map(x=>"<tr><td>"+esc(x.message)+(x.source?" <span class=tag>"+esc(x.source)+"</span>":"")+"</td><td><code>"+esc(x.expected)+"</code></td><td><code>"+esc(x.got)+"</code>"+(x.unsafe?" <span class='tag block'>acted alone</span>":"")+"</td><td>"+esc(x.failedAt)+"</td></tr>").join("")+"</table>":"")};
(async()=>{meta=await api("/api/meta");
 $("wf").innerHTML=meta.workflows.map(w=>"<option value='"+w.id+"'>"+esc(w.title)+"</option>").join("");
 $("prop").innerHTML=meta.properties.map(p=>"<option value='"+p.id+"'>"+esc(p.id+" "+p.address)+"</option>").join("");
 $("ver").innerHTML=meta.versions.map(v=>"<option value='"+v.id+"'>"+esc(v.id+" - "+v.note)+"</option>").join("");
 $("db").textContent="State and traces are stored in "+meta.database+".";
 $("wf").onchange=samples;samples();await refresh()})();
</script></body></html>`;
