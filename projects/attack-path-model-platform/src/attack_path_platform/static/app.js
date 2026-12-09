const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const table = (head, rows) =>
  `<div class="scroll"><table><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</table></div>`;
const mark = (ok, yes, no) => `<span class="${ok ? "good" : "bad"}">${ok ? yes : no}</span>`;

async function call(target, url, body, post) {
  target.innerHTML = "<p>Working. A small free model can take 20 seconds.</p>";
  try {
    const r = await fetch(url, post ? { method: "POST", headers: { "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined } : {});
    if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
    return await r.json();
  } catch (e) {
    target.innerHTML = `<p class="bad">Request failed: ${esc(e.message)}</p>`;
    throw e;
  }
}

const who = (d) => d.source === "model"
  ? `answered by the model ${esc(d.model)}${d.tier === "fallback" ? ` <span class="warn">(fallback tier: ${esc(d.tier_label || "small CPU model")})</span>` : ""}`
  : d.source === "abstained" ? "declined to guess, no model asked" : `answered by ${esc(d.source)}, not a model`;

const SAMPLES = [
  ["Domain controller", "kerberos 88 and ldap 389 open; forest root; smb 445"],
  ["CI server", "jenkins with open script console"],
  ["A hard one", "postgres 5432 in prod subnet, nightly backup job"],
  ["Not an asset", "quarterly marketing brochure pdf"],
];
for (const [name, text] of SAMPLES) {
  const b = document.createElement("button");
  b.textContent = name;
  b.onclick = () => { $("#banner").value = text; $("#classify").click(); };
  $("#samples").append(b);
}

$("#classify").onclick = async () => {
  const el = $("#classified");
  const d = await call(el, "/api/classify", { text: $("#banner").value }, true);
  el.innerHTML = `<p class="verdict"><b>${esc(d.label)}</b>: ${who(d)}</p><p>${esc(d.why)}. ${esc(d.model_note)}</p>` +
    table(["Nearest labelled asset", "Label", "Similarity", "Banner"], d.neighbours.map((n) => [esc(n.id), esc(n.label), n.similarity, esc(n.text)]));
};

$("#registry").onclick = async () => {
  const el = $("#models");
  const d = await call(el, "/api/registry");
  el.innerHTML = table(["Version", "Offline AUC", "Replay AUC", "Gates", "Decision", "Lineage"], d.map((m) => [
    `<b>${m.version}</b><br>${esc(m.note)}`, m.offline.auc, m.replay.auc,
    m.gates.map((g) => `${mark(g.ok, "pass", "FAIL")} ${esc(g.gate)}: ${g.value} (${esc(g.limit)})`).join("<br>"),
    mark(m.passed, "released", "blocked"),
    `join: ${esc(m.join)}<br>data ${m.data_hash}<br>artifact ${m.artifact}`]));
};

for (const b of document.querySelectorAll("[data-canary]")) b.onclick = async () => {
  const el = $("#canary");
  const d = await call(el, "/api/canary", { candidate: b.dataset.canary }, true);
  el.innerHTML = `<p class="verdict">${esc(d.candidate.version)}: ${mark(d.decision === "promotable", "promotable", "ROLLED BACK")}</p><p>${esc(d.why)}</p>` +
    table(["Model", "AUC on canary paths", "Brier (lower is better)"], [d.champion, d.candidate].map((m) => [m.version, m.auc, m.brier])) +
    `<p>${d.canary_requests} of ${d.requests} requests went to the candidate. ${d.microseconds_per_score} microseconds per score in process.</p>`;
};

for (const b of document.querySelectorAll("[data-night]")) b.onclick = async () => {
  const el = $("#night"), tri = $("#triage");
  tri.innerHTML = "";
  const d = await call(el, `/api/nightly/${b.dataset.night}`);
  el.innerHTML = `<p class="verdict">${esc(d.title)}: ${mark(d.action === "publish", "scores published", "batch QUARANTINED")}</p><p>${esc(d.reason)}</p>` +
    table(["Feature", "Source", "PSI", "Training mean", "Batch mean", "Out of range", "Stale", "Status"], d.features.map((f) => [
      f.feature, f.owner, f.psi, f.train_mean, f.batch_mean, f.out_of_range, f.stale,
      `<span class="${f.status === "ok" ? "good" : f.status === "drift" ? "warn" : "bad"}">${f.status}</span>`])) +
    (d.top_paths.length ? "<p>Highest-risk paths from v2:</p>" + table(["Path", "Score", "Main drivers"], d.top_paths.map((p) => [p.path, p.score, p.drivers.join(", ")])) : "") +
    `<p>Change log: ${d.changes.map((c) => `${c[0]} ${esc(c[1])}`).join(" | ")}</p>`;
  const t = await call(tri, `/api/triage/${b.dataset.night}`, null, true);
  tri.innerHTML = `<p class="verdict">Triage: <b>${esc(t.verdict.replace("_", " "))}</b>${t.change ? `, cause ${esc(t.change)}` : ""}: ${who(t)}</p><p>${esc(t.why)}. ${esc(t.model_note)}</p>`;
};

$("#eval").onclick = async () => {
  const el = $("#evalout");
  const d = await call(el, "/api/eval");
  el.innerHTML = `<p class="verdict">Regression gate: ${mark(d.passed, "pass", "FAIL")}</p><p>Offline paths only (no model calls), so the numbers repeat exactly.</p>` +
    table(["Check", "Result"], Object.entries(d.checks).map(([k, v]) => [esc(k), mark(v, "pass", "FAIL")])) +
    table(["Asset class", "Correct", "Cases"], d.classes.map((c) => [c.class, c.correct, c.of])) +
    table(["Index cells probed", "Recall@5 vs exact", "Share of inventory scanned"], d.recall.map((r) => [r.probes, r.recall_at_5, r.scanned])) +
    table(["Batch", "Expected", "Got", "Cause expected", "Cause got"], d.drift.map((r) => [r.scenario, r.expected, r.got, r.change_expected || "-", r.change_got || "-"]));
};
