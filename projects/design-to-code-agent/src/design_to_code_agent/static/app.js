const $ = (id) => document.getElementById(id);
const sid = localStorage.getItem("d2c-session") || (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2));
localStorage.setItem("d2c-session", sid);
let role = "designer";
let proposal = null;

async function api(path, body) {
  const r = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": sid },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || r.statusText);
  return data;
}

function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

function showState(s) {
  $("before").srcdoc = s.html;
  $("source").textContent = s.source;
  $("chain").innerHTML = `Hash chain: <b class="${s.chain_ok ? "ok" : "bad"}">${s.chain_ok ? "intact" : "BROKEN"}</b> · versions: ${s.versions}`;
  $("audit").innerHTML = s.audit.slice().reverse().map((e) =>
    `<li><b>#${e.seq} ${esc(e.kind)}</b> · ${esc(e.role)} · ${esc(e.at)}${e.prompt ? ` · “${esc(e.prompt)}”` : ""}` +
    `${e.planner ? ` · planner ${esc(e.planner)}/${esc(e.tier)}` : ""}` +
    `${e.ops ? `<br>${e.ops.map(esc).join("<br>")}` : ""}` +
    `${e.applied ? `<br>applied ${JSON.stringify(e.applied)} rejected ${JSON.stringify(e.rejected)}` : ""}` +
    `<br><span class="code">${esc(e.hash)}</span></li>`).join("");
}

function showDiff(lines) {
  $("diff").innerHTML = lines.length ? lines.map((l) => {
    const c = l.startsWith("+") && !l.startsWith("+++") ? "add" : l.startsWith("-") && !l.startsWith("---") ? "del" : l.startsWith("@@") ? "hunk" : "";
    return `<div class="${c}">${esc(l) || " "}</div>`;
  }).join("") : "No pending change.";
}

function showProposal(p) {
  proposal = p;
  const pl = $("planner");
  pl.hidden = false;
  pl.className = "planner " + p.planner.tier;
  pl.innerHTML = `<b>Planner:</b> ${esc(p.planner.kind)} · tier <span class="code">${esc(p.planner.tier)}</span><br>${esc(p.planner.label)}`;
  $("notes").hidden = !p.notes.length;
  $("notes").innerHTML = p.notes.map(esc).join("<br>");
  const ul = $("items");
  if (!p.items.length) ul.innerHTML = '<li class="empty">The agent proposed no operations (see the note above).</li>';
  else ul.innerHTML = p.items.map((i) => {
    const ok = i.status === "ok";
    return `<li class="${ok ? "" : "blocked"}"><input type="checkbox" data-i="${i.index}" ${ok && p.accept.includes(i.index) ? "checked" : ""} ${ok ? "" : "disabled"} aria-label="accept change ${i.index + 1}">` +
      `<div>${esc(i.summary)}${ok ? "" : `<small><b>Blocked (${esc(i.code)}):</b> ${esc(i.reason)}</small>`}</div></li>`;
  }).join("");
  ul.querySelectorAll("input").forEach((cb) => cb.addEventListener("change", refreshPreview));
  paintPreview(p);
  $("apply").disabled = !p.items.some((i) => i.status === "ok");
  $("discard").disabled = false;
}

function paintPreview(p) {
  $("before").srcdoc = p.before_html;
  $("after").srcdoc = p.after_html;
  showDiff(p.diff);
}

function ticked() { return [...document.querySelectorAll("#items input:checked")].map((c) => Number(c.dataset.i)); }

async function refreshPreview() {
  if (!proposal) return;
  paintPreview(await api(`/api/proposals/${proposal.id}/preview`, { accept: ticked() }));
}

async function decide(accept) {
  const out = await api(`/api/proposals/${proposal.id}/decide`, { accept });
  proposal = null;
  $("apply").disabled = true;
  $("discard").disabled = true;
  $("result").textContent = out.applied.length
    ? `Applied ${out.applied.length} change(s); ${out.skipped.length} skipped. Audit entry written.`
    : "Nothing applied. The rejection is in the audit log.";
  $("items").innerHTML = '<li class="empty">Decided.</li>';
  $("after").srcdoc = out.html;
  showState(out);
  showDiff([]);
}

async function ask() {
  const prompt = $("prompt").value.trim();
  if (prompt.length < 3) return;
  $("run").disabled = true;
  $("result").textContent = $("planner-mode").value === "auto" ? "Asking the model through the gateway. A small CPU model can take 20-40 s; answers from hosted free models are faster." : "Planning…";
  try {
    showProposal(await api("/api/propose", { prompt, role, planner: $("planner-mode").value }));
    $("result").textContent = "";
    refreshAudit();
  } catch (e) { $("result").textContent = e.message; }
  $("run").disabled = false;
}

async function refreshAudit() { showStateKeepPane(await api("/api/workspace")); }
function showStateKeepPane(s) {
  const keep = $("before").srcdoc;
  showState(s);
  if (proposal) $("before").srcdoc = keep;
}

function setRole(r) {
  role = r;
  $("seat-designer").classList.toggle("on", r === "designer");
  $("seat-engineer").classList.toggle("on", r === "engineer");
}

document.querySelectorAll(".seat button").forEach((b) => b.addEventListener("click", () => setRole(b.dataset.role)));
$("run").addEventListener("click", ask);
$("apply").addEventListener("click", () => decide(ticked()));
$("discard").addEventListener("click", () => decide([]));
$("undo").addEventListener("click", async () => {
  const out = await api("/api/undo", { role });
  proposal = null;
  $("result").textContent = out.undone ? "Last change undone." : "Nothing to undo.";
  $("after").srcdoc = out.html;
  showState(out);
  showDiff([]);
});
$("reset").addEventListener("click", async () => {
  const out = await api("/api/reset", { role });
  proposal = null;
  $("result").textContent = "Sample restored.";
  $("after").srcdoc = out.html;
  showState(out);
  showDiff([]);
});
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".tabs button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll(".tab").forEach((t) => { t.hidden = t.id !== "tab-" + b.dataset.tab; });
}));

function evalTable(rep) {
  const rows = Object.entries(rep.classes).map(([c, m]) => `<tr><td>${esc(c)}</td><td>${m.passed}/${m.n}</td><td>${m.accuracy.toFixed(3)}</td></tr>`).join("");
  const fails = rep.rows.filter((r) => !r.ok).map((r) => `<li>${esc(r.cls)}: ${esc(r.prompt)} → ${esc(JSON.stringify(r.applied))} ${esc(JSON.stringify(r.blocked))}</li>`).join("");
  const tiers = [...new Set(rep.rows.map((r) => r.planner + "/" + r.tier))].join(", ");
  return `<table><tr><th>class</th><th>passed</th><th>accuracy</th></tr>${rows}</table>` +
    `<p>Regression gate: <b class="${rep.gate.passed ? "ok" : "bad"}">${rep.gate.passed ? "PASS" : "FAIL"}</b> · planner/tier: ${esc(tiers)}</p>` +
    (fails ? `<p>Missed:</p><ul>${fails}</ul>` : "");
}
async function runEval(kind) {
  $("eval-out").textContent = kind === "gateway" ? "Running 3 prompts through the model; this can take a minute…" : "Running…";
  try { $("eval-out").innerHTML = evalTable(await api("/api/eval?planner_kind=" + kind)); }
  catch (e) { $("eval-out").textContent = e.message; }
}
$("eval-rules").addEventListener("click", () => runEval("rules"));
$("eval-gw").addEventListener("click", () => runEval("gateway"));

(async function init() {
  const s = await api("/api/workspace");
  showState(s);
  $("after").srcdoc = s.html;
  $("guided").innerHTML = s.guided.map((g, i) =>
    `<li><b>${esc(g.title)}</b>“${esc(g.prompt)}”<small>${esc(g.hint)}</small><br><button data-i="${i}">Use this prompt${g.role === "designer" ? "" : " (engineer)"}</button></li>`).join("");
  $("guided").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    const g = s.guided[Number(b.dataset.i)];
    $("prompt").value = g.prompt;
    setRole(g.role);
    ask();
  }));
})();
