export const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Field product line desk</title>
<style>
body{font:15px/1.45 system-ui,sans-serif;margin:0;background:#f5f6f8;color:#17202a}
main{max-width:1000px;margin:auto;padding:16px}
section{background:#fff;border:1px solid #dde1e6;border-radius:8px;padding:14px;margin:12px 0}
h1{font-size:22px;margin:8px 0}h2{font-size:17px;margin:0 0 8px}
table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #eceef1;padding:5px;text-align:left;vertical-align:top}
button{font:inherit;padding:5px 10px;border:1px solid #1d4f91;background:#1d4f91;color:#fff;border-radius:5px;cursor:pointer;margin:2px}
button.s{background:#fff;color:#1d4f91}
textarea{width:100%;box-sizing:border-box;font:inherit}
.bad{color:#a32020}.ok{color:#1b6b34}
#msg{position:sticky;top:0;background:#fff7d6;border:1px solid #e8d27a;padding:8px 12px;border-radius:6px}
.stage{display:inline-block;padding:3px 9px;border-radius:12px;background:#eceef1;margin:2px}.stage.on{background:#1d4f91;color:#fff}
pre{white-space:pre-wrap;background:#f5f6f8;padding:10px}
.wrap{overflow-x:auto}
</style></head><body><main>
<h1>Field product line desk</h1>
<p>One product line, from a visit to the end user to production: the backlog, the commitments, the four people who are not the same person, and the gates. <b id="product"></b>.</p>
<div id="msg">Start at step 1.</div>
<section><h2>1. Spend time in the user's workflow</h2><div class="wrap"><table id="obs"></table></div>
<textarea id="note" rows="2">At the parts counter the crew chief photographs the fault tag because retyping the part number fails twice.</textarea>
<button id="draft">Draft backlog item (local, no network)</button>
<label><input type="checkbox" id="model"> ask a model for the title</label></section>
<section><h2>2. Four roles, four different decisions</h2><div class="wrap"><table id="roles"></table></div>
<p>Try to get an authorization signed:
<button class="s" data-sign="buyer">Buyer signs ATO</button>
<button class="s" data-sign="end_user">End user signs ATO</button>
<button data-sign="authorizing_official">Authorizing official signs ATO</button>
<button data-sign="authorizing_official" data-kind="ATC">Authorizing official signs ATC</button></p></section>
<section><h2>3. Backlog, sequenced inside commitments</h2>
<p>Capacity per iteration <input id="cap" type="number" min="1" max="40" style="width:4em"> points <button class="s" id="setcap">Re-sequence</button></p>
<div class="wrap"><table id="items"></table></div><div id="plan"></div></section>
<section><h2>4. Concept to iteration: what blocks the next stage</h2><div id="stages"></div><ul id="reasons"></ul>
<button id="advance">Advance stage</button>
<button class="s" id="eval">Run evaluation disconnected</button>
<button class="s" id="package">Package for Delivery</button></section>
<section><h2>5. Same backlog, seen by each head</h2><div id="views"></div></section>
<section><h2>6. The file that goes in the repository (BACKLOG.md)</h2><pre id="md"></pre></section>
</main><script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let S;
const row=(cells,tag)=>"<tr>"+cells.map(c=>"<"+(tag||"td")+">"+c+"</"+(tag||"td")+">").join("")+"</tr>";
function draw(){
  const d=S.desk;
  $("product").textContent=d.product;
  $("obs").innerHTML=row(["ID","Visit","What happened"],"th")+d.observations.map(o=>row([o.id,esc(o.visit),esc(o.note)])).join("");
  $("roles").innerHTML=row(["Role","Who","Decides"],"th")+d.roles.map(r=>row([r.name,r.who,r.decides])).join("");
  $("cap").value=d.capacity;
  $("items").innerHTML=row(["Item","Asked by","Seen in","Points","Due",""],"th")+d.items.map(i=>row([
    esc(i.id+" "+i.title)+S.problems[i.id].map(p=>'<div class="bad">'+esc(p)+"</div>").join(""),
    esc(i.askedBy.replace("_"," ")),esc(i.evidence.join(", ")||"-"),i.points,i.due?"iteration "+i.due:"-",
    '<button class="s" data-drop="'+esc(i.id)+'">Stop</button>'])).join("");
  const p=S.plan;
  $("plan").innerHTML=p.iterations.map(x=>"<div><b>Iteration "+x.n+"</b> ("+x.points+" pts): "+esc(x.items.join(", "))+"</div>").join("")
    +p.late.map(l=>'<div class="bad">Commitment at risk: '+esc(l.id)+" due iteration "+l.due+", lands "+(l.lands||"never")+". Cut scope or move the date.</div>").join("")
    +p.blocked.map(b=>'<div class="bad">Blocked: '+esc(b.id+" "+b.why)+"</div>").join("")
    +(p.late.length?"":'<div class="ok">All commitments fit.</div>');
  $("stages").innerHTML=["concept","spec","prototype","build","demo","production","iteration"].map(s=>'<span class="stage'+(s===d.stage?" on":"")+'">'+s+"</span>").join("");
  $("reasons").innerHTML=S.gate.reasons.length?S.gate.reasons.map(r=>'<li class="bad">'+esc(r)+"</li>").join(""):S.gate.next?'<li class="ok">Nothing blocks '+S.gate.next+".</li>":"";
  $("views").innerHTML=S.views.map(v=>"<details><summary>"+esc(v.title)+"</summary><ul>"+v.rows.map(r=>"<li>"+esc(r)+"</li>").join("")+"</ul></details>").join("");
  $("md").textContent=S.markdown;
}
async function go(body){
  const r=await fetch("/api/act",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({desk:S.desk,...body})});
  if(!r.ok){$("msg").textContent="Request failed, try again.";return}
  S=await r.json();$("msg").textContent=S.message||"Updated.";draw();
}
document.addEventListener("click",e=>{
  const t=e.target;
  if(t.id==="draft")go({action:"draft",note:$("note").value,useModel:$("model").checked});
  else if(t.id==="setcap")go({action:"capacity",capacity:$("cap").value});
  else if(t.id==="advance"||t.id==="eval"||t.id==="package")go({action:t.id});
  else if(t.dataset.drop)go({action:"drop",id:t.dataset.drop});
  else if(t.dataset.sign)go({action:"approve",kind:t.dataset.kind||"ATO",by:t.dataset.sign});
});
fetch("/api/state").then(r=>r.json()).then(j=>{S=j;draw()});
</script></body></html>`;
