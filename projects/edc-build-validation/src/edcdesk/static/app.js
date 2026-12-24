const TABS = ["Build and validate", "Queries", "Lab file", "Amendment", "Access and snapshot"];
let S, tab = 0, lab = null, labText = null;
const visitor = sessionStorage.visitor || (sessionStorage.visitor = Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 12));
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pill = (cls, text) => `<span class="pill ${cls}">${esc(text)}</span>`;
const table = (head, rows) => `<div class="scroll"><table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;

async function call(name, body) {
  const options = { headers: { "X-Visitor": visitor, "Content-Type": "application/json" } };
  if (body) Object.assign(options, { method: "POST", body: JSON.stringify({ user: $("user").value || "dana", ...body }) });
  $("msg").textContent = "";
  try {
    const response = await fetch(`/api/${name}`, options);
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was not accepted.");
    S = body ? data.state : data;
    if (name === "load") lab = data.result;
    render();
  } catch (e) {
    $("msg").textContent = e.message;
  }
}

function build() {
  const results = S.checks.filter((c) => c.result);
  const failed = results.filter((c) => !c.result.ok).length;
  const cases = results.reduce((n, c) => n + c.result.cases.length, 0);
  const rows = S.checks.map((c) => {
    const r = c.result;
    const bad = r ? r.cases.filter((k) => !k.ok) : [];
    const verdict = !r ? pill("", "not run") : r.ok ? pill("ok", `${r.cases.length} of ${r.cases.length} passed`)
      : pill("bad", `${bad.length} failed`) + bad.map((k) => `<p>${esc(k.case)}: ${k.expected ? "a query was expected, none fired" : "no query expected, one fired"}</p>`).join("")
        + `<button class="ghost" data-act="rebuild" data-check="${c.id}">Reprogram ${c.id}</button>`;
    return [`<b>${c.id}</b><br>${esc(c.form)}`, `${esc(c.text)}<br><code>${esc(c.sql)}</code>`, verdict];
  });
  return `<h2>Edit checks: written rule, programmed SQL, validation result</h2>
    <p>Each test record comes from the written rule, not from the SQL, so a programming slip shows as a failed case.</p>
    <div class="row"><button data-act="validate">Run validation</button><button data-act="golive">Sign off and go live</button>
    ${S.validated ? pill(failed ? "bad" : "ok", failed ? `${failed} checks fail` : `all ${cases} test cases pass`) : ""}</div><p></p>
    ${table(["Check", "Written rule and SQL", "Validation"], rows)}`;
}

function queries() {
  if (!S.live) return `<h2>Queries</h2><p>No study data is checked until the build is signed off on the first tab.</p>`;
  const rows = S.queries.map((q) => {
    let act = esc(q.answer);
    if (q.status === "Open") act = `<div class="row"><input id="v-${q.id}" placeholder="corrected value" aria-label="Corrected value for ${q.id}"><input id="r-${q.id}" placeholder="reason" aria-label="Reason for ${q.id}"><button data-act="answer" data-query="${q.id}">Answer</button></div>`;
    if (q.status === "Answered") act += ` <button class="ghost" data-act="close" data-query="${q.id}">Close</button>`;
    return [q.id, esc(q.subject), `${esc(q.source)}<br><code>${esc(q.form)}.${esc(q.field)}</code>`, esc(q.text), pill(q.status === "Closed" ? "ok" : q.status === "Open" ? "bad" : "warn", q.status), act];
  });
  return `<h2>Query metrics by site</h2>
    ${table(["Site", "Raised", "Open", "Answered", "Closed", "Median age, days (unclosed)"], S.metrics.map((m) => [m.site, m.total, m.open, m.answered, m.closed, m.median_age]))}
    <h2>Queries</h2><p>Sign in as the site coordinator for the subject's site to answer. Sign in as the data manager to close.</p>
    ${table(["Query", "Subject", "Raised by", "Rule", "Status", "Response"], rows)}`;
}

function labTab() {
  const report = !lab ? "" : `<h2>Load report</h2><p>${pill("ok", `${lab.loaded} rows loaded`)} ${pill("bad", `${lab.rejected} rejected`)} ${pill("warn", `${lab.queries_raised.length} reconciliation queries raised`)}</p>
    ${table(["Line", "Subject", "Recorded on", "Longest AF, s", "Result"], lab.rows.map((r) => [r.line, esc(r.subject), esc(r.recorded_on), esc(r.seconds), r.loaded ? pill("ok", "loaded") : pill("bad", r.problem)]))}
    ${lab.queries_raised.length ? `<p>Queried against the follow-up form: ${lab.queries_raised.map(esc).join(", ")}.</p>` : ""}`;
  return `<h2>Core lab ECG file (not a CRF form)</h2>
    <p>Rows are checked before loading. A loaded episode of 30 seconds or more is reconciled against the recurrence answer on the form.</p>
    <textarea id="labtext" rows="11" aria-label="ECG file">${esc(labText ?? S.lab_file)}</textarea>
    <p><button data-act="load">Check and load file</button></p>${report}`;
}

function amendment() {
  const a = S.impact;
  const list = (ids) => ids.length ? ids.map(esc).join(", ") : "none";
  const impact = a.applied ? `<p>${pill("ok", "applied and revalidated")} The new queries are on the Queries tab.</p>` : `<h2>Impact on the live database, measured on the entered data</h2>
    ${table(["Check", "Form", "New queries", "No longer queried", "Test cases"], a.checks.map((c) => [`<b>${c.check}</b><br><code>${esc(c.sql)}</code>`, esc(c.form), list(c.new_hits), list(c.cleared), c.test_cases]))}
    <p>Migration: <code>${esc(a.migration)}</code></p>`;
  return `<h2>${esc(a.id)}</h2><ul>${a.text.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
    <button data-act="amend">Apply amendment</button>${impact}
    <h2>Can each endpoint be captured?</h2>
    ${table(["Endpoint", "Fields", "Database today"], a.endpoints.map((e) => [esc(e.name), `<code>${e.fields.map(esc).join(", ")}</code>`, e.missing.length ? pill("bad", `missing ${e.missing.join(", ")}`) : pill("ok", "captured")]))}`;
}

function access() {
  const actions = Object.keys(S.actions);
  const matrix = Object.entries(S.roles).map(([role, can]) => [esc(role), ...actions.map((a) => can.includes(a) ? pill("ok", "yes") : "no")]);
  const snap = S.snapshot ? `<p>${pill("ok", `${S.snapshot.rows} values frozen`)} ${pill(S.snapshot.open_queries ? "warn" : "ok", `${S.snapshot.open_queries} queries not closed`)}</p>
    <p>SHA-256 <code>${esc(S.snapshot.sha256)}</code></p><p><a href="/api/transfer-file?visitor=${encodeURIComponent(visitor)}">Download the transfer file (CSV)</a></p>` : "";
  return `<h2>Snapshot and transfer file</h2><button data-act="snapshot">Take snapshot</button>${snap}
    <h2>Audit trail</h2><p>${pill(S.audit_intact ? "ok" : "bad", S.audit_intact ? "hash chain verifies" : "hash chain broken")} ${S.audit.length} entries</p>
    ${S.audit.length ? table(["#", "Who", "What", "Old", "New", "Reason", "Hash"], [...S.audit].reverse().map((e) => [e.n, esc(e.who), esc(e.what), `<code>${esc(e.old)}</code>`, `<code>${esc(e.new)}</code>`, esc(e.reason), `<code>${e.hash.slice(0, 10)}</code>`])) : "<p>Nothing recorded yet.</p>"}
    <h2>Roles and permissions</h2>${table(["Role", ...actions.map((a) => esc(S.actions[a]))], matrix)}
    <h2>Users and sites</h2>${table(["User", "Role", "Site"], Object.values(S.users).map((u) => [esc(u.name), esc(u.role), u.site ?? "all"]))}`;
}

function render() {
  if (!$("user").options.length) {
    $("user").innerHTML = Object.entries(S.users).map(([id, u]) => `<option value="${id}">${esc(u.name)}, ${esc(u.role)}${u.site ? `, site ${u.site}` : ""}</option>`).join("");
    $("user").value = "dana";
  }
  $("study").textContent = `Study ${S.study}. Study date ${S.today}.`;
  $("status").className = `pill ${S.live ? "ok" : "warn"}`;
  $("status").textContent = S.live ? (S.amended ? "Live, amendment 2" : "Live") : "Draft build, not signed off";
  const open = S.queries.filter((q) => q.status !== "Closed").length;
  $("tabs").innerHTML = TABS.map((t, i) => `<button class="${i === tab ? "on" : ""}" data-tab="${i}">${t}${i === 1 && open ? ` (${open})` : ""}</button>`).join("");
  $("main").innerHTML = [build, queries, labTab, amendment, access][tab]();
}

document.addEventListener("click", (event) => {
  const el = event.target.closest("button");
  if (!el) return;
  if (el.dataset.tab) { tab = Number(el.dataset.tab); $("msg").textContent = ""; render(); return; }
  if (el.id === "reset") { lab = labText = null; tab = 0; $("user").value = "dana"; call("reset", {}); return; }
  const { act, check, query } = el.dataset;
  if (!act) return;
  const body = {};
  if (check) body.check = check;
  if (query) body.query = query;
  if (act === "answer") Object.assign(body, { value: $(`v-${query}`).value, reason: $(`r-${query}`).value });
  if (act === "load") body.text = labText = $("labtext").value;
  call(act, body);
});
call("state");
