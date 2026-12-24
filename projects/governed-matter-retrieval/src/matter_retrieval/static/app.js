const $ = (id) => document.getElementById(id);
const session = sessionStorage.sid || (sessionStorage.sid = crypto.randomUUID());
let snapshot = "before_delivery";

const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};

async function api(path, body) {
  const r = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Session": session },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`The request failed (${r.status}).`);
  return r.json();
}

function table(node, heads, rows) {
  node.replaceChildren();
  const h = node.insertRow();
  heads.forEach((t) => h.append(el("th", t)));
  rows.forEach(({ cells, cls }) => {
    const tr = node.insertRow();
    if (cls) tr.className = cls;
    cells.forEach((c) => {
      const td = tr.insertCell();
      if (c instanceof Node) td.append(c); else td.textContent = c;
    });
  });
}

async function ask() {
  const r = await api("/api/ask", {
    question: $("q").value, role: $("role").value, mode: $("mode").value,
    chunking: $("chunking").value, snapshot, include_superseded: $("superseded").checked,
  });
  $("summary").textContent = `${r.passages.length} passages from ${r.readable} readable documents. ` +
    `${r.withheld} documents were withheld from this role before ranking. Audit hash ${r.audit_hash.slice(0, 12)}.`;
  $("passages").replaceChildren(...r.passages.map((p, i) => {
    const card = el("article", undefined, "card");
    card.append(el("strong", `${i + 1}. ${p.doc_id} · ${p.title}`), el("p", p.text));
    const tags = el("div");
    if (p.privilege !== "none") tags.append(el("span", p.privilege, "tag bad"));
    if (p.confidentiality !== "standard") tags.append(el("span", p.confidentiality, "tag"));
    if (p.superseded_by) tags.append(el("span", `superseded by ${p.superseded_by}`, "tag bad"));
    if (p.stale) tags.append(el("span", "source has a newer delivery not yet ingested", "tag warn"));
    const ranks = Object.entries(p.ranks).map(([k, v]) => `${k} #${v}`).join(", ");
    card.append(tags, el("div",
      `${p.source_system} · ${p.custodian} · ${p.dated} · chunk ${p.chunk + 1} · sha256 ${p.sha256.slice(0, 12)} · ranked by ${ranks}`, "meta"));
    return card;
  }));
  const m = r.memory;
  const block = (title, lines) => {
    const d = el("div", undefined, "card");
    d.append(el("strong", title), ...lines.map((l) => el("p", l)));
    return d;
  };
  $("memory").replaceChildren(
    block("Working: this request's context", [`${m.working.passages} passages, ${m.working.words} words`]),
    block("Episodic: earlier questions in this tab", m.episodic.length ? m.episodic : ["None yet"]),
    block("Semantic: entities linked from the question",
      m.semantic.length ? m.semantic.map((f) => `${f.entity} (${f.kind}): ${f.documents.join(", ") || "no readable document"}`) : ["None named in the question"]),
    block("Procedural: rules the retrieval obeyed", m.procedural),
  );
}

async function sources() {
  const r = await api(`/api/sources?snapshot=${snapshot}&role=${$("role").value}`);
  $("ingest").disabled = !r.pending_delivery;
  $("srcnote").textContent = `${r.documents.length} documents readable by this role, ${r.withheld} withheld. ` +
    (r.pending_delivery ? "The file share holds a newer delivery, so its passages are flagged stale." : "The late delivery is ingested.");
  table($("docs"), ["Document", "Title", "Source", "Custodian", "Dated", "Privilege", "Redacted", "State"],
    r.documents.map((d) => ({ cells: [d.doc_id, d.title, d.source_system, d.custodian, d.dated, d.privilege,
      d.redacted.join(", "), d.superseded_by ? `superseded by ${d.superseded_by}` : "current"] })));
  table($("quarantine"), ["Document", "Title", "Reason"],
    r.quarantine.length ? r.quarantine.map((q) => ({ cells: [q.doc_id, q.title, q.reasons.join("; ")] }))
      : [{ cells: ["", "Shown to the review attorney only", ""] }]);
  $("contract").textContent = JSON.stringify(r.contract, null, 2);
}

async function evaluation() {
  const r = await api("/api/evaluate");
  $("gatenote").textContent = `${r.passed ? "PASS" : "FAIL"}: ${r.questions} labelled questions, ` +
    `${r.passages_checked} returned passages checked across roles, modes and both deliveries.`;
  table($("gates"), ["Gate", "Value", "Rule", "Result"], r.gates.map((g) => ({
    cells: [g.check, g.value, g.rule, el("span", g.passed ? "pass" : "fail", `tag ${g.passed ? "good" : "bad"}`)] })));
  table($("table"), ["Chunking", "Retrieval", "Recall at 5", "Mean reciprocal rank", "Questions with a miss"],
    r.table.map((t) => ({
      cls: t.chunking === r.serving.chunking && t.mode === r.serving.mode ? "serving" : "",
      cells: [t.chunking, t.mode, t.recall.toFixed(3), t.mrr.toFixed(3), t.missed.length] })));
}

async function check() {
  const r = await api("/api/check", { draft: $("draft").value, role: $("role").value, snapshot });
  $("checknote").textContent = `${r.unsupported} of ${r.sentences.length} sentences are not supported.`;
  $("checked").replaceChildren(...r.sentences.map((s) => {
    const c = el("div", undefined, "card");
    c.append(el("span", s.problems.length ? "not supported" : "supported", `tag ${s.problems.length ? "bad" : "good"}`),
      el("span", `${s.sentence} ${s.cited.map((x) => `[${x}]`).join(" ")}`));
    if (s.problems.length) c.append(el("div", s.problems.join("; "), "meta"));
    return c;
  }));
}

function showLog(r) {
  $("chain").textContent = !r.entries.length ? "No requests yet." :
    r.broken_at ? `Chain broken at entry ${r.broken_at}: its content no longer matches its hash.` : "Chain verified.";
  table($("log"), ["#", "Time", "Action", "Role", "Detail", "Hash"], r.entries.map((e) => ({
    cells: [e.seq, e.at, e.action, e.role,
      e.question ? `${e.question} → ${e.returned.join(", ")}` : `${e.unsupported} unsupported`, e.hash.slice(0, 12)] })));
}
const audit = async () => showLog(await api("/api/audit"));

const tabs = { ask, sources, evaluate: evaluation, check: async () => {}, audit };
let current = "ask";
const run = (fn) => fn().catch((e) => { $("summary").textContent = e.message; });

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  current = b.dataset.tab;
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  Object.keys(tabs).forEach((t) => { $(t).hidden = t !== current; });
  run(tabs[current]);
}));
$("askform").addEventListener("submit", (e) => { e.preventDefault(); run(ask); });
["mode", "chunking", "superseded"].forEach((id) => $(id).addEventListener("change", () => run(ask)));
$("role").addEventListener("change", () => { $("checked").replaceChildren(); $("checknote").textContent = ""; run(tabs[current]); });
$("ingest").addEventListener("click", () => {
  snapshot = "after_delivery";
  $("delivery").textContent = "Late file-share delivery: ingested";
  run(sources);
});
$("runcheck").addEventListener("click", () => run(check));
$("reload").addEventListener("click", () => run(audit));
$("tamper").addEventListener("click", () => run(async () => showLog(await api("/api/audit/tamper", {}))));

["Why did the O-ring crack?", "Which serial numbers need the retrofit?", "Are we still allowed to delete old email or scrap parts?",
  "What exposure did counsel see in the Northfield shipment?"].forEach((t) => {
  const b = el("button", t);
  b.type = "button";
  b.addEventListener("click", () => { $("q").value = t; run(ask); });
  $("chips").append(b);
});

api("/api/meta").then((m) => {
  $("matter").textContent = `Matter ${m.matter.id}: ${m.matter.name}`;
  Object.entries(m.roles).forEach(([v, label]) => $("role").add(new Option(label, v)));
  return ask();
});
