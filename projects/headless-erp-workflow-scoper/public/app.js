const sid = localStorage.sid || (localStorage.sid = Math.random().toString(36).slice(2));
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = async (path, body) => {
  const r = await fetch("/api/" + path, { method: body ? "POST" : "GET", headers: { "x-session": sid, "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
const usd = (n) => "$" + Number(n).toLocaleString("en-US");
let state, heldFirst = null;

async function init() {
  state = await api("state");
  $("#samples").innerHTML = state.samples.map((s) => `<label class="scn"><input type="radio" name="sm" value="${s.id}"><div><b>${esc(s.title)}</b><br><small>${esc(s.ask)}</small></div></label>`).join("");
  document.querySelectorAll("input[name=sm]").forEach((el) => el.onchange = () => { $("#ask").value = state.samples.find((s) => s.id === el.value).ask; });
  $("#query").value = state.query;
  if (!state.llm) { $("#useModel").checked = false; $("#useModel").disabled = true; }
}

$("#scope").onclick = async () => {
  const b = $("#scope"); b.disabled = true; b.textContent = "Scoping...";
  try {
    const r = await api("scope", { ask: $("#ask").value, useModel: $("#useModel").checked });
    const m = r.model;
    $("#tier").innerHTML = !m ? `<p class="hint">Code parser only; the model was not used.</p>`
      : m.error ? `<p class="warn">Model unavailable (${esc(m.error)}); showing the code parser's rules.</p>`
      : `<p class="hint">Model tier: <b>${esc(m.tier)}</b>${m.tier !== "free" ? ` (${esc(m.label || "a smaller fallback model answered")})` : ""}. ${m.accepted ? m.accepted + " of its rule lines passed validation." : "None of its lines passed validation, so only the code parser's rules are used."}</p><details><summary>Raw model reply</summary><pre>${esc(m.raw)}</pre></details>`;
    $("#rules").innerHTML = "<tr><th>#</th><th>Rule</th><th>Found by</th><th>Evidence</th></tr>" +
      (r.lines.map((l, i) => `<tr><td>${i}</td><td><code>${esc(l)}</code></td><td><span class="tag">${r.rules[i].source}</span></td><td>${esc(r.rules[i].evidence)}</td></tr>`).join("") || `<tr><td colspan="4"><i>No rule found. The ask is too vague to act on; nothing was guessed.</i></td></tr>`);
    $("#rejected").innerHTML = r.rejected.length ? "<h3>Rejected model lines</h3><ul>" + r.rejected.map((x) => `<li><code>${esc(x.line)}</code>: ${esc(x.reason)}</li>`).join("") + "</ul>" : "";
    $("#questions").innerHTML = r.questions.length ? "<h3>Questions to ask the customer</h3><ul>" + r.questions.map((q) => `<li>${esc(q)}</li>`).join("") + "</ul>" : "";
    $("#outcomes").innerHTML = "<tr><th>Order</th><th>Customer</th><th>Channel</th><th>Total</th><th>Status</th><th>Effects</th></tr>" +
      r.outcomes.map((o) => `<tr><td>${o.id}</td><td>${esc(o.customer)}</td><td>${o.channel} ${o.country}</td><td class="num">${usd(o.total)}</td><td><span class="badge ${o.status === "on hold" ? "warn" : ""}">${o.status}</span></td><td>${o.effects.map((e) => esc(e.detail)).join("<br>") || "-"}</td></tr>`).join("");
    $("#fit").innerHTML = "<tr><th>Rule</th><th>Module</th><th>Note</th></tr>" +
      r.fit.map((f) => `<tr><td>${f.rule}</td><td>${f.module ? esc(f.module.name) : "<i>none</i>"}</td><td>${esc(f.note)}</td></tr>`).join("");
    heldFirst = r.outcomes.find((o) => o.status === "on hold")?.id ?? null;
    $("#approve").disabled = !heldFirst;
    for (const id of ["scoped", "applied", "gql", "prod"]) $("#" + id).hidden = false;
  } catch (e) { alert(e.message); }
  b.disabled = false; b.textContent = "Scope it";
};

const runQuery = async (query) => {
  const r = await api("graphql", { query });
  $("#gqlout").textContent = JSON.stringify(r, null, 2);
  return r;
};
$("#runq").onclick = () => runQuery($("#query").value);
$("#approve").onclick = async () => {
  if (!heldFirst) return;
  await runQuery(`mutation { decideHold(orderId: "${heldFirst}", approve: true) { id status effects { action detail } } }`);
  heldFirst = null; $("#approve").disabled = true;
};

document.querySelectorAll(".tab").forEach((t) => t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $("#flow").hidden = t.dataset.tab !== "flow"; $("#eval").hidden = t.dataset.tab !== "eval";
  if (t.dataset.tab === "eval") {
    const r = await api("eval");
    $("#evalClasses").innerHTML = "<tr><th>Action</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>F1</th></tr>" +
      r.classes.map((c) => `<tr><td>${c.action}</td><td>${c.tp}</td><td>${c.fp}</td><td>${c.fn}</td><td>${c.p.toFixed(2)}</td><td>${c.r.toFixed(2)}</td><td>${c.f1.toFixed(2)}</td></tr>`).join("");
    $("#evalF1").textContent = `Overall F1 ${r.f1.toFixed(3)} (gate 0.80; the misses are phrasings only the model path covers).`;
    $("#evalModel").innerHTML = "<tr><th>Scripted model reply</th><th>Accepted</th><th>Rejected</th><th>Result</th></tr>" +
      r.model.map((m) => `<tr><td>${esc(m.name)}</td><td>${m.accepted}</td><td>${m.rejected}</td><td>${m.pass ? "ok" : "FAIL"}</td></tr>`).join("");
  }
});
init();
