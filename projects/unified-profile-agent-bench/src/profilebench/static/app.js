const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const post = async (url, body) => {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${url} answered ${r.status}`);
  return r.json();
};
const rules = () => [...document.querySelectorAll("#rules input:checked")].map((i) => i.value);

async function resolve() {
  const d = await post("/api/resolve", { rules: rules() });
  const s = d.score;
  const cell = (label, value, bad) => `<div class="${bad ? "bad" : ""}">${label}<b>${value}</b></div>`;
  $("score").innerHTML = cell("Source records", s.source_records) + cell("Unified individuals", s.unified_profiles) +
    cell("Consolidation", `${Math.round(s.consolidation_rate * 100)}%`) +
    cell("Match precision", `${Math.round(s.precision * 100)}%`, s.precision < 1) +
    cell("Match recall", `${Math.round(s.recall * 100)}%`) +
    cell("Profiles mixing two people", s.mixed_profiles, s.mixed_profiles > 0);
  $("profiles").innerHTML = d.profiles.map((p) => `<tr class="${p.mixed ? "bad" : ""}"><td>${esc(p.name)}<br><small>${p.id}${p.mixed ? " · two people merged" : ""}</small></td>` +
    `<td>${p.records.map((r) => `${r.id} ${esc(r.first)} ${esc(r.last)} <small>(${r.stream})</small>`).join("<br>")}<br><small>${p.rules.join(", ")}</small></td>` +
    `<td>$${p.lifetime_value.toFixed(0)}</td><td>${p.open_cases}</td></tr>`).join("");
  $("segment").innerHTML = d.segment.map((r) => `<div>${esc(r.name)}: $${r.lifetime_value.toFixed(0)}, ${r.open_cases} open</div>`).join("") || "No one qualifies.";
}

async function tests() {
  const d = await post("/api/tests", { rules: rules() });
  $("summary").textContent = `${d.passed} of ${d.total} passed`;
  $("tests").innerHTML = d.results.map((t) => `<tr class="${t.passed ? "" : "bad"}"><td>${t.id} ${esc(t.name)}</td>` +
    `<td>${t.passed ? '<span class="pass">Pass</span>' : `Fail: ${esc(t.why)}`}</td><td>${esc(t.answer)}</td></tr>`).join("");
}

async function ask() {
  const box = $("reply");
  box.hidden = false;
  box.textContent = "Working...";
  try {
    const d = await post("/api/agent", { rules: rules(), caller: $("caller").value, utterance: $("utterance").value });
    box.innerHTML = `<strong>${esc(d.answer)}</strong><small>${d.outcome === "handoff" ? "Handed to a rep" : "Answered"} · ${esc(d.wording)}</small>` +
      `<small>${d.trace.map(esc).join(" → ")}</small>` + d.chunks.map((c) => `<small>${c.chunk} score ${c.score}: ${esc(c.title)}</small>`).join("");
  } catch (e) {
    box.textContent = e.message;
  }
}

(async () => {
  const c = await (await fetch("/api/config")).json();
  $("rules").innerHTML = c.rules.map((r) => `<label><input type="checkbox" value="${r.id}" ${r.on ? "checked" : ""}> ${r.label}</label>`).join("");
  $("sql").textContent = `${c.insight_sql}\n${c.segment_sql}`;
  $("topics").innerHTML = c.topics.map((t) => `<p><strong>${t.name}</strong>: ${esc(t.instructions)}<br><small>Actions: ${t.actions.join(", ")}</small></p>`).join("");
  $("rules").onchange = async () => { $("reply").hidden = true; await resolve(); await tests(); };
  $("run").onclick = tests;
  $("ask").onclick = ask;
  await resolve();
})();
