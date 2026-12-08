const sid = localStorage.sid || (localStorage.sid = Math.random().toString(36).slice(2));
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = async (path, body) => {
  const r = await fetch("/api/" + path, { method: body ? "POST" : "GET", headers: { "x-session": sid, "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
let selected = "flash-sale-rate-limit", scn = [];
const useModel = () => $("#useModel").checked;
const tierLine = (e) => e.by === "model" ? `Written by the model, tier <b>${esc(e.tier)}</b>${e.label ? ` (${esc(e.label)})` : ""}; every number was checked against the evidence.`
  : `Written from a fixed template${e.note ? `: ${esc(e.note)}` : ""}.${e.tier ? ` Model tier tried: ${esc(e.tier)}.` : ""}`;

function renderScenarios() {
  $("#scenarios").innerHTML = scn.map((s) => `<label class="scn"><input type="radio" name="sc" value="${s.id}" ${selected === s.id ? "checked" : ""}>
    <div><b>${esc(s.title)}</b><br><small>${esc(s.story)}</small></div></label>`).join("");
  document.querySelectorAll("input[name=sc]").forEach((el) => el.onchange = () => { selected = el.value; });
  $("#run").disabled = false;
}

function render(r) {
  if (!r || !r.scenario) return;
  $("#story").textContent = r.scenario.story;
  $("#gridSection").hidden = false;
  $("#findSection").hidden = false;
  const heads = r.channels.map((c) => `<th>${esc(c.label)}</th>`).join("");
  $("#grid").innerHTML = `<tr><th>SKU</th><th>True count</th><th>Master ledger</th>${heads}</tr>` + r.grid.map((g) => `<tr><td>${esc(g.sku)}</td>
    <td class="num"><b>${g.true_count}</b></td><td class="num ${g.master === g.true_count ? "good" : "bad"}">${g.master}</td>
    ${r.channels.map((c) => `<td class="num ${g.channels[c.id].ok ? "good" : "bad"}">${g.channels[c.id].qty}</td>`).join("")}</tr>`).join("");
  $("#driftLine").textContent = r.drift ? `${r.drift} cell${r.drift > 1 ? "s" : ""} disagree` : "all counts agree";
  $("#refused").textContent = r.refused.length ? `${r.refused.length}${r.refused.length === 12 ? "+" : ""} update calls were refused (HTTP 429), for example ${r.refused[0].channel} at t=${r.refused[0].t}s.` : "";
  $("#findings").innerHTML = r.findings.length ? r.findings.map(finding).join("") : `<div class="msg ok"><b>No drift found.</b> Every channel matches the true count, and the agent proposes nothing.</div>`;
  document.querySelectorAll("[data-explain]").forEach((b) => b.onclick = () => explain(b.dataset.explain));
  document.querySelectorAll("[data-approve]").forEach((b) => b.onclick = () => decide(b.dataset.approve, true));
  document.querySelectorAll("[data-reject]").forEach((b) => b.onclick = () => decide(b.dataset.reject, false));
  $("#audit").innerHTML = r.audit.map((a) => `<li><code>${a.at}</code> <b>${esc(a.action)}</b> · ${esc(a.detail)}</li>`).join("") || "<li>nothing yet</li>";
}

function finding(f) {
  const open = f.status === "open";
  const v = f.noteVerdict && f.noteVerdict.by !== "none" ? `<div class="hint">Cause read from the note by ${f.noteVerdict.by === "model" ? `the model (tier <b>${esc(f.noteVerdict.tier)}</b>), validated against the allowed causes; treat as a suggestion` : "fixed wording rules"}.</div>`
    : f.noteVerdict?.error ? `<div class="hint">Model asked about the note and failed: ${esc(f.noteVerdict.error)}. The agent abstained.</div>` : "";
  return `<div class="finding" data-id="${esc(f.id)}"><span class="badge ${f.kind}">${f.kind.replace(/_/g, " ")}</span> <span class="badge ${f.status}">${f.status}</span> <b>${esc(f.title)}</b> <small>${esc(f.sku)}${f.channel ? " · " + esc(f.channel) : ""}</small>
    <ul>${f.evidence.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>${v}
    <div class="expl" id="ex-${esc(f.id)}">${f.explanation ? `<div class="msg">${esc(f.explanation.text)}<br><small>${tierLine(f.explanation)}</small></div>` : ""}</div>
    ${f.repairs.length ? `<div><b>Proposed repair:</b> ${f.repairs.map(esc).join("; ")}.</div>` : f.escalate ? `<div class="msg bad">No automatic repair: this needs a person. The agent will not guess.</div>` : ""}
    ${open ? `<button data-explain="${esc(f.id)}">Explain</button> ${f.escalate ? "" : `<button class="primary" data-approve="${esc(f.id)}">Approve repair</button>`} <button data-reject="${esc(f.id)}">Reject</button>` : ""}</div>`;
}

async function explain(id) {
  const box = document.getElementById("ex-" + id);
  box.innerHTML = `<div class="msg">Asking…</div>`;
  try {
    const e = await api("explain", { id, useModel: useModel() });
    box.innerHTML = `<div class="msg">${esc(e.text)}<br><small>${tierLine(e)}</small></div>`;
  } catch (err) { box.innerHTML = `<div class="msg bad">${esc(err.message)}</div>`; }
}

async function decide(id, approve) {
  try { render(await api("decide", { id, approve })); }
  catch (err) { alert(err.message); }
}

$("#run").onclick = async () => {
  $("#run").disabled = true;
  $("#findings").innerHTML = `<div class="msg">Running the day…</div>`; $("#findSection").hidden = false;
  try { render(await api("run", { scenario: selected, useModel: useModel() })); }
  catch (e) { $("#findings").innerHTML = `<div class="msg bad">${esc(e.message)}</div>`; }
  $("#run").disabled = false;
};

$("#reset").onclick = async () => { await api("reset", {}); $("#gridSection").hidden = true; $("#findSection").hidden = true; $("#story").textContent = ""; $("#audit").innerHTML = ""; };

document.querySelectorAll(".tab").forEach((t) => t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $("#stock").hidden = t.dataset.tab !== "stock";
  $("#eval").hidden = t.dataset.tab !== "eval";
  if (t.dataset.tab === "eval" && !$("#evalTable").innerHTML) {
    const r = await api("eval");
    $("#evalTable").innerHTML = "<tr><th>Injected fault</th><th>Cases</th><th>Pass</th><th>Left to a person</th><th>Wrong</th></tr>" +
      r.perClass.map((c) => `<tr><td>${esc(c.label)}</td><td class="num">${c.n}</td><td class="num">${c.pass}/${c.n}</td><td class="num">${c.abstained}</td><td class="num"><b>${c.wrong}</b></td></tr>`).join("");
    $("#evalTotal").innerHTML = `<b>${r.total.pass} of ${r.total.n}</b> as expected · wrong: <b>${r.total.wrong}</b>`;
  }
});

(async () => { const s = await api("state"); scn = s.scenarios; renderScenarios(); render(s.run); })();
