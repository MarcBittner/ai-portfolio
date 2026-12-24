const FILES = [
  ["mappings", "table-mappings.json", "Which tables the task copies."],
  ["settings", "task-settings.json", "How the task handles long text, table changes and errors."],
  ["endpoint", "endpoint-settings.json", "How it reads the source."],
  ["source_fix", "source-fix.sql", "What the app team runs on the case system."],
  ["before_sql", "reporting-before.sql", "What you run on the reporting database before the task goes on."],
  ["after_sql", "reporting-after.sql", "What you run on the reporting database at the end."],
];
const root = document.getElementById("app");
const KEY = "rehearsal-plan";
let info, plan, result = null, rehearsed = "", busy = false, problem = "", editing = false, draft = "", tab = "mappings", used = [], asIs = "";

/** h("div.box", {onclick}, child, ...) makes an element. Text is always set as text. */
function h(tag, attrs, ...kids) {
  const [name, ...classes] = tag.split(".");
  const el = document.createElement(name || "div");
  if (classes.length) el.className = classes.join(" ");
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter((x) => x !== null && x !== undefined && x !== false));
  return el;
}
const num = (v) => (v === null || v === undefined ? "none" : typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 2 }) : v);
const many = (n, one, more = one + "s") => `${num(n)} ${n === 1 ? one : more}`;
const stale = () => result && rehearsed !== JSON.stringify(plan);

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000) });
  } catch {
    throw new Error("The server did not answer. Your files are kept. Try again in a moment.");
  }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? "The server could not do this. Your files are kept.");
  return r;
}
function keepPlan() {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(plan));
  } catch {
    // Without storage the plan lasts until the page is closed.
  }
}
async function act(work) {
  if (busy) return;
  busy = true;
  problem = "";
  draw();
  try {
    await work();
  } catch (e) {
    problem = e.message;
    setTimeout(() => document.querySelector("[role=alert]")?.scrollIntoView({ block: "center" }));
  }
  busy = false;
  keepPlan();
  draw();
}
const rehearse = () => act(async () => {
  const asked = JSON.stringify(plan);
  result = await (await call("/api/rehearse", plan)).json();
  rehearsed = asked;
  used = [];
  setTimeout(() => document.getElementById("result")?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }));
});
const use = (list) => act(async () => {
  plan = await (await call("/api/fix", { plan, patches: list.map(([, f]) => f.patch) })).json();
  used.push(...list.map(([id]) => id));
});
const fresh = (release, mode = plan.mode) => {
  asIs = release;
  plan = { ...info.plan, release, mode };
  result = null;
  used = [];
  editing = false;
  problem = "";
};
const reset = () => act(async () => { info = await (await call("/api/start")).json(); plan = info.plan; fresh(plan.release, "before"); });
const download = () => act(async () => {
  const blob = await (await call("/api/runbook", { plan, queries: result.queries, proof: result.proof })).blob();
  const a = h("a", { href: URL.createObjectURL(blob), download: "replication-runbook.zip" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
});

function head() {
  const mode = (m, label) => h("button", { "aria-pressed": String(plan.mode === m), disabled: busy, onclick: () => act(async () => fresh(asIs, m)) }, label);
  return h("header", null,
    h("div.bar", null,
      h("strong", null, "Replication release rehearsal"),
      h("button.plain", { onclick: reset, disabled: busy }, "Reset sample data")),
    h("div.lead", null,
      h("div", null,
        h("h1", null, plan.mode === "before" ? "What will tonight’s release do to the reports?" : "The release went in. What is wrong in the reports?"),
        h("p", null, "For the engineer who runs the reporting database. An AWS DMS task copies each change of the case system into it. This page makes a copy of both PostgreSQL databases, runs the release, lets the office work for a morning, and compares each row. The task here is a stand-in that follows the published DMS rules. The office and its data are invented.")),
      h("div.go", null,
        h("div.switch", { role: "group", "aria-label": "When" }, mode("before", "Release is tonight"), mode("after", "It went in last night")),
        h("button.main", { onclick: rehearse, disabled: busy }, busy ? "Working…" : result ? "Rehearse again" : plan.mode === "before" ? "Rehearse the release" : "Find what is wrong"))));
}

function flow() {
  const c = result && !result.failed ? result : null;
  const bad = c ? c.tables.filter((t) => !t.same).length : 0;
  const wrong = c ? c.reports.filter((r) => r.state !== "same").length : 0;
  const warn = c ? c.console.log.filter((l) => l.includes("]W:")).length : 0;
  const box = (title, state, big, small) => h(`div.node.${state}`, null, h("h2", null, title), h("p.big", null, big), h("p", null, small));
  const rows = info.tables.reduce((n, t) => n + t.rows, 0);
  return h("section.flow", { "aria-label": "From the case system to the reports", id: "result" },
    box("Case system", "plain", c ? `Release in, ${many(c.work.written + c.work.changed + c.work.deleted, "row")} of work` : `${info.tables.length} tables, ${num(rows)} rows`, "PostgreSQL, the source"),
    box("DMS task", c && c.console.errored ? "odd" : "plain", "Replication ongoing", c ? `${c.console.errored} of ${c.console.tables.length} tables in error, ${many(warn, "warning")} in the log` : "Full load done, copying changes"),
    box("Reporting database", bad ? "bad" : c ? "good" : "plain", c ? (bad ? `${bad} of ${c.tables.length} tables differ` : `${c.tables.length} tables, no difference`) : `${info.tables.length} tables, ${num(rows)} rows`, "PostgreSQL, the target"),
    box("Reports", wrong ? (c.ok ? "odd" : "bad") : c ? "good" : "plain", c ? (wrong ? `${wrong} of ${c.reports.length} wrong or gone` : `${c.reports.length} of ${c.reports.length} right`) : `${info.reports.length} reports`, "Views that people read each morning"));
}

function verdict() {
  if (!result) return null;
  if (result.failed) return h("p.say.bad", { role: "status" }, `The release itself stops at line ${result.failed.line}: ${result.failed.message}. Nothing after it was run.`);
  const wrong = result.findings.filter((f) => f.level === "wrong");
  const seen = wrong.filter((f) => f.seen).length;
  const open = result.findings.filter((f) => f.fixes.length && !used.includes(f.id));
  const gone = result.reports.filter((r) => r.state === "removed").length;
  const words = result.ok
    ? gone ? `The tables match. ${many(gone, "report")} ${gone === 1 ? "is" : "are"} removed by this plan. Ask the owners before you go on.` : "Each row and each report match. The runbook below has the order of work."
    : wrong.length ? `${many(wrong.length, "problem")}. The task’s own table list shows ${seen === wrong.length ? "each of them" : seen ? `only ${seen}` : "none of them"}.` : "The tables are copied, but this plan is not finished.";
  return h(`div.say.${!result.ok ? "bad" : gone ? "odd" : "good"}`, { role: "status" },
    h("p", null, words),
    result.errors.map((e) => h("p", null, `${e.file}${e.line ? `, line ${e.line}` : ""}: ${e.message}`)),
    result.untested.length > 0 && h("p", null, `Not part of this rehearsal, so not tested: ${result.untested.join(", ")}.`),
    result.empty.length > 0 && h("p", null, `During the reload: ${[...new Set(result.empty.map((e) => `“${e.report}” was empty while ${e.table} loaded`))].join(", ")}.`),
    result.refused.length > 0 && h("p", null, `Some of the office’s work was refused by the case system: ${result.refused.join("; ")}.`),
    open.length > 1 && h("button", { disabled: busy, onclick: () => use(open.map((f) => [f.id, f.fixes[0]])) }, `Use the first fix for all ${open.length}`));
}

function finding(f) {
  return h(`article.finding.${f.level}`, null,
    h("h3", null, f.title),
    h("p", null, f.why),
    f.examples.length > 0 && h("div.scroll", null, h("table", null,
      h("thead", null, h("tr", null, ["Row", "Case system", "Reporting"].map((t) => h("th", null, t)))),
      h("tbody", null, f.examples.map((e) => h("tr", null, h("td", null, e.key, e.column !== "row" && e.column !== f.column && `, ${e.column}`), h("td", null, e.source), h("td.off", null, e.reporting)))))),
    f.log && h("code.log", null, f.log),
    f.level === "wrong" && !f.seen && h("p.quiet", null, f.log ? "The task shows this table as completed. Only the log has a warning." : "The task shows no error for this."),
    used.includes(f.id) ? h("p.done", null, "In the plan. Rehearse again to test it.")
      : f.fixes.length > 0 ? h("div.fixes", null, f.fixes.map((x) => h("button", { disabled: busy, onclick: () => use([[f.id, x]]) }, x.label)))
        : h("p.quiet", null, "No ready fix. Change the release or the files below, then rehearse again."));
}

function release() {
  const list = result?.statements ?? null;
  const tools = h("div.tools", null,
    info.samples.map((s) => h("button", { "aria-pressed": String(asIs === s.release), disabled: busy, onclick: () => act(async () => fresh(s.release)) }, s.name)),
    !editing && h("button", { disabled: busy, onclick: () => { editing = true; draft = plan.release; draw(); } }, "Write your own"));
  const area = h("textarea", { "aria-label": "release.sql", spellcheck: "false", rows: 26, value: draft, oninput: (e) => { draft = e.target.value; } });
  let body;
  if (editing) {
    body = h("div.edit", null, area, h("div.tools", null,
      h("button.main", { disabled: busy, onclick: () => { asIs = draft; plan = { ...plan, release: draft }; editing = false; rehearse(); } }, "Rehearse this SQL"),
      h("button", { onclick: () => { editing = false; draw(); } }, "Cancel")),
      h("p.quiet", null, "CREATE, ALTER and DROP for tables and indexes, plus INSERT, UPDATE, DELETE and TRUNCATE. The tables are employers, investigators, cases, back_wages and case_notes."));
  } else if (list) {
    const word = { ok: "Arrives", note: "Arrives, with a catch", wrong: "Goes wrong" };
    const at = result.failed?.n;
    const rest = (result.findings ?? []).filter((f) => !f.stmt);
    body = [list.map((s) => {
      const mine = (result.findings ?? []).filter((f) => f.stmt === s.n);
      const state = at ? (s.n < at ? "ok" : s.n === at ? "wrong" : "skip") : s.state;
      return h(`div.row.${state}`, null,
        h("pre", { "data-line": s.line }, s.sql + ";"),
        h("div.margin", null,
          at ? h("p.mark", null, s.n < at ? "Runs" : s.n === at ? `Fails: ${result.failed.message}` : "Not run")
            : !mine.length && h("p.mark", null, word[s.state]),
          mine.map(finding)));
    }), rest.length > 0 && h("div.row.wrong", null, h("p.quiet", null, "Not tied to one line of the release"), h("div.margin", null, rest.map(finding)))];
  } else {
    body = h("div.row", null, h("pre", null, plan.release.trim()), h("div.margin", null,
      h("p.mark", null, "What the reporting side reads today"),
      info.reports.map((r) => h("article.query", null, h("h3", null, r.title), h("code", null, r.query)))));
  }
  return h("section", null, h("div.title", null, h("h2", null, "The release"), tools), stale() && !editing && h("p.stale", null, "The plan changed after this rehearsal. The findings show the last one."), body);
}

function reports() {
  if (!result || result.failed) return null;
  const words = { same: "Right", wrong: "Wrong", broken: "Cannot be checked", removed: "Removed" };
  return h("section", null, h("h2", null, "The reports that morning"),
    h("div.reports", null, result.reports.map((r) => h(`article.${r.state === "same" ? "good" : "bad"}`, null,
      h("h3", null, r.title, " ", h("span", null, words[r.state])),
      r.why && h("p", null, `The report’s query fails on the new tables: ${r.why}.`),
      r.state === "removed" ? h("p", null, "The plan drops this view and does not make it again.") :
        h("div.scroll", null, h("table", null,
          h("thead", null, h("tr", null, h("th", null, "District"), h("th.n", null, "Case system"), h("th.n", null, "Report"))),
          h("tbody", null, r.rows.map((x) => h("tr", null, h("td", null, x.name), h("td.n", null, num(x.source)), h(`td.n${x.source === x.reporting ? "" : ".off"}`, null, num(x.reporting)))))))))));
}

function consoleList() {
  if (!result || result.failed) return null;
  return h("details", null, h("summary", null, "What the DMS task itself reports"),
    h("div.scroll", null, h("table", null,
      h("thead", null, h("tr", null, h("th", null, "Table"), h("th", null, "State"), ["Loaded", "Inserts", "Updates", "Deletes", "DDLs"].map((t) => h("th.n", null, t)))),
      h("tbody", null, result.console.tables.map((t) => h("tr", null, h("td", null, t.name), h(`td${t.state === "Table error" ? ".off" : ""}`, null, t.state), [t.loaded, t.inserts, t.updates, t.deletes, t.ddls].map((n) => h("td.n", null, num(n)))))))),
    result.console.log.length > 0 && h("pre.log", null, result.console.log.join("\n")));
}

function files() {
  const list = FILES.filter(([k]) => k !== "source_fix" || plan.mode === "after" || plan.source_fix);
  const [key, name, about] = list.find(([k]) => k === tab) ?? list[0];
  const keep = (value) => { plan = { ...plan, [key]: value }; keepPlan(); bar.replaceChildren(dock()); };
  const left = [...new Set([...info.tables.map((t) => t.name), ...(result?.tables ?? []).filter((t) => t.source !== null).map((t) => t.name)])].filter((t) => !plan.reload.includes(t));
  return h("section", null, h("h2", null, "Your plan"),
    h("div.tools", { role: "group", "aria-label": "Files" }, list.map(([k, n]) => h("button", { "aria-pressed": String(k === key), onclick: () => { tab = k; draw(); } }, n, plan[k] !== info.plan[k] && h("em", null, " changed")))),
    h("p.quiet", null, about),
    h("textarea", { "aria-label": name, spellcheck: "false", rows: 14, value: plan[key], placeholder: "Empty", oninput: (e) => keep(e.target.value) }),
    h("div.tools", null, h("span", null, "Tables to reload:"),
      plan.reload.map((t) => h("button.chip", { "aria-label": `Do not reload ${t}`, onclick: () => { plan = { ...plan, reload: plan.reload.filter((x) => x !== t) }; keepPlan(); draw(); } }, t, " ×")),
      !plan.reload.length && h("span.quiet", null, "none"),
      plan.reload.length < 10 && h("select", { "aria-label": "Add a table to reload", onchange: (e) => { plan = { ...plan, reload: [...plan.reload, e.target.value] }; keepPlan(); draw(); } },
        h("option", { value: "" }, "Add a table"), left.map((t) => h("option", { value: t }, t)))));
}

function runbook() {
  if (!result?.runbook) return null;
  const ready = result.ok && !stale();
  return h("section", null, h("div.title", null, h("h2", null, "Runbook"), h("button.main", { disabled: busy || !ready, onclick: download }, "Download the runbook")),
    h("p.quiet", null, ready ? "A zip with these steps and the rehearsed files. Set your own ARNs first." : "The download opens when a rehearsal of these files ends without a difference."),
    h("ol.steps", null, result.runbook.map((s) => h("li", null, h("h3", null, s.title), s.note && h("p", null, s.note), h("pre", null, s.commands.join("\n"))))));
}

// The bar has a place of its own, so that typing in a file can show it without drawing the page again under the pointer.
const bar = h("div");
const dock = () => stale() && !editing ? h("div.dock", null, h("span", null, "The plan has changed."), h("button.main", { disabled: busy, onclick: rehearse }, busy ? "Working…" : "Rehearse again")) : "";

function draw() {
  const active = document.activeElement?.getAttribute("aria-label");
  root.replaceChildren(head(), h("main", null,
    problem && h("p.say.bad", { role: "alert" }, problem),
    flow(), verdict(), release(), reports(), consoleList(), files(), runbook()),
  bar);
  bar.replaceChildren(dock());
  if (active) document.querySelector(`[aria-label="${CSS.escape(active)}"]`)?.focus({ preventScroll: true });
}

try {
  info = await (await call("/api/start")).json();
  plan = info.plan;
  asIs = plan.release;
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY));
    if (kept && Object.keys(plan).every((k) => k in kept)) { plan = kept; asIs = kept.release; }
  } catch {
    // A plan that cannot be read is replaced by the sample.
  }
  draw();
} catch (e) {
  root.replaceChildren(h("p.wait", null, e.message), h("button", { onclick: () => location.reload() }, "Try again"));
}
