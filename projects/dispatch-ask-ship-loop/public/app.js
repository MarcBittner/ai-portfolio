const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const post = (path, body) => fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).then((r) => r.json());
let state, current, patchId;

function tierTag(tier, label) {
  if (!tier) return '<span class="tag">code only</span>';
  const small = tier === "fallback" || tier === "offline";
  return `<span class="tag ${small ? "warn" : "model"}">model tier: ${esc(tier)}</span>${label ? ` <span class="mut">${esc(label)}</span>` : ""}`;
}
const busy = (b, on) => { b.disabled = on; };
const useModel = () => $("useModel").checked && state.llm;

async function init() {
  state = await (await fetch("/api/state")).json();
  $("sweep").textContent = state.sweepMin;
  if (!state.llm) { $("useModel").checked = false; $("useModel").disabled = true; }
  $("samples").innerHTML = state.asks.map((a) => `<button data-id="${a.id}">${esc(a.title)}</button>`).join("");
  $("samples").onclick = (e) => { const b = e.target.closest("button"); if (b) pick(b.dataset.id); };
  $("patches").innerHTML = state.patches.map((p) => `<button data-id="${p.id}">${esc(p.title)}</button>`).join("");
  $("patches").onclick = (e) => { const b = e.target.closest("button"); if (b) pickPatch(b.dataset.id); };
  pick(state.asks[0].id);
  pickPatch(state.patches[0].id);
}
function pick(id) {
  current = state.asks.find((a) => a.id === id);
  $("ask").value = current.ask;
  document.querySelectorAll("#samples button").forEach((b) => b.classList.toggle("on", b.dataset.id === id));
}
function pickPatch(id) {
  patchId = id;
  $("code").textContent = state.patches.find((p) => p.id === id).code;
  $("reviewout").innerHTML = "";
  document.querySelectorAll("#patches button").forEach((b) => b.classList.toggle("on", b.dataset.id === id));
}

$("scope").onclick = async () => {
  const b = $("scope"); busy(b, true);
  const known = state.asks.find((a) => a.ask === $("ask").value);
  current = known || { id: "custom", answers: state.asks[0].answers };
  $("scoped").hidden = false;
  $("qs").innerHTML = "<tr><td>asking the model…</td></tr>";
  const r = await post("/api/scope", { ask: $("ask").value, useModel: useModel() });
  busy(b, false);
  if (r.error) { $("qs").innerHTML = `<tr><td class="bad">${esc(r.error)}</td></tr>`; return; }
  $("present").innerHTML = `Already stated: ${r.present.length ? r.present.map((f) => `<span class="tag">${f}</span>`).join(" ") : "<b>nothing</b>"} · Missing: ${r.missing.map((f) => `<span class="tag warn">${f}</span>`).join(" ") || "none"}`;
  $("qs").innerHTML = "<tr><th>Fact</th><th>Question to ask the stakeholder</th><th>Written by</th></tr>" + r.questions.map((q) => `<tr><td>${q.fact}</td><td>${esc(q.text)}</td><td><span class="tag ${q.source === "model" ? "model" : ""}">${q.source}</span></td></tr>`).join("");
  $("qtier").innerHTML = (r.tier ? tierTag(r.tier, r.label) : '<span class="tag">no model answer used: templates shown</span>') + (r.note ? ` <span class="bad">${esc(r.note)}</span>` : "");
  $("answers").innerHTML = ""; $("shipsec").hidden = true; $("reviewsec").hidden = true;
};

$("answer").onclick = () => {
  const a = current.answers;
  $("answers").innerHTML = "<table><tr><th>Fact</th><th>Answer</th></tr>" + Object.entries(a).map(([k, v]) => `<tr><td>${k}</td><td>${esc(v)}</td></tr>`).join("") + "</table>";
  $("shipsec").hidden = false; $("reviewsec").hidden = false;
};

const row = (label, m) => `<tr><td>${label}</td><td>${m.p50}</td><td><b>${m.p90}</b></td><td>${m.unassigned} of ${m.n}</td><td>${m.deadheadMi}</td></tr>`;
$("ship").onclick = async () => {
  const b = $("ship"); busy(b, true);
  $("shipout").innerHTML = '<p class="mut">running…</p>';
  const r = await post("/api/ship", { equipment: "flatbed", target: 10, useModel: useModel() });
  busy(b, false);
  if (r.error) { $("shipout").innerHTML = `<p class="bad">${esc(r.error)}</p>`; return; }
  const p = r.report;
  $("shipout").innerHTML = `<table><tr><th>${esc(p.equipment)} jobs</th><th>p50 min</th><th>p90 min</th><th>unassigned</th><th>deadhead miles</th></tr>${row("Manual sweep (before)", p.before)}${row("Auto-assign (after)", p.after)}</table>
  <div class="${p.met ? "good" : "flag"}"><b>Target ${p.target} min at p90: ${p.met ? "met" : "not met"}.</b></div>
  <h2>This week's note <span class="mut">what shipped, what it told us</span></h2>
  <div class="good">${esc(r.note.text)}</div>
  <div>${r.note.source === "model" ? "Written by the model; every number in it was checked against the computed ones. " : "Written by code. "}${tierTag(r.note.tier, r.note.label)}${r.note.rejected ? ` <span class="tag warn">model text rejected: it used numbers the code did not compute (${esc(r.note.rejected.join(", "))})</span>` : ""}${r.note.note ? ` <span class="bad">${esc(r.note.note)}</span>` : ""}</div>
  <p><b>Next loop:</b> ${esc(p.next)}</p>
  <p class="mut">Event log (first 10 of the replay); ${p.duplicatesDropped} simulated redeliveries were dropped by the idempotency key.</p>
  <pre>${esc(r.events.join("\n"))}</pre>`;
};

$("review").onclick = async () => {
  const b = $("review"); busy(b, true);
  $("reviewout").innerHTML = '<p class="mut">reviewing…</p>';
  const r = await post("/api/review", { id: patchId, useModel: useModel() });
  busy(b, false);
  if (r.error) { $("reviewout").innerHTML = `<p class="bad">${esc(r.error)}</p>`; return; }
  const c = r.commentary;
  $("reviewout").innerHTML = (r.clean ? '<div class="good"><b>No rule fired.</b> This is the reviewed version: idempotency lock, bounded query, conditional update.</div>' : r.flags.map((f) => `<div class="flag"><b>${f.id}</b>: ${esc(f.why)}</div>`).join(""))
    + (c ? `<p><b>Model commentary</b> (advisory only; the rules above decide): ${c.text ? esc(c.text) : ""} ${tierTag(c.tier, c.label)}${c.note ? ` <span class="bad">${esc(c.note)}</span>` : ""}</p>` : "");
};

document.querySelectorAll(".tab").forEach((t) => (t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $("flow").hidden = t.dataset.tab !== "flow"; $("evalpane").hidden = t.dataset.tab !== "eval";
  if (t.dataset.tab === "eval") {
    const e = await (await fetch("/api/eval")).json();
    const tbl = (rows) => "<table><tr><th>class</th><th>precision</th><th>recall</th><th>tp / fp / fn</th></tr>" + rows.map((c) => `<tr><td>${c.name}</td><td>${c.precision.toFixed(2)}</td><td>${c.recall.toFixed(2)}</td><td>${c.tp} / ${c.fp} / ${c.fn}</td></tr>`).join("") + "</table>";
    $("evalout").innerHTML = `<h3>Scope-fact detection</h3>${tbl(e.gaps)}<h3>Review rules</h3>${tbl(e.review)}<p><b>Regression gate: <span class="${e.pass ? "ok" : "bad"}">${e.pass ? "PASS" : "FAIL"}</span></b></p>`;
  }
}));
init();
