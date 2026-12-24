const KEY = "deployment-window-desk-1";
const TEAMS = ["DBA", "Dev Support", "Networking", "EA"];
const TROUBLE = [["duplicates", "Two loans share one number"], ["lock", "A report holds a lock on the rate locks"],
  ["share", "One Citrix server cannot be reached"], ["none", "Nothing goes wrong"]];
const DO = { again: "Run the step again", resume: "Go on from the failed batch", restore: "Turn back", escalate: "Hand over to" };
const TABS = ["Database script", "Database now", "Ticket log", "Tonight's papers", "Read a log"];
const SAMPLE_LOG = `21:41:07 Info   Acquiring packages
21:41:19 Info   Connecting: Server=sql-prod-11;Database=Tidewell_Prod;User ID=svc_deploy;Password=Zq7-lantern;Encrypt=True
21:41:52 Error  Msg 9002, Level 17, State 2: The transaction log for database 'Tidewell_Prod' is full due to 'LOG_BACKUP'.
21:41:52 Error  Msg 3902, Level 16, State 1: The COMMIT TRANSACTION request has no corresponding BEGIN TRANSACTION.
21:41:53 Fatal  The remote script failed with exit code 1`;

let night, view, tab = 0, error = "", team = "DBA", busy = false, draft = null, logIn = { text: "", out: null }, told = "";
const root = document.getElementById("app");

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter(k => k != null && k !== false && k !== ""));
  return el;
}
const button = (label, onclick, cls = "", more = {}) => h("button", { type: "button", class: cls, onclick, ...more }, label);
const clone = x => JSON.parse(JSON.stringify(x));

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The server did not answer. Your night is kept in this browser. Try again in a moment."); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw new Error(typeof d?.detail === "string" ? d.detail : "The server could not do that. Try again in a moment.");
  return d;
}
async function work(job) {
  if (busy) return;
  busy = true; error = ""; told = "";
  try { await job(); } catch (e) { error = e.message; }
  busy = false;
  render();
}
async function take(next) {
  view = await api("/api/night", next);
  night = next; draft = null;
  if (view.advice?.team) team = view.advice.team;
  try { localStorage.setItem(KEY, JSON.stringify(night)); } catch { /* private window: the page still works */ }
}
const change = edit => work(async () => { const n = clone(night); edit(n); await take(n); });
const act = async (what, who) => {
  await change(n => { n.actions.push(who ? { do: what, team: who } : { do: what }); });
  const top = document.querySelector(".line");
  if (!error && top.getBoundingClientRect().top < 0) top.parentElement.scrollIntoView();
};
const restart = () => change(n => { n.actions = []; });
const reset = () => work(async () => { logIn = { text: "", out: null }; tab = 0; await take(await api("/api/sample")); told = "The sample data is back as it was."; });
const copy = text => work(async () => {
  try { await navigator.clipboard.writeText(text); } catch { throw new Error("The browser did not allow copying. Select the text instead."); }
  told = "Copied.";
});

function fixDatabase() {
  change(n => {
    const d = JSON.parse(n.variables);
    const env = Object.keys(d.Environments || {}).find(k => d.Environments[k] === n.ticket.environment) || n.ticket.environment;
    for (const p of Object.values(d.ProjectVariables)) {
      const t = p.Templates.find(x => x.Name === "DatabaseName");
      if (t && p.Variables[env]) p.Variables[env][t.Id] = n.ticket.database;
    }
    n.variables = JSON.stringify(d, null, 2);
  });
}

function windowCard() {
  const v = view, pct = m => `${Math.min(100, Math.max(0, 100 * m / v.window))}%`;
  const t = night.ticket;
  const over = v.finish_minute > v.window;
  const say = v.status === "done" ? (v.result === "deployed" ? `Finished at ${v.now}. Release ${t.release} is installed.` : `Turned back. The old version runs again since ${v.now}.`)
    : v.status === "failed" ? `It is ${v.now}. A step failed. You have to turn back at ${v.turn_back} at the latest.`
      : v.status === "ready" ? (blocks().length ? `${blocks().length === 1 ? "1 check blocks" : `${blocks().length} checks block`} the start.` : `Ready to start at ${v.start}. Last time to turn back: ${v.turn_back}.`)
        : `It is ${v.now}. ${v.steps.filter(s => s.state === "done").length} of ${v.steps.length} steps are done.`;
  return h("section", { class: "card" },
    h("div", { class: "facts" }, h("span", {}, h("b", {}, t.number)), h("span", {}, t.customer), h("span", {}, h("b", {}, t.environment)), h("span", {}, "Database ", h("b", {}, t.database)), h("span", {}, "Release ", h("b", {}, t.release))),
    h("div", { class: "line", role: "img", "aria-label": `Window ${v.start} to ${v.end}, now ${v.now}, turn back at ${v.turn_back}` },
      h("div", { class: "past", style: `width:${pct(v.minute)}` }),
      v.status === "done" ? "" : h("div", { class: "plan", style: `left:${pct(v.minute)};width:${pct(Math.min(v.finish_minute, v.window) - v.minute)}` }),
      v.turn_back_minute > 0 ? [h("div", { class: "mark", style: `left:${pct(v.turn_back_minute)}` }), h("span", { class: "t tb", style: `left:${pct(v.turn_back_minute)}` }, `turn back by ${v.turn_back}`)] : "",
      h("span", { class: "t", style: "left:0" }, `${v.start} window opens`), h("span", { class: "t", style: "right:0" }, `${v.end} closes`)),
    h("p", { class: "say" }, say),
    h("p", { class: "small soft", style: "margin:3px 0 0" }, v.status === "done" ? "" : `Dark: time used. Striped: the steps that are left, ending at ${v.finish}${over ? ", after the window" : ""}. Times are the planned minutes of each step, not a real clock.`));
}
const blocks = () => view.checks.filter(c => c.level === "block");

function stepsCard() {
  return h("section", { class: "card" }, h("h2", {}, "The runbook"), h("ol", { class: "steps" }, view.steps.map((s, i) =>
    h("li", { class: `${s.state}${s.key === "runonce" ? " point" : ""}` },
      s.key === "runonce" ? h("span", { class: "pt" }, "From here only a restore undoes it") : "",
      h("span", { class: "dot" }, s.state === "done" ? "✓" : s.state === "failed" ? "✕" : i + 1),
      h("span", {}, s.title, h("span", { class: "small soft" }, s.state === "failed" ? " failed" : s.state === "not done" ? " not done" : "")),
      h("span", { class: "small soft" }, `${s.minutes} min`)))));
}

function readyCard() {
  const b = blocks(), ok = view.checks.filter(c => c.level === "ok");
  const signed = night.signoffs.length;
  return h("section", { class: "card now" }, h("h2", {}, b.length ? "Settle this before you start" : "Everything agrees. You can start"),
    b.map(c => h("div", { class: "find block" }, h("b", {}, c.title), c.text, h("div", { class: "small soft" }, `Found in: ${c.where}. To be settled by: ${c.owner === "You" ? "you" : c.owner}.`),
      h("div", { class: "row" },
        c.id === "database" ? button("Take the name from the ticket", fixDatabase, "main") : "",
        c.id.startsWith("loss:") ? button("The DBA agreed in the ticket", () => change(n => { n.signoffs.push(c.id.slice(5)); }), "main") : "",
        !["database"].includes(c.id) && !c.id.startsWith("loss:") ? button("Open tonight's papers", () => { tab = 3; render(); document.querySelector(".tabs").scrollIntoView(); }) : ""))),
    h("div", { class: "row", style: "margin:12px 0" }, button("Open the window and run", () => act("run"), "main", { disabled: b.length > 0 }), button("Run one step", () => act("step"), "", { disabled: b.length > 0 }),
      signed ? button("Take back the DBA's agreement", () => change(n => { n.signoffs = []; })) : ""),
    h("h3", {}, "Checked and in order"), ok.map(c => h("div", { class: "find" }, h("b", {}, c.title), h("span", { class: "small" }, c.text))),
    h("h3", {}, "What goes wrong tonight"), h("div", { class: "row" }, h("select", { id: "trouble", "aria-label": "What goes wrong tonight", onchange: e => { const x = e.target.value; change(n => { n.trouble = x; }); } },
      TROUBLE.map(([k, t]) => h("option", { value: k, selected: k === night.trouble }, t))), h("span", { class: "small soft" }, "For practice. The failure is real: the script runs against a copy of the customer's database.")));
}

function pausedCard() {
  const next = view.steps.find(s => s.state === "next");
  return h("section", { class: "card now" }, h("h2", {}, `Next: ${next.title}`), h("p", {}, `${view.log[view.log.length - 1].text}`),
    h("div", { class: "row" }, button("Run one step", () => act("step"), "main"), button("Run the rest", () => act("run")), button("Turn back", () => act("restore"), "back")), customer());
}

function customer() {
  return [h("h3", {}, "Status for the customer and the ticket"), h("div", { class: "find" }, view.customer), button("Copy the status", () => copy(view.customer))];
}

function failedCard() {
  const f = view.failure, a = view.advice, s = view.steps.find(x => x.state === "failed");
  const what = a.do === "escalate" ? `Hand over to ${a.team}` : DO[a.do];
  return h("section", { class: "card now" }, h("h2", {}, `Failed: ${s.title}`),
    h("pre", { class: "log" }, f.log),
    h("p", {}, f.means),
    f.step === "script" ? h("p", {}, h("b", {}, `${view.batches.filter(b => b.state === "done").length} of ${view.batches.length} batches are already in the database. `), "It is neither the old version nor the new one.") : "",
    view.answer ? h("div", { class: "find" }, h("b", {}, `${view.answer.team} answered`), view.answer.text) : "",
    h("div", { class: "advice" }, h("div", { class: "big" }, `Advice: ${what[0].toLowerCase()}${what.slice(1)}`), a.why),
    view.options.map(o => h("div", { class: "opt" }, button(o.label, () => act(o.do), o.do === a.do ? "main" : o.do === "restore" ? "back" : ""), h("span", {}, `${o.note} Done at ${o.ready}.`))),
    h("div", { class: "opt" }, button(`Hand over to ${team}`, () => act("escalate", team), a.do === "escalate" ? "main" : ""),
      h("label", { class: "row" }, "Team", h("select", { id: "team", onchange: e => { team = e.target.value; render(); } }, TEAMS.map(t => h("option", { value: t, selected: t === team }, t))), `answers after about ${night.times[team]} minutes.`)),
    h("details", {}, h("summary", {}, "The message the team gets"), h("pre", { class: "log" }, f.message), button("Copy the message", () => copy(f.message))),
    customer());
}

function doneCard() {
  const good = view.result === "deployed", d = view.database;
  return h("section", { class: "card now" }, h("div", { class: `outcome${good ? "" : " off"}` }, h("b", {}, good ? `Release ${night.ticket.release} is in production` : "Back on the old version"),
    h("div", {}, good ? `Handed over at ${view.now}, the window closes at ${view.end}.` : d.changed ? "The database differs from the start. Call the DBA." : "The database is the same as at the start, compared row by row.")),
    good ? [h("h3", {}, "Checks after the deployment"), h("ul", { class: "plain" }, view.checks_after.map(c => h("li", {}, c.text)))] : "",
    customer(), h("div", { class: "row", style: "margin-top:14px" }, button("Start the night again", restart, "main"), button("See the ticket log", () => { tab = 2; render(); document.querySelector(".tabs").scrollIntoView(); })));
}

const tabBody = [
  () => [h("p", { class: "soft" }, "The batches of the reviewed script, in order. Each one stays in the database once it has run."),
    view.batches.length ? view.batches.map(b => h("div", { class: "batch" }, h("span", { class: `tag ${b.state === "not run" ? "" : b.state}` }, { done: "Done", failed: "Failed", "not run": "Not run" }[b.state]), h("pre", {}, h("span", { class: "soft" }, `line ${b.line}\n`), b.text))) : h("p", {}, "The script has no batch to run.")],
  () => {
    const d = view.database, list = x => x.length ? x.join(", ") : "none";
    return [h("p", { class: "soft" }, "Read from the database itself, not from the script."), h("div", { class: "scroll" }, h("table", {}, [
      ["Release it reports", d.version === d.version_before ? d.version || "none" : `${d.version}, was ${d.version_before}`], ["Columns added", list(d.columns_added)], ["Columns gone", list(d.columns_gone)],
      ["Tables added", list(d.tables_added)], ["Tables gone", list(d.tables_gone)], ["Indexes", list(d.indexes)], ["Run-once scripts applied", list(d.runonce.map(String))], ["Compared with the start", d.changed ? "changed" : "the same"],
    ].map(([k, x]) => h("tr", {}, h("td", { class: "soft" }, k), h("td", {}, h("b", {}, x))))))];
  },
  () => view.log.length ? [h("div", { class: "scroll" }, h("table", {}, view.log.map(e => h("tr", {}, h("td", {}, e.time), h("td", {}, h("span", { class: `tag ${e.kind === "bad" ? "bad" : "ok"}` }, { bad: "Failed", answer: "Answer", step: "Log" }[e.kind])), h("td", {}, h("pre", {}, e.text)))))),
    h("div", { class: "row", style: "margin-top:10px" }, button("Copy the log for the ticket", () => copy(view.ticket)), h("span", { class: "small soft" }, "Passwords and keys are taken out before a line is written."))] : h("p", {}, "Nothing has happened yet."),
  papers, logTab,
];

function papers() {
  const open = !night.actions.length, d = draft || night;
  const edit = f => { draft ||= clone(night); f(draft); };
  const field = (label, get, set, kind = "text") => h("label", {}, label, h("input", { id: `p-${label}`, type: kind, min: 1, disabled: !open, value: get(d), oninput: e => edit(n => set(n, kind === "number" ? Number(e.target.value) : e.target.value)) }));
  const paper = (label, key, rows) => h("label", { class: "wide" }, label, h("textarea", { id: `p-${key}`, rows, spellcheck: "false", readonly: !open, value: d[key], oninput: e => edit(n => { n[key] = e.target.value; }) }));
  return [h("p", { class: "soft" }, open ? "Change anything, or paste your own, then press Check these papers. They stay in this browser and are not stored on the server." : "The window is open, so the papers are fixed. Press Start the night again to change them."),
    h("h3", {}, "Ticket"), h("div", { class: "form" },
      [["Change number", "number"], ["Customer", "customer"], ["Environment", "environment"], ["Database", "database"], ["Approved release", "release"], ["Window start", "start"], ["Window end", "end"]].map(([l, k]) => field(l, n => n.ticket[k], (n, v) => { n.ticket[k] = v.trim(); })),
      h("label", {}, "Approval", h("select", { id: "p-approval", disabled: !open, onchange: e => edit(n => { n.ticket.approval = e.target.value; }) }, ["Approved", "Requested", "Rejected"].map(x => h("option", { selected: x === d.ticket.approval }, x))))),
    h("h3", {}, "Minutes"), h("div", { class: "form" }, field("Restore the backup", n => n.times.restore, (n, v) => { n.times.restore = v; }, "number"), field("Check after a restore", n => n.times.recheck, (n, v) => { n.times.recheck = v; }, "number"),
      TEAMS.map(t => field(`${t} answers in`, n => n.times[t], (n, v) => { n.times[t] = v; }, "number"))),
    paper("Tenant variables from Octopus Deploy (JSON)", "variables", 12), paper("Deploy report of the DACPAC (XML)", "report", 10), paper("Database script (T-SQL)", "script", 14), paper("Run-once script (T-SQL)", "runonce", 6),
    open ? h("div", { class: "row", style: "margin-top:10px" }, button("Check these papers", () => work(async () => { await take(clone(draft || night)); told = blocks().length ? `Checked. Blocks found: ${blocks().length}.` : "Checked. Nothing blocks the start."; }), "main"),
      h("span", { class: "small soft" }, "The scripts run in SQLite, so only tables, columns, indexes and data changes work here.")) : ""];
}

function logTab() {
  const o = logIn.out;
  return [h("p", { class: "soft" }, "Paste an error log from any tool. The page finds the first cause, says who owns it and takes out passwords and keys."),
    h("textarea", { id: "log", rows: 8, "aria-label": "Log", spellcheck: "false", value: logIn.text, oninput: e => { logIn.text = e.target.value; } }),
    h("div", { class: "row", style: "margin:10px 0" }, button("Use the sample log", () => { logIn = { text: SAMPLE_LOG, out: null }; render(); }), button("Read the log", () => work(async () => { logIn.out = null; logIn.out = await api("/api/log", { text: logIn.text }); }), "main")),
    o ? [h("div", { class: "advice" }, h("div", { class: "big" }, o.known ? (o.again ? "Yours: run it again once, if it changed nothing" : `Hand over to ${o.team}`) : "No known cause"), o.means),
      h("p", {}, `Line ${o.at}: `, h("code", {}, o.line)), h("p", { class: "small" }, o.removed ? `${o.removed} ${o.removed === 1 ? "credential was" : "credentials were"} taken out. ` : "No credential was recognised. Look once more yourself before you share it."),
      h("pre", { class: "log" }, o.text), button("Copy the cleaned log", () => copy(o.text))] : ""];
}

function render() {
  const focus = document.activeElement?.id, y = scrollY;
  root.replaceChildren(
    h("header", { class: "head" }, h("div", { class: "in" }, h("div", {}, h("h1", {}, "Deployment window desk"),
      h("p", {}, "For the specialist who installs tonight's release at a mortgage lender. It checks that ticket, variables and script agree, runs the steps in order, and when one fails it says: try again, hand over or turn back.")),
    h("div", { class: "row" }, button("Start the night again", restart, "", { disabled: !night.actions.length }), button("Reset sample data", reset)))),
    h("main", { class: "in" }, windowCard(),
      h("div", { "aria-live": "polite", class: "msg" }, error ? h("div", { class: "err" }, h("span", {}, error), button("Close", () => { error = ""; render(); })) : told ? h("p", { style: "margin:12px 0 0" }, h("b", {}, told)) : ""),
      h("div", { class: "cols" }, stepsCard(), { ready: readyCard, paused: pausedCard, failed: failedCard, done: doneCard }[view.status]()),
      h("div", { class: "tabs", role: "tablist" }, TABS.map((t, i) => button(t, () => { tab = i; render(); }, i === tab ? "on" : "", { role: "tab", "aria-selected": String(i === tab) }))),
      h("section", { class: "card" }, tabBody[tab]()), h("p", { class: "small soft", style: "margin-top:14px" }, "The lender, its loans and its servers are invented.")));
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
  scrollTo(0, y);
}

async function start() {
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
  try {
    if (kept) { try { await take(kept); } catch { kept = null; } }
    if (!kept) await take(await api("/api/sample"));
    render();
  } catch (e) { root.replaceChildren(h("div", { class: "loading" }, h("p", {}, e.message), button("Try again", start, "main"))); }
}
start();
