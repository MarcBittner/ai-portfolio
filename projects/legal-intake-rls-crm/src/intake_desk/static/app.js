"use strict";
const $ = (s, r = document) => r.querySelector(s);
const h = (tag, attrs, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat(3)) { if (c == null || c === false) continue; e.append(c.nodeType ? c : document.createTextNode(String(c))); }
  return e;
};
const S = { users: [], uid: null, tab: "start", lead: null, stage: "", q: "", offset: 0, mode: "batched", walk: {}, perf: {}, last: {} };
const TABS = [["start", "Start here"], ["pipeline", "Pipeline"], ["isolation", "Isolation"], ["perf", "Performance"], ["migrations", "Migrations"], ["traces", "Traces"], ["eval", "Eval"]];
const fmt = (n, d = 1) => (n == null ? "-" : Number(n).toLocaleString(undefined, { maximumFractionDigits: d }));
const ago = (iso) => { const s = (Date.now() - new Date(iso)) / 1000; return s < 90 ? "just now" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 172800 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " d ago"; };
function toast(m) { const t = $("#toast"); t.textContent = m; t.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("on"), 3200); }
async function api(path, opts = {}) {
  const r = await fetch(path, { ...opts, headers: { "content-type": "application/json", "X-User": S.uid, ...(opts.headers || {}) }, body: opts.body ? JSON.stringify(opts.body) : undefined });
  let data = null; try { data = await r.json(); } catch (e) { data = null; }
  return { ok: r.ok, status: r.status, data, trace: r.headers.get("X-Trace-Id") };
}
const busy = (el, msg) => { el.replaceChildren(h("span", { class: "muted" }, h("span", { class: "spin" }), msg)); };
const pill = (t, c = "") => h("span", { class: "badge " + c }, t);
const stageBadge = (s) => pill(s, { new: "info", review: "warn", contacted: "ok", retained: "ok", declined: "" }[s] || "");
const me = () => S.users.find((u) => u.id === S.uid);

function redactedNodes(text) {
  return text.split(/(\[[A-Z_]+\])/).map((p) => (/^\[[A-Z_]+\]$/.test(p) ? h("span", { class: "redact" }, p) : p));
}

/* ---------- shell ---------- */
async function boot() {
  for (let i = 0; i < 60; i++) {
    const r = await fetch("/api/users"); if (r.ok) { S.users = await r.json(); break; }
    await new Promise((x) => setTimeout(x, 1000));
  }
  S.uid = localStorage.getItem("intake-user");
  if (!me()) S.uid = S.users.find((u) => u.slug === "harbor" && u.role === "admin").id;
  const sel = $("#who");
  let grp = null, last = "";
  for (const u of S.users) {
    if (u.firm !== last) { grp = h("optgroup", { label: u.firm }); sel.append(grp); last = u.firm; }
    grp.append(h("option", { value: u.id }, `${u.name} (${u.role})`));
  }
  sel.value = S.uid;
  sel.onchange = () => { const prev = me(); S.uid = sel.value; localStorage.setItem("intake-user", S.uid); if (me().slug !== prev.slug) { S.lead = null; S.offset = 0; } show(S.tab); };
  const nav = $("#tabs");
  nav.append(...TABS.map(([id, label]) => h("button", { role: "tab", "data-tab": id, "aria-selected": "false", onclick: () => show(id) }, label)));
  window.addEventListener("hashchange", () => show(location.hash.slice(1) || "start"));
  show(location.hash.slice(1) || "start");
}
async function show(tab) {
  if (!TABS.some((t) => t[0] === tab)) tab = "start";
  S.tab = tab; history.replaceState(null, "", "#" + tab);
  document.querySelectorAll("#tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
  const main = $("#main"); main.replaceChildren();
  await ({ start: viewStart, pipeline: viewPipeline, isolation: viewIsolation, perf: viewPerf, migrations: viewMigrations, traces: viewTraces, eval: viewEval })[tab](main);
}

/* ---------- start ---------- */
async function viewStart(main) {
  const o = (await api("/api/overview")).data;
  const walk = [
    ["Meet the pipeline", "Open the board for " + o.me.firm + ". Three firms share one database; you see only your own.", () => go("pipeline")],
    ["Run the intake agent on a real message", "Opens Dana Whitfield's collision inquiry. The agent redacts it, applies the filing-window and conflict rules, retrieves the firm playbook and drafts a reply.", () => openGuided("clean", true)],
    ["Hit a conflict gate", "A second lead is against a party the firm already represents. Try to approve it, then see who is allowed to clear it.", () => openGuided("conflict", true)],
    ["Try to cross the wall", "Sixteen probes run as real database roles: other firms' rows, forged identities, audit tampering, a read-only user trying to write.", () => go("isolation")],
    ["Fix a slow query with a live migration", "The lead timeline scans 300,000 rows. Apply migration 0004 while reads and writes keep running and compare the plans.", () => go("perf")],
    ["Follow one request", "Open the trace of a failing write: every SQL statement, its time, and the policy that said no.", () => go("traces")],
  ];
  const stats = [["Leads", o.database.leads], ["Touchpoints", o.database.activities], ["RLS policies", o.database.policies], ["Migrations applied", o.database.migrations + " of 5"], ["API p50 / p95", `${o.requests.p50} / ${o.requests.p95} ms`]];
  main.append(
    h("div", { class: "card hero" },
      h("h1", {}, "A legal-intake CRM where the database, not the UI, keeps firms apart."),
      h("p", {}, "Three fictional law firms share one PostgreSQL database. Inbound messages from people hurt in a crash, denied by an insurer or harmed in a hospital arrive as leads. An intake agent strips identifiers, applies filing-deadline and conflict rules written as code, drafts a reply from the firm's own playbook, and waits for a person to approve it."),
      h("p", { class: "row chips" }, h("span", {}, o.postgres), h("span", {}, "row-level security on 9 tables"), h("span", {}, "signed identity checked in the database"), h("span", {}, "migrations with checksums"), h("span", {}, "EXPLAIN ANALYZE on live data"), h("span", {}, "per-request traces"))),
    h("div", { class: "grid g5", style: "margin-bottom:14px" }, stats.map(([k, v]) => h("div", { class: "stat" }, h("b", {}, typeof v === "number" ? fmt(v, 0) : v), h("span", {}, k)))),
    h("div", { class: "split start" },
      h("div", { class: "card" }, h("h2", {}, "Guided walk (about three minutes)"),
        h("ol", { class: "steps" }, walk.map(([t, d, fn], i) => h("li", { id: "walk" + (i + 1), class: S.walk[i] ? "done" : "" }, h("div", { class: "t" }, h("b", {}, t), h("span", { class: "muted small" }, d)),
          h("button", { class: "btn sm", onclick: async () => { S.walk[i] = true; await fn(); } }, "Go"))))),
      h("div", { class: "card" }, h("h2", {}, "Why this fits the Founding Engineer role"),
        h("table", {}, h("tbody", {}, [
          ["Relational databases: migrations, RLS, permissioning, schema design", "Isolation and Migrations tabs: policies, triggers, expand/contract, drift check"],
          ["Postgres or Supabase", "Real PostgreSQL; the identity function plays the part of auth.uid()"],
          ["Edge-case latency in frontend and backend", "Performance and Traces tabs: seq scan to index, per-row policy cost, N+1"],
          ["RAG, LLMs, agentic systems", "Pipeline: retrieval from the playbook, model rewrite that code validates"],
          ["Legal data, insurance claims, upset consumers", "Seeded firms: injury, consumer rights, medical claims"],
          ["Ship fast, refactor hard", "26 tests; every schema change is a checked migration"],
        ].map(([a, b]) => h("tr", {}, h("td", {}, h("b", {}, a)), h("td", { class: "muted" }, b))))),
        h("p", { class: "small muted" }, "Not in this demo: Next.js, Vercel or Cloudflare Workers. The API is a stateless Python service with a connection pool; the README covers what changes on a serverless runtime."))),
  );
}
const go = (t) => show(t);
async function openGuided(key, run) {
  const o = (await api("/api/overview")).data;
  S.lead = o.guided[key]; S.autorun = run ? key : null; S.stage = ""; S.q = ""; S.offset = 0;
  await show("pipeline");
}

/* ---------- pipeline ---------- */
async function viewPipeline(main) {
  const o = (await api("/api/overview")).data;
  const board = Object.fromEntries(o.board.map((b) => [b.stage, b.n]));
  const total = o.visible_leads;
  const left = h("div", {}), right = h("div", { id: "detail" });
  main.append(
    h("div", { class: "row spread", style: "margin-bottom:10px" },
      h("div", {}, h("h2", { style: "margin:0" }, o.me.firm), h("span", { class: "muted small" }, `${o.me.name}, ${o.me.role}. ${fmt(total, 0)} leads visible to you; the other firms' rows do not exist as far as this session can tell.`)),
      h("button", { class: "btn sec sm", id: "newbtn", onclick: () => newLeadForm(right) }, "New inbound lead")),
    h("div", { class: "split" }, left, right));
  const chips = h("div", { class: "row", style: "margin-bottom:8px" });
  for (const st of ["", "new", "review", "contacted", "retained", "declined"]) {
    chips.append(h("button", { class: "chip", "aria-pressed": String(S.stage === st), onclick: () => { S.stage = st; S.offset = 0; show("pipeline"); } }, (st || "all") + " " + fmt(st ? board[st] || 0 : total, 0)));
  }
  const search = h("input", { type: "search", placeholder: "search names and messages", value: S.q, "aria-label": "Search leads", onkeydown: (e) => { if (e.key === "Enter") { S.q = e.target.value; S.offset = 0; show("pipeline"); } } });
  const modeSel = h("select", { "aria-label": "Load mode", onchange: (e) => { S.mode = e.target.value; show("pipeline"); } },
    h("option", { value: "batched" }, "one joined query"), h("option", { value: "naive" }, "one query per row (N+1)"));
  modeSel.value = S.mode;
  const tbl = h("div", { class: "card flat" }), info = h("div", { class: "small muted", id: "listinfo", style: "padding:8px 12px" });
  left.append(chips, h("div", { class: "row", style: "margin-bottom:8px" }, search, modeSel), tbl, info);
  busy(tbl, "Loading leads");
  const qs = new URLSearchParams({ limit: 14, offset: S.offset, mode: S.mode }); if (S.stage) qs.set("stage", S.stage); if (S.q) qs.set("q", S.q);
  const r = await api("/api/leads?" + qs);
  const rows = r.data.rows;
  tbl.replaceChildren(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Lead", "Type", "Stage", "Score", "Filed"].map((c) => h("th", {}, c)))),
    h("tbody", {}, rows.map((l) => h("tr", { class: "click" + (S.lead === l.id ? " sel" : ""), "data-lead": l.id, onclick: () => { S.lead = l.id; S.autorun = null; show("pipeline"); } },
      h("td", {}, h("b", {}, l.name), l.conflict_status === "flagged" ? [" ", pill("conflict", "bad")] : "", l.priority ? [" ", pill("P" + l.priority)] : ""),
      h("td", {}, l.case_type || h("span", { class: "muted" }, l.stage === "new" ? "not analysed" : "unclear")), h("td", {}, stageBadge(l.stage), l.draft_status === "pending" ? [" ", pill("draft", "warn")] : ""),
      h("td", {}, l.score ?? "-"), h("td", { class: "muted" }, ago(l.created_at))))))));
  const pager = h("div", { class: "row spread", style: "padding:0 12px 10px" },
    h("button", { class: "btn sec sm", disabled: S.offset === 0, onclick: () => { S.offset = Math.max(0, S.offset - 14); show("pipeline"); } }, "Previous"),
    h("span", { class: "small muted" }, `${S.offset + 1} to ${S.offset + rows.length} of ${fmt(r.data.total, 0)}`),
    h("button", { class: "btn sec sm", disabled: S.offset + 14 >= r.data.total, onclick: () => { S.offset += 14; show("pipeline"); } }, "Next"));
  tbl.append(pager);
  if (r.trace) { const t = await (await fetch("/api/traces/" + r.trace)).json(); info.replaceChildren(`This page: ${t.sql} SQL statements, ${t.ms} ms on the server. `, h("a", { href: "#traces", onclick: () => { S.last.openTrace = r.trace; } }, "open the trace")); }
  if (S.lead) await leadDetail(right, S.lead); else right.append(h("div", { class: "card muted" }, "Pick a lead to see its message, what the agent concludes and the drafted reply."));
}
function newLeadForm(box) {
  const f = { name: h("input", { type: "text", value: "Riley Navarro", "aria-label": "Name" }), email: h("input", { type: "text", value: "riley.navarro@example.com", "aria-label": "Email" }), phone: h("input", { type: "text", value: "415-555-0188", "aria-label": "Phone" }),
    message: h("textarea", { "aria-label": "Message" }, "A delivery driver rear-ended me on the I-880 last week and my car was totaled. I went to the emergency room with neck pain. I have photos and the police report. Call me at 415-555-0188.") };
  box.replaceChildren(h("div", { class: "card" }, h("h3", {}, "New inbound lead"), h("p", { class: "small muted" }, "Paste your own synthetic message. Do not enter real personal information."),
    h("div", { class: "grid g3" }, f.name, f.email, f.phone), h("div", { style: "margin-top:8px" }, f.message),
    h("div", { class: "row", style: "margin-top:8px" }, h("button", { class: "btn", id: "createlead", onclick: async () => {
      const r = await api("/api/leads", { method: "POST", body: { name: f.name.value, email: f.email.value, phone: f.phone.value, message: f.message.value } });
      if (!r.ok) return toast(r.data?.error || "Your role cannot create leads (row-level security)"); S.lead = r.data.id; S.autorun = null; toast("Lead created"); show("pipeline");
    } }, "Create lead"))));
}
async function leadDetail(box, id) {
  busy(box, "Loading lead");
  const r = await api("/api/leads/" + id);
  if (!r.ok) { box.replaceChildren(h("div", { class: "card" }, h("b", {}, "Not found."), " This id does not exist, or it belongs to another firm. The two cases look identical on purpose.")); return; }
  const d = r.data, L = d.lead, role = d.me.role;
  const out = h("div", {});
  const head = h("div", { class: "card" },
    h("div", { class: "row spread" }, h("h2", { style: "margin:0" }, L.name), h("div", { class: "row" }, stageBadge(L.stage), L.priority ? pill("P" + L.priority) : null, L.conflict_status !== "none" ? pill("conflict " + L.conflict_status, L.conflict_status === "flagged" ? "bad" : "ok") : null)),
    h("dl", { class: "kv", style: "margin-top:8px" }, h("dt", {}, "Source"), h("dd", {}, L.source), h("dt", {}, "Incident"), h("dd", {}, L.incident_date || "not stated"), h("dt", {}, "Against"), h("dd", {}, L.opposing_party || "not stated")),
    h("h4", { style: "margin-top:12px" }, "Inbound message"), h("div", { class: "msg", id: "rawmsg" }, L.message));
  out.append(head);
  const agentBox = h("div", { id: "agentbox" });
  out.append(agentBox);
  const showA = (a, draft) => renderAgent(agentBox, a, draft, d, id);
  if (d.analysis) showA(d.analysis, d.draft);
  else agentBox.append(h("div", { class: "card" }, h("h3", {}, "Not analysed yet"), h("p", { class: "muted" }, "The agent redacts the message, applies the rules, retrieves from the playbook and drafts a reply for a person to review."),
    h("button", { class: "btn", id: "runagent", onclick: () => runAgent(agentBox, id, d) }, "Run intake agent")));
  out.append(h("div", { class: "card" }, h("h3", {}, "Activity timeline"), h("p", { class: "small muted" }, "Latest 12 of ~100 touchpoints. This query is the slow one on the Performance tab."),
    h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, d.timeline.map((t) => h("tr", {}, h("td", { class: "muted", style: "white-space:nowrap" }, ago(t.created_at)), h("td", {}, pill(t.kind)), h("td", {}, t.body))))))));
  out.append(h("div", { class: "card" }, h("h3", {}, "Audit trail for this lead"), d.audit.length ? h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, d.audit.map((a) => h("tr", {}, h("td", { class: "muted" }, ago(a.at)), h("td", {}, a.actor_name), h("td", {}, pill(a.action), " ", h("span", { class: "mono muted" }, JSON.stringify(a.detail))))))))
    : h("span", { class: "muted" }, "No entries yet.")));
  box.replaceChildren(out);
  if (S.autorun) { S.autorun = null; if (!d.analysis) await runAgent(agentBox, id, d); }
}
async function runAgent(box, id, d) {
  busy(box, "Running the agent: redact, classify, filing window, conflict check, retrieval, score, draft");
  const r = await api(`/api/leads/${id}/agent`, { method: "POST" });
  if (!r.ok) { box.replaceChildren(failCard(r)); return; }
  toast("Agent finished");
  await leadDetail($("#detail"), id);
}
function failCard(r) {
  const df = r.data?.diagnosis;
  return h("div", { class: "card" }, h("div", { class: "callout bad" }, h("b", {}, `HTTP ${r.status}: `), r.data?.error || "request failed", r.data?.detail?.db_error ? h("div", { class: "mono" }, r.data.detail.db_error) : null),
    df ? h("div", {}, h("p", { class: "small" }, "Policies on ", h("code", {}, df.table), ":"), h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, df.policies.map((p) => h("tr", {}, h("td", {}, h("code", {}, p.name)), h("td", {}, p.cmd), h("td", { class: "mono" }, p.using || p.with_check)))))))
      : null, r.trace ? h("p", { class: "small muted" }, "Trace ", h("a", { href: "#traces", onclick: () => { S.last.openTrace = r.trace; } }, r.trace)) : null);
}
function renderAgent(box, a, draft, d, id, fresh) {
  const L = d.lead, role = d.me.role, firmAdmin = role === "admin", canWrite = role !== "viewer";
  const c = a.classification, sol = a.sol, fit = a.fit;
  const o = h("div", {});
  o.append(h("div", { class: "card" }, h("h3", {}, "What the model would see"), h("p", { class: "small muted" }, "Identifiers are replaced by code before any model call: " + (Object.entries(a.redactions).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(", ") || "none found") + "."), h("div", { class: "msg", id: "redacted" }, redactedNodes(a.redacted))));
  const checks = h("div", { class: "card" }, h("h3", {}, "Rules the code decides"),
    h("dl", { class: "kv" },
      h("dt", {}, "Case type"), h("dd", {}, a.case_label ? [h("b", {}, a.case_label), ` (confidence ${c.confidence}) matched: ${c.matched.join(", ")}`] : [h("b", {}, "unclear"), " (not enough signal, so the reply asks for details)"]),
      h("dt", {}, "Filing window"), h("dd", { id: "sol" }, sol.deadline ? [h("b", {}, sol.deadline), ` (${sol.years} years, ${sol.days_left} days left) `, pill(sol.status, sol.status === "ok" ? "ok" : sol.status === "urgent" ? "warn" : "bad")] : "no rule for this case type and state"),
      h("dt", {}, "Conflict check"), h("dd", { id: "conf" }, a.conflict.flagged ? [pill("possible conflict", "bad"), " " + a.conflict.matches.map((m) => `${m.party} (${m.matter})`).join("; ")] : [pill("clear", "ok"), " no match in the firm's registry"]),
      h("dt", {}, "Fit score"), h("dd", {}, h("b", {}, fit.score + " of 100"))),
    h("div", { style: "margin-top:6px" }, fit.parts.map((p) => h("div", { class: "cmp" }, h("span", {}, p.name), h("div", { class: "bar" }, h("i", { style: `width:${(100 * p.points) / p.max}%` })), h("span", { class: "small muted" }, `${p.points}/${p.max}`)))),
    h("details", {}, h("summary", {}, "Why each part scored as it did"), h("ul", { class: "small" }, fit.parts.map((p) => h("li", {}, `${p.name}: ${p.why}`)))));
  o.append(checks);
  o.append(h("div", { class: "card" }, h("h3", {}, "Retrieved from this firm's playbook"), h("p", { class: "small muted" }, "PostgreSQL full-text search, ranked with ts_rank_cd. Row-level security means another firm's playbook cannot appear here."),
    a.chunks.length ? a.chunks.map((p) => h("div", { class: "callout" }, h("b", {}, `[P${p.id}] ${p.title}`), " ", pill("rank " + p.rank), h("div", { class: "small" }, p.body))) : h("span", { class: "muted" }, "Nothing matched.")));
  const dbox = h("div", { class: "card", id: "draftbox" });
  o.append(dbox);
  renderDraft(dbox, draft, a, d, id, canWrite, firmAdmin);
  box.replaceChildren(o);
  if (fresh) toast("Agent finished");
}
function renderDraft(dbox, draft, a, d, id, canWrite, firmAdmin) {
  const L = d.lead;
  if (!draft) { dbox.replaceChildren(h("h3", {}, "Draft reply"), h("p", { class: "muted" }, L.stage === "contacted" || L.stage === "declined" ? "A reply was approved and queued for this lead." : "No pending draft."), h("button", { class: "btn sec sm", onclick: () => runAgent($("#agentbox"), id, d) }, "Run the agent again")); return; }
  const flagged = (d.lead.conflict_status === "flagged") || (a.conflict.flagged && d.lead.conflict_status !== "cleared");
  const ta = h("textarea", { id: "drafttext", "aria-label": "Draft reply" }, draft.body);
  const status = h("div", { id: "draftstatus" });
  dbox.replaceChildren(...[h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, "Draft reply for review"), pill("written by " + (draft.author === "template" ? "code template" : draft.author), draft.author === "model" ? "info" : "")),
    h("p", { class: "small muted" }, "[CLIENT_FIRST] is filled in when the draft is sent. Nothing leaves this demo: approving queues the message in a synthetic outbox."), ta, status,
    flagged ? h("div", { class: "callout bad", id: "gate" }, h("b", {}, "Approval is blocked. "), "A possible conflict is open. The database refuses to approve this draft until a firm admin clears the flag.", " ", h("button", { class: "btn sm sec", id: "clearbtn", onclick: async () => { const r = await api(`/api/leads/${id}/clear-conflict`, { method: "POST" }); if (!r.ok) { status.replaceChildren(failCard(r)); return; } toast("Conflict cleared"); await leadDetail($("#detail"), id); } }, "Clear conflict")) : null,
    h("div", { class: "row", style: "margin-top:8px" },
      h("button", { class: "btn", id: "approve", onclick: async () => {
        if (ta.value !== draft.body) { const e = await api(`/api/drafts/${draft.id}/edit`, { method: "POST", body: { body: ta.value } }); if (!e.ok) { status.replaceChildren(failCard(e)); return; } draft = { ...draft, id: e.data.id }; }
        const r = await api(`/api/drafts/${draft.id}/approve`, { method: "POST" });
        if (!r.ok) { status.replaceChildren(h("div", { class: "callout bad", id: "approvefail" }, h("b", {}, `HTTP ${r.status}. `), r.data?.error || "refused", r.data?.detail?.db_error ? h("div", { class: "mono small" }, r.data.detail.db_error) : null, r.trace ? h("div", { class: "small" }, "Trace ", h("a", { href: "#traces", onclick: () => { S.last.openTrace = r.trace; } }, r.trace)) : null)); return; }
        toast(r.data.stage === "declined" ? "Decline notice queued" : "Reply queued"); await leadDetail($("#detail"), id);
      } }, "Approve and queue"),
      h("button", { class: "btn sec", id: "modelbtn", onclick: async (ev) => {
        ev.target.disabled = true; busy(status, "Asking the model to rewrite the draft (this can take up to a minute on the shared CPU model)");
        const r = await api(`/api/leads/${id}/model-draft`, { method: "POST" }); ev.target.disabled = false;
        if (!r.ok) { status.replaceChildren(failCard(r)); return; }
        if (r.data.accepted) { renderDraft(dbox, { ...r.data.draft }, a, d, id, canWrite, firmAdmin); $("#draftstatus").replaceChildren(h("div", { class: "callout", id: "modelok" }, "The model rewrite passed every check and replaced the template. Citations used: " + r.data.draft.citations.map((x) => "[P" + x + "]").join(" "))); }
        else status.replaceChildren(h("div", { class: "callout warn", id: "modelno" }, h("b", {}, "The template draft stands. "), r.data.reason, r.data.rejected_text ? h("details", {}, h("summary", {}, "Show the rejected text"), h("div", { class: "msg small" }, r.data.rejected_text)) : null));
      } }, "Ask the model to rewrite"),
      h("button", { class: "btn sec", id: "reject", onclick: async () => { const r = await api(`/api/drafts/${draft.id}/reject`, { method: "POST", body: { note: "rejected in review" } }); if (!r.ok) { status.replaceChildren(failCard(r)); return; } toast("Draft rejected"); await leadDetail($("#detail"), id); } }, "Reject")),
    !canWrite ? h("p", { class: "small muted" }, "You are a read-only user. Try approving: the policy refuses it.") : null].filter(Boolean));
}

/* ---------- isolation ---------- */
async function viewIsolation(main) {
  const u = me();
  const other = (await api("/api/overview")).data.other_lead;
  const pbox = h("div", { class: "card flat" }), sum = h("span", { class: "badge" }, "running");
  main.append(h("div", { class: "card" }, h("h2", {}, "The database enforces the wall"),
    h("p", {}, "The browser holds no database credential. The API signs an identity token, puts it in a transaction-local setting, and the function ", h("code", {}, "app.uid()"), " verifies the signature inside PostgreSQL with a secret the application role cannot read. Policies call it. A client that sets the token itself gets no identity, and no identity means no rows."),
    h("p", { class: "small muted" }, "In Supabase terms: app.uid() is auth.uid(), the signed token is the JWT, and the policies are the same shape you would write there.")),
    h("div", { class: "card" }, h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, "Security sheet: probes run live as real roles"), h("div", { class: "row" }, sum, h("button", { class: "btn sm", id: "runprobes", onclick: () => probes() }, "Run again"))),
      h("p", { class: "small muted" }, "Each probe runs in its own transaction as a non-owner role and is rolled back, so nothing here changes the data."), pbox));
  async function probes() {
    busy(pbox, "Running probes"); const r = await api("/api/isolation/probes"); const d = r.data;
    sum.className = "badge " + (d.passed === d.total ? "ok" : "bad"); sum.textContent = `${d.passed} of ${d.total} passed`; sum.id = "probesum";
    pbox.replaceChildren(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", "Attempt", "As", "Expected", "Observed", ""].map((c) => h("th", {}, c)))),
      h("tbody", {}, d.probes.map((p) => h("tr", { "data-probe": p.n }, h("td", {}, p.n), h("td", {}, h("b", {}, p.title), h("div", { class: "mono muted", title: p.sql }, p.sql)), h("td", {}, p.as), h("td", { class: "small" }, p.expect), h("td", { class: "small" }, p.observed), h("td", {}, pill(p.ok ? "pass" : "FAIL", p.ok ? "ok" : "bad"))))))));
  }
  probes();
  const qin = h("textarea", { id: "sqlin", "aria-label": "SQL", style: "min-height:60px" }, "select count(*) as leads_i_can_see, count(distinct firm_id) as firms from leads");
  const qout = h("div", { id: "sqlout" });
  const presets = [["Count my leads", "select count(*) as leads_i_can_see, count(distinct firm_id) as firms from leads"], ["Who are my colleagues", "select name, role from members order by role"], ["Another firm's lead by id", "select name, message from leads where id = '" + other + "'"], ["Peek at the secret", "select * from app.secret"], ["Forge my identity", "select set_config('app.token', 'x', true)"]];
  main.append(h("div", { class: "card" }, h("h3", {}, "Ask the database yourself, as " + u.name),
    h("p", { class: "small muted" }, "One read-only SELECT, 3 second timeout, row cap of 100. Try to find another firm's data."),
    h("div", { class: "row", style: "margin-bottom:6px" }, presets.map(([l, q]) => h("button", { class: "chip", onclick: () => { qin.value = q; } }, l))), qin,
    h("div", { class: "row", style: "margin:6px 0" }, h("button", { class: "btn", id: "runsql", onclick: async () => {
      busy(qout, "Running"); const r = await api("/api/isolation/query", { method: "POST", body: { sql: qin.value } });
      if (r.status === 422) return qout.replaceChildren(h("div", { class: "callout warn" }, r.data.detail));
      if (r.data.error) return qout.replaceChildren(h("div", { class: "callout bad" }, h("span", { class: "mono" }, r.data.error)));
      qout.replaceChildren(h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, r.data.columns.map((c) => h("th", {}, c)))), h("tbody", {}, r.data.rows.length ? r.data.rows.map((row) => h("tr", {}, row.map((c) => h("td", { class: "mono" }, c)))) : h("tr", {}, h("td", { class: "muted" }, "0 rows"))))));
    } }, "Run as " + u.name.split(" ")[0])), qout));
  const pol = (await api("/api/isolation/policies")).data;
  main.append(h("div", { class: "card" }, h("h3", {}, "The policies"), h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Table", "Command", "Policy", "Rule"].map((c) => h("th", {}, c)))),
    h("tbody", {}, pol.policies.map((p) => h("tr", {}, h("td", {}, p.tablename), h("td", {}, p.cmd), h("td", {}, h("code", {}, p.policyname)), h("td", { class: "mono" }, p.qual || p.with_check)))))),
    h("details", {}, h("summary", {}, "Show app.uid(), the identity function"), h("pre", {}, pol.functions.find((f) => f.proname === "uid").def))));
  const au = (await api("/api/audit")).data;
  main.append(h("div", { class: "card" }, h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, "Tamper-evident audit log"), pill(au.verified ? `${au.entries} entries, chain verifies` : "chain broken at entry " + au.first_bad, au.verified ? "ok" : "bad")),
    h("p", { class: "small muted" }, "Each row's hash covers the previous row's hash (set by a trigger, so no client can skip it). Update and delete are revoked and also blocked by a trigger. Your firm only."),
    h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", "Who", "Action", "Entity", "Hash", "Previous"].map((c) => h("th", {}, c)))),
      h("tbody", {}, au.tail.map((e) => h("tr", {}, h("td", {}, e.id), h("td", {}, e.actor), h("td", {}, pill(e.action)), h("td", { class: "mono" }, e.entity + " " + e.entity_id), h("td", { class: "mono" }, e.hash), h("td", { class: "mono muted" }, e.prev || "(first)"))))))));
}

/* ---------- performance ---------- */
const barRow = (label, ms, max, cls = "") => h("div", { class: "cmp" }, h("span", {}, label), h("div", { class: "bar " + cls }, h("i", { style: `width:${Math.max(1.5, (100 * ms) / max)}%` })), h("span", { class: "mono" }, fmt(ms, 2) + " ms"));
async function viewPerf(main) {
  const A = h("div", { class: "card", id: "perfA" }), B = h("div", { class: "card", id: "perfB" }), C = h("div", { class: "card", id: "perfC" });
  main.append(h("div", { class: "card" }, h("h2", {}, "Performance lab"), h("p", {}, "Every number below is measured now, on this database, through the same row-level security a user goes through. Plans are EXPLAIN (ANALYZE, BUFFERS) output, not mock-ups.")), A, B, C);
  const timeline = async (note) => {
    busy(A, "Measuring"); const r = await api("/api/perf/timeline", { method: "POST" }); const t = r.data;
    S.perf[t.indexed ? "after" : "before"] = t;
    const before = S.perf.before, after = S.perf.after, max = Math.max(before?.bench.p50 || 0, after?.bench.p50 || 0, 1);
    A.replaceChildren(h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, "1. The lead timeline is slow"), pill(t.node, t.node === "Seq Scan" ? "bad" : "ok")),
      h("p", { class: "small muted" }, `Query for one lead's latest 20 touchpoints over ${fmt(t.table_rows, 0)} rows (${t.table_size}). The table was created without an index on lead_id, a common slip.`), h("pre", {}, t.sql),
      h("p", {}, `Now: p50 ${t.bench.p50} ms, p95 ${t.bench.p95} ms over ${t.bench.runs} runs; the plan says ${t.execution_ms} ms. Index ${t.indexed ? "present" : "missing"}.`),
      before ? barRow("before index", before.bench.p50, max, "bad") : null, after ? barRow("after index", after.bench.p50, max) : null,
      before && after ? h("div", { class: "callout", id: "speedup" }, `Index migration 0004: p50 ${before.bench.p50} ms to ${after.bench.p50} ms (${fmt(before.bench.p50 / Math.max(after.bench.p50, 0.01), 0)}x faster).`) : null,
      note ? h("div", { class: "callout", id: "migload" }, note) : null,
      h("div", { class: "row" }, h("button", { class: "btn sec", id: "measureA", onclick: () => timeline() }, "Measure again"),
        t.indexed ? h("button", { class: "btn warn", id: "rollback4", onclick: () => migrate(4, "rollback", timeline) }, "Roll back migration 0004") : h("button", { class: "btn", id: "apply4", onclick: () => migrate(4, "apply", timeline) }, "Apply migration 0004: create index concurrently")),
      h("details", {}, h("summary", {}, "Show the plan"), h("pre", {}, t.plan)));
  };
  timeline();
  const rls = async (cached) => {
    busy(B, cached ? "Loading" : "Measuring the two policy forms (about 5 seconds)"); const r = await api("/api/perf/rls?cached=" + cached, { method: "POST" }); const t = r.data;
    const N = t.perf_naive, W = t.perf_wrapped, max = Math.max(N.bench.p50, W.bench.p50);
    B.replaceChildren(h("h3", {}, "2. Two ways to write the same policy"), h("p", { class: "small muted" }, "Both tables hold 60,000 rows and return the same 20,000 to this user. Only the policy differs. The first calls a function once per row; the second asks the question once and checks membership in a hashed set (the pattern Supabase documents as wrapping auth.uid() in a select)."),
      h("div", { class: "grid g2" }, h("div", {}, h("h4", {}, "Per-row function"), h("pre", {}, N.policy), h("pre", {}, N.plan.split("\n").slice(0, 6).join("\n"))), h("div", {}, h("h4", {}, "Once per query"), h("pre", {}, W.policy), h("pre", {}, W.plan.split("\n").slice(0, 6).join("\n")))),
      barRow("per row", N.bench.p50, max, "bad"), barRow("once", W.bench.p50, max),
      h("div", { class: "callout", id: "rlsres" }, `The per-row form is ${t.speedup}x slower on this data (${N.bench.p50} ms against ${W.bench.p50} ms, p50). Same answer, ${fmt(N.visible_rows, 0)} rows each. ${t.cached ? "Measured " + t.measured_ago_s + " s ago." : "Measured just now."}`),
      h("button", { class: "btn sec", id: "rerunB", onclick: () => rls(false) }, "Measure again"));
  };
  rls(true);
  const nplus = async () => {
    busy(C, "Measuring"); const r = await api("/api/perf/nplus1", { method: "POST" }); const t = r.data, max = Math.max(t.naive.ms, t.batched.ms);
    C.replaceChildren(h("h3", {}, "3. The N+1 on the pipeline list"), h("p", { class: "small muted" }, "The list needs each lead's latest draft status for 40 leads. Looping costs 41 queries; a lateral join costs one. On this machine the database is next door, so the loop looks cheap. Over a network hop it is not."),
      barRow(`41 queries`, t.naive.ms, max, "bad"), barRow("1 query", t.batched.ms, max),
      h("div", { class: "callout", id: "nres" }, `Measured here: ${t.naive.ms} ms against ${t.batched.ms} ms. Projected at a 2 ms round trip (arithmetic, not measured): about ${t.naive.at_2ms_rtt} ms against ${t.batched.at_2ms_rtt} ms. The Pipeline tab has a switch for each mode and shows the query count from the trace.`),
      h("button", { class: "btn sec", id: "rerunC", onclick: nplus }, "Measure again"));
  };
  nplus();
}
async function migrate(v, action, after) {
  const btn = $(action === "apply" ? `#apply${v}` : `#rollback${v}`) || null; if (btn) { btn.disabled = true; btn.textContent = "Running with live reads and writes"; }
  const r = await api(`/api/migrations/${v}/${action}`, { method: "POST" });
  if (!r.ok) { toast(r.data?.error || r.data?.detail || "migration failed"); return after && after(); }
  const L = r.data.load;
  const note = r.data.skipped ? "Nothing to do: already in that state." : `Migration ${v} ${action === "apply" ? "applied" : "rolled back"} in ${r.data.ms} ms while ${L.reads.n} reads and ${L.writes.n} writes ran against the same tables. Reads: p95 ${L.reads.p95} ms, max ${L.reads.max} ms. Writes: p95 ${L.writes.p95} ms, max ${L.writes.max} ms. Nothing blocked.`;
  S.last.mig = { v, action, res: r.data, note };
  if (after) await after(note);
}

/* ---------- migrations ---------- */
async function viewMigrations(main) {
  const r = (await api("/api/migrations")).data;
  main.append(h("div", { class: "card" }, h("h2", {}, "Migrations"), h("p", {}, "A small runner, written for this demo so every behaviour is visible: ordered files, a checksum per file (editing an applied file is refused as drift), a lock timeout so a stuck migration fails instead of queueing the whole app behind it, optional no-transaction mode for ",
    h("code", {}, "create index concurrently"), ", and batch loops for backfills. Migrations 1 to 3 ran at boot. 4 and 5 are held back so you can run them under load.")));
  for (const m of r.migrations) {
    const res = S.last.mig && S.last.mig.v === m.version ? S.last.mig : null;
    const steps = (res && !res.res.skipped ? res.res.steps : m.steps) || [];
    main.append(h("div", { class: "card", id: "mig" + m.version },
      h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, `${String(m.version).padStart(4, "0")} ${m.name.replaceAll("_", " ")}`),
        h("div", { class: "row" }, pill(m.applied ? "applied" : "pending", m.applied ? "ok" : "warn"), m.drift ? pill("DRIFT", "bad") : null, h("span", { class: "mono muted" }, m.checksum))),
      m.applied ? h("p", { class: "small muted" }, `Applied ${ago(m.applied_at)} in ${m.duration_ms} ms.`) : h("p", { class: "small muted" }, "Not applied yet."),
      steps.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Step", "ms", "rows", "batches"].map((c) => h("th", {}, c)))), h("tbody", {}, steps.map((s) => h("tr", {}, h("td", {}, s.title), h("td", {}, s.ms), h("td", {}, s.rows ?? ""), h("td", {}, s.batches ?? "")))))) : null,
      res ? h("div", { class: "callout", id: "migrun" + m.version }, res.note) : null,
      m.held ? h("div", { class: "row", style: "margin-top:8px" }, !m.applied ? h("button", { class: "btn", id: "apply" + m.version, onclick: async () => { await migrate(m.version, "apply"); show("migrations"); } }, "Apply under live traffic") : null,
        m.applied && m.has_down ? h("button", { class: "btn warn", id: "rollback" + m.version, onclick: async () => { await migrate(m.version, "rollback"); show("migrations"); } }, "Roll back") : null) : null,
      h("details", {}, h("summary", {}, "Show the SQL"), h("pre", {}, m.sql), m.down_sql ? h("pre", {}, m.down_sql) : null)));
  }
}

/* ---------- traces ---------- */
async function viewTraces(main) {
  const t = (await api("/api/traces")).data;
  const list = h("div", { class: "card flat" }), view = h("div", { id: "traceview" });
  const fails = h("div", { class: "card" }, h("h3", {}, "Reproduce a failing request"), h("p", { class: "small muted" }, "Each button sends a request that real policies refuse. The trace shows the failing statement and the policy behind it."),
    h("div", { class: "row" }, [["viewer-agent", "A read-only user runs the agent"], ["cross-firm-insert", "Harbor admin inserts a lead into Redwood"], ["intake-clears-conflict", "Intake user clears a conflict flag"]].map(([k, l]) =>
      h("button", { class: "btn sec", "data-fail": k, onclick: async () => { const r = await fetch("/api/debug/fail/" + k, { method: "POST" }); const d = await r.json(); await openTrace(view, r.headers.get("X-Trace-Id"), d); } }, l))));
  main.append(h("div", { class: "card" }, h("h2", {}, "Request traces"), h("p", {}, `Every request records a span per SQL statement. Last ${t.n} API requests: p50 ${t.p50} ms, p95 ${t.p95} ms.`)), fails, view,
    h("div", { class: "card flat" }, h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["Request", "Status", "ms", "SQL", "Errors"].map((c) => h("th", {}, c)))),
      h("tbody", {}, t.recent.filter((x) => x.path.startsWith("/api/")).slice(0, 25).map((x) => h("tr", { class: "click", onclick: () => openTrace(view, x.id) }, h("td", { class: "mono" }, `${x.method} ${x.path}`), h("td", {}, pill(x.status, x.status < 400 ? "ok" : "bad")), h("td", {}, x.ms), h("td", {}, x.sql), h("td", {}, x.errors || ""))))))));
  if (S.last.openTrace) { const id = S.last.openTrace; S.last.openTrace = null; await openTrace(view, id); }
}
async function openTrace(view, id, failBody) {
  const r = await fetch("/api/traces/" + id); if (!r.ok) { view.replaceChildren(h("div", { class: "card" }, "That trace has left the ring buffer.")); return; }
  const t = await r.json(), total = Math.max(t.ms, ...t.spans.map((s) => s.start_ms + s.ms), 1);
  const diag = failBody?.diagnosis;
  view.replaceChildren(h("div", { class: "card", id: "tracecard" }, h("div", { class: "row spread" }, h("h3", { style: "margin:0" }, `${t.method} ${t.path}`), h("div", { class: "row" }, pill(t.status, t.status < 400 ? "ok" : "bad"), pill(t.ms + " ms"), pill(t.sql + " SQL"))),
    failBody ? h("div", { class: "callout bad", id: "failtext" }, h("b", {}, failBody.error), failBody.detail?.db_error ? h("div", { class: "mono" }, failBody.detail.db_error) : null) : null,
    h("div", { style: "margin-top:8px" }, t.spans.map((s) => h("div", { class: "spanrow", title: s.error || s.name }, h("div", {}, h("div", { class: "nm" }, `${s.kind}: ${s.name}`, s.error ? " <- " + s.error : ""), h("div", { class: "wf" }, h("i", { class: (s.error ? "err " : "") + s.kind, style: `left:${(100 * s.start_ms) / total}%;width:${Math.max(0.5, (100 * s.ms) / total)}%` }))), h("div", { class: "mono" }, s.ms + " ms")))),
    diag ? h("div", {}, h("h4", {}, "Policies on " + diag.table), h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, diag.policies.map((p) => h("tr", {}, h("td", {}, h("code", {}, p.name)), h("td", {}, p.cmd), h("td", { class: "mono" }, p.using || p.with_check))))))) : null));
  view.scrollIntoView({ block: "nearest" });
}

/* ---------- eval ---------- */
async function viewEval(main) {
  const box = h("div", {}); main.append(h("div", { class: "card" }, h("h2", {}, "Offline eval on held-out labels"), h("p", {}, "A service-role job (outside any firm's scope, like CI) classifies 360 labelled synthetic messages and checks that the right playbook chunk lands in the top three. The labels live in a table the application role cannot read."),
    h("p", { class: "small muted" }, "These messages come from templates, so the scores are a regression floor for the rules and the retrieval query, not a claim about real intake text. The misses below are the honest part: vague or mixed messages that the rules decline to classify.")), box);
  busy(box, "Running the eval"); const r = (await api("/api/eval")).data;
  box.replaceChildren(h("div", { class: "grid g4", style: "margin-bottom:14px" }, [["Messages", r.n], ["Case type correct", (100 * r.classification).toFixed(1) + "%"], ["Playbook hit in top 3", (100 * r.retrieval_hit3).toFixed(1) + "%"], ["Retrieval p50 / p95", `${r.retrieval_p50_ms} / ${r.retrieval_p95_ms} ms`]].map(([k, v]) => h("div", { class: "stat", id: "ev-" + k.split(" ")[0].toLowerCase() }, h("b", {}, v), h("span", {}, k)))),
    h("div", { class: "card flat" }, h("table", {}, h("thead", {}, h("tr", {}, ["Firm", "n", "Case type", "Top-3 hit"].map((c) => h("th", {}, c)))), h("tbody", {}, Object.entries(r.per_firm).map(([k, v]) => h("tr", {}, h("td", {}, k), h("td", {}, v.n), h("td", {}, (100 * v.classification).toFixed(1) + "%"), h("td", {}, (100 * v.retrieval_hit3).toFixed(1) + "%")))))),
    h("div", { class: "card" }, h("h3", {}, "Misses"), r.misses.length ? r.misses.map((m) => h("div", { class: "callout warn" }, h("b", {}, `${m.firm}: labelled ${m.gold}, rules said ${m.predicted || "unclear"}`), m.retrieval_hit ? "" : " (playbook miss too)", h("div", { class: "small" }, m.text))) : "None."));
}
boot();
