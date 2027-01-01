const KEY = "policy-rollout-1";
const TABS = [["#workspaces", "Workspaces"], ["#release", "Release plan"]];
const ROUTES = {
  as_is: ["Ship as planned", "Apply the plan you have."],
  fix_first: ["Fix the jobs first", "Change each job today, then apply. Works only if the live policy accepts the new settings too."],
  override: ["Ship with a temporary override", "Widen only the rules that block a job, in this workspace only. The other rule changes ship now."],
  hold: ["Hold this workspace", "Leave it out of this release."],
};
const DONE = { as_is: "Ships as planned", fix_first: "Ships after job fixes", override: "Ships with override", hold: "Held" };
const done = (u) => (u.route === "as_is" && (u.moved || u.keep_access) ? "Ships after a code edit" : DONE[u.route]);
const WORD = { refused: "Refused", unknown: "Cannot tell", already: "Fails already", passes: "Passes", untouched: "Not touched" };

const $ = (s) => document.querySelector(s);
const main = $("#main");
let state = fresh();
let result = null;
let asked = 0;
let form = null;

function fresh() {
  return { decisions: {}, apply_at: "", workspaces: null, unit: null };
}

/** An element. Text always goes in as text, never as markup. */
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "list" && k !== "for") el[k] = v;
    else if (v !== undefined) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter((x) => x !== null && x !== undefined && x !== false));
  return el;
}

const short = (unit) => unit.replace(/\/cluster-policies$/, "");
const plain = (v) => (v === null || v === undefined ? "not set" : typeof v === "string" ? v : JSON.stringify(v));
const say = (text) => { $("#live").textContent = ""; $("#live").textContent = text; };
const count = (n, one, many) => `${n} ${n === 1 ? one : many || one + "s"}`;

function when(iso) {
  return new Date(iso).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" }) + " UTC";
}

function gap(iso) {
  const min = Math.round((new Date(iso) - new Date(result.apply_at)) / 60000);
  if (min < 120) return `${count(min, "minute")} after the apply`;
  return min < 2880 ? `${Math.round(min / 60)} hours after the apply` : `${Math.round(min / 1440)} days after the apply`;
}

function rule(r) {
  if (!r) return "no rule";
  const end = r.isOptional ? ", may be left out" : ["fixed", "forbidden"].includes(r.type) ? "" : ", required";
  const low = r.minValue, high = r.maxValue;
  const text = {
    fixed: () => `always ${plain(r.value)}`,
    forbidden: () => "must not be set",
    allowlist: () => `one of ${(r.values || []).map(plain).join(", ")}`,
    blocklist: () => `none of ${(r.values || []).map(plain).join(", ")}`,
    regex: () => `matches ${plain(r.pattern)}`,
    range: () => (low === undefined ? `at most ${plain(high)}` : high === undefined ? `at least ${plain(low)}` : `${plain(low)} to ${plain(high)}`),
    unlimited: () => "any value",
  }[r.type];
  return text ? text() + end : plain(r);
}

function save() {
  try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* too large or switched off: the page works, a reload starts over */ }
}

async function refresh(message) {
  const mine = ++asked;
  save();
  main.setAttribute("aria-busy", "true");
  let body, problem = "";
  try {
    const { decisions, apply_at, workspaces } = state;
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decisions, apply_at, workspaces }),
      signal: AbortSignal.timeout(30000),
    });
    body = await res.json().catch(() => ({}));
    if (!res.ok) problem = body.error || `The server answered ${res.status}. Try again in a moment.`;
  } catch {
    problem = "The server cannot be reached. Your choices are still here. Try again in a moment.";
  }
  if (mine !== asked) return null;
  if (!problem && form && body.errors.length) problem = body.errors[0].error;
  main.removeAttribute("aria-busy");
  if (problem) { showProblem(problem); return problem; }
  result = body;
  const units = ordered();
  if (!units.some((u) => u.unit === state.unit)) state.unit = units[0]?.unit || null;
  save();
  draw();
  if (message) say(message);
  return "";
}

function showProblem(text) {
  say(text);
  if (form) { const box = $("#form-error"); if (box) { box.textContent = text; box.scrollIntoView({ block: "center" }); } return; }
  const old = $("#problem");
  const box = h("div", { id: "problem", className: "error" }, text + " ", h("button", { type: "button", onclick: () => refresh() }, "Try again"));
  if (old) old.replaceWith(box); else if (result) main.prepend(box); else main.replaceChildren(box);
}

const ordered = () => [...result.units].sort((a, b) => (b.live_refused > 0) - (a.live_refused > 0));
/** Keep the order steady while choices change what is refused. */
let order = [];
function listUnits() {
  const names = new Set(result.units.map((u) => u.unit));
  if (order.length !== names.size || !order.every((n) => names.has(n))) order = ordered().map((u) => u.unit);
  return order.map((n) => result.units.find((u) => u.unit === n));
}

const decision = (unit) => (state.decisions[unit] ||= { route: null, looked: [], moved: false, keep_access: false, fixes: {} });

function draw() {
  const focus = document.activeElement?.id;
  const open = new Set([...main.querySelectorAll("details[open]")].map((d) => d.dataset.key));
  const view = location.hash === "#release" ? drawRelease() : drawWorkspaces();
  main.replaceChildren(drawStart(), drawVerdict(), drawTabs(), view);
  main.querySelectorAll("details").forEach((d) => { if (open.has(d.dataset.key)) d.open = true; });
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
}

function drawStart() {
  if (result.own) return h("p", { className: "start" }, h("b", {}, "This is your own plan. "), "It is checked for an apply right now, unless you change the time. Reset sample data brings the sample back.");
  return h("p", { className: "start" }, h("b", {}, `Invented sample: one policy change, ${result.summary.workspaces} workspaces. `), result.summary.held
    ? "Start here: open a workspace marked Held, see why its jobs are refused, and choose a route."
    : "No workspace is held. Open the release plan.");
}

function drawVerdict() {
  const before = result.untouched_plan, now = result.summary;
  const p = before.plan;
  const bad = before.refused > 0;
  const first = before.first ? `The first is due ${when(before.first)}, ${gap(before.first)}.` : "";
  const runs = [before.runs_in_a_day ? `${count(before.runs_in_a_day, "scheduled start")} lost in the first 24 hours` : "",
    before.no_time ? `${count(before.no_time, "job")} without a clock time` : ""].filter(Boolean).join(", plus ");
  const at = new Date(result.apply_at).toISOString().slice(0, 16);
  return h("section", { className: "verdict", "aria-label": "What the plan says and what would happen" },
    h("div", { className: "box" },
      h("h2", {}, "Terraform says"),
      h("p", { className: "big" }, result.errors.length ? "Not every plan can be read" : "Plans made, no errors"),
      h("p", {}, `${p.add} to add, ${p.change} to change, ${p.destroy} to destroy, in ${count(before.workspaces, "workspace")}.`)),
    h("div", { className: "box " + (bad ? "bad" : "good") },
      h("h2", {}, "After a plain apply"),
      h("p", { className: "big" }, bad ? `${before.refused} of ${count(before.jobs, "job")} could not start` : "No job would be refused"),
      h("p", {}, [first, runs && runs + "."].filter(Boolean).join(" ") || "Jobs marked “Cannot tell” still need a look.")),
    h("div", { className: "box" },
      h("h2", {}, "Your release"),
      h("p", { className: "big" }, `${now.ships} of ${now.workspaces} workspaces ship`),
      h("p", {}, now.held ? `${now.held} held. Pick a route for each below.` : "None is held. Open the release plan."),
      h("label", { className: "time" }, "Apply at (UTC) ",
        h("input", { id: "apply-at", type: "datetime-local", value: at, min: "2000-01-01T00:00", max: "2100-12-31T00:00", onchange: (e) => {
          if (!e.target.value) { e.target.value = at; return; }
          state.apply_at = e.target.value; refresh("Checked for the new time.");
        } }))));
}

function drawTabs() {
  const tab = (hash, text) => h("a", { href: hash, id: "tab-" + hash.slice(1), "aria-current": (location.hash === "#release") === (hash === "#release") ? "page" : undefined }, text);
  return h("nav", { "aria-label": "Views" }, TABS.map(([hash, text]) => tab(hash, text)));
}

function drawWorkspaces() {
  const units = listUnits();
  const u = units.find((x) => x.unit === state.unit);
  const list = h("ul", { className: "units" }, units.map((x) => h("li", {},
    h("button", { type: "button", id: "unit-" + x.unit, "aria-pressed": String(x === u), onclick: () => {
      state.unit = x.unit; save(); draw();
      if (matchMedia("(max-width: 900px)").matches) $("#detail").scrollIntoView({ behavior: "smooth" });
    } },
      h("strong", {}, short(x.unit)),
      h("span", {}, x.live_refused && x.route === "hold" ? h("b", { className: "red" }, `${x.live_refused} of ${count(x.jobs.length, "job")} refused`)
        : x.live_refused ? `${count(x.live_refused, "job")} to move ${x.route === "override" ? "after" : "before"} the apply`
        : x.counts.unknown ? `${count(x.counts.unknown, "job")} to look at` : "no job refused"),
      h("span", { className: "pill " + (x.route === "hold" ? "held" : "ship") }, done(x))))),
    result.errors.map((e) => h("li", { className: "error" }, h("strong", {}, e.unit), " ", e.error)));
  return h("div", { className: "split" }, h("section", { "aria-label": "Workspaces" }, h("h2", {}, "Workspaces"), list), u ? drawDetail(u) : h("p", {}, "No plan could be read."));
}

function drawDetail(u) {
  const d = decision(u.unit);
  const live = u.jobs.filter((j) => j.status === "refused" && !j.paused);
  const look = u.jobs.filter((j) => j.status === "unknown" && !j.paused);
  const rest = u.jobs.filter((j) => !live.includes(j) && !look.includes(j));
  const lost = count(live.length, "job");
  return h("section", { id: "detail", "aria-label": "Workspace " + short(u.unit) },
    h("h2", {}, short(u.unit)),
    h("p", { className: "lead" }, u.team ? `${u.team}. ` : "", u.production ? "Production. " : "Test workspace. ",
      live.length ? `${lost} could not start after a plain apply.` + (u.first ? ` First: ${when(u.first)}.` : "") : "The plan stops no job that this check can judge."),
    live.length > 0 && h("ul", { className: "brief" }, live.map((j) => h("li", {}, h("b", {}, j.name), ` (${j.first ? when(j.first) : j.starts.toLowerCase()}): `, j.findings.filter((f) => f.state === "refused").map((f) => f.rule && f.value === null ? `${f.path} is missing.` : `${f.rule ? f.path + ": " : ""}${f.reason}`).join(" ")))),
    planEdit(u, d),
    h("h3", {}, "Route for this workspace"),
    h("div", { className: "routes" }, Object.keys(ROUTES).map((r) => routeButton(u, d, r))),
    u.route === "override" && overrideBox(u),
    u.saving !== 0 && h("p", { className: "note" }, u.saving > 0
      ? `The chosen node types save about $${u.saving.toLocaleString("en-US")} a month, once the jobs have moved. Node hours of the last 30 days times the difference in price, for the same run time.`
      : `The chosen node types cost about $${(-u.saving).toLocaleString("en-US")} more a month, for the same run time.`),
    live.length > 0 && h("h3", {}, `Could not start (${live.length})`),
    live.some((j) => j.findings.some((f) => f.suggest?.value != null && f.chosen === undefined)) &&
      h("button", { type: "button", id: "suggested", onclick: () => useSuggested(u, live) }, "Use the suggested values"),
    live.map((j) => jobCard(u, d, j)),
    (look.length > 0 || u.other.some((o) => o.action !== "update" && o.action !== "create")) && h("h3", {}, "Needs a look"),
    look.map((j) => jobCard(u, d, j)),
    u.other.length > 0 && otherChanges(u, d),
    h("details", { "data-key": "rest" + u.unit }, h("summary", {}, `Other jobs (${rest.length})`), rest.map((j) => jobCard(u, d, j))),
    u.gaps.map((g) => h("p", { className: "note" }, h("b", {}, "The limit has a hole. "), g)),
    h("h3", {}, `Rules that change (${u.rules.length})`), rulesTable(u));
}

function routeButton(u, d, r) {
  const why = u.why_not[r];
  const shut = why.length > 0;
  const on = u.route === r && !(r === "hold" && !u.asked);
  return h("div", { className: "route" + (on ? " on" : "") + (shut ? " shut" : "") },
    h("button", { type: "button", id: "route-" + r, disabled: shut, "aria-pressed": String(on), onclick: () => {
      d.route = r; refresh(`${short(u.unit)}: ${ROUTES[r][0]}.`);
    } }, ROUTES[r][0]),
    u.recommended === r && r !== "hold" && h("span", { className: "pill ship" }, "Suggested"),
    h("p", {}, r === "as_is" && (u.moved || u.keep_access) ? "Apply the new plan that you make after the code edit." : ROUTES[r][1]),
    shut && h("p", { className: "why" }, h("b", {}, "Not open: "), why[0], why.length > 1 && h("details", { "data-key": "why" + r + u.unit },
      h("summary", {}, count(why.length - 1, "more reason")), h("ul", {}, why.slice(1).map((w) => h("li", {}, w))))));
}

function code(text, label) {
  return h("div", { className: "code" }, h("button", { type: "button", onclick: (e) => copy(e.target, text) }, label || "Copy"), h("pre", { tabIndex: 0 }, text));
}

async function copy(button, text) {
  const old = button.dataset.text || (button.dataset.text = button.textContent);
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; }
  catch { button.textContent = "Select the text and copy it"; }
  setTimeout(() => { button.textContent = old; }, 1800);
}

function planEdit(u, d) {
  const box = [];
  if (u.rename.length) {
    const text = u.rename.map((r) => `moved {\n  from = ${r.from}\n  to   = ${r.to}\n}`).join("\n");
    box.push(h("div", { className: "edit" },
      h("h3", {}, "The policy was renamed in the code"),
      h("p", {}, "Terraform reads the new name as: delete the old policy, make a new one. The new policy gets a new id, and each job still asks for the old id. A moved block tells Terraform that it is the same policy."),
      code(text), toggle(u, d, "moved", "Add the moved blocks", "Take the moved blocks out")));
  }
  if (u.lost_access.length) {
    box.push(h("div", { className: "edit" },
      h("h3", {}, "A group loses the policy"),
      h("p", {}, `The plan takes ${u.lost_access.join(", ")} off the list of who may use this policy. Terraform writes the whole list, so a name that is missing in the code is removed.`),
      toggle(u, d, "keep_access", `Keep ${u.lost_access.join(", ")} on the list`, `Let the plan remove ${u.lost_access.join(", ")}`)));
  }
  return box;
}

function toggle(u, d, key, on, off) {
  return h("p", {}, h("button", { type: "button", id: "edit-" + key, "aria-pressed": String(d[key]), onclick: () => {
    d[key] = !d[key]; refresh(d[key] ? "Checked again with this edit." : "The edit is out again.");
  } }, d[key] ? off : on), d[key] && h("span", { className: "ok" }, u.live_refused ? "" : " Checked again with this edit: no job is refused. Make a new plan before you apply."));
}

function overrideBox(u) {
  return h("div", { className: "edit" },
    h("h3", {}, "The override for this workspace"),
    h("p", {}, h("b", {}, "Checked again with these rules: no live job is refused. "), "Each one accepts what the old rule accepts and what the new rule accepts, so the jobs can move one by one. Delete the entries when the last job has moved."),
    Object.values(u.override).map((r) => code(JSON.stringify(r, null, 2))));
}

function useSuggested(u, live) {
  const d = decision(u.unit);
  for (const j of live) for (const f of j.findings) {
    if (f.suggest?.value != null && f.chosen === undefined) setValue(d, j, f, f.suggest.value);
  }
  refresh("Suggested values filled in and checked.");
}

function setValue(d, j, f, value) {
  const fix = (d.fixes[j.job_id] ||= { values: {}, merged: false });
  const key = `${f.cluster}|${f.path}`;
  if (value === "") delete fix.values[key]; else fix.values[key] = value;
  fix.merged = false;
}

function jobCard(u, d, j) {
  const time = j.first ? `Next start ${when(j.first)}` : j.starts;
  const fix = j.fix;
  return h("article", { className: "job " + j.status },
    h("h4", {}, j.name, h("span", { className: "pill " + (j.status === "refused" ? "held" : j.status === "passes" ? "ship" : "") }, WORD[j.status])),
    h("p", { className: "meta" }, `Job ${j.job_id}. ${time}. ${j.runs_as ? `Runs as ${j.runs_as}.` : "The file does not say who it runs as."} `, j.bundle ? "Managed by a bundle. " : "", j.paused ? "Paused." : ""),
    j.paused && j.status === "refused" && h("p", {}, "Paused, so it does not block the release. It would be refused when somebody resumes it."),
    j.status === "already" && h("p", {}, "The live policy refuses this job too. The plan does not make it worse, so it does not block the release."),
    j.findings.map((f) => finding(u, d, j, f)),
    fix && fix.state !== "none" && fixResult(u, d, j, fix),
    j.status === "unknown" && h("label", { className: "check" }, h("input", { type: "checkbox", id: "look-" + j.job_id, checked: j.looked, onchange: (e) => look(u, d, j.job_id, e.target.checked) }), " I looked at it in the workspace, and it can ship"));
}

function look(u, d, id, on) {
  d.looked = d.looked.filter((x) => x !== id);
  if (on) d.looked.push(id);
  refresh(on ? "Noted." : "Taken back.");
}

function finding(u, d, j, f) {
  if (!f.rule) return h("p", {}, f.reason);
  const rows = [["Field", h("code", {}, f.path)], ["Job has", h("code", {}, plain(f.value))], ["Live rule", rule(f.old_rule)], ["New rule", rule(f.rule)]];
  return h("div", { className: "finding" },
    h("dl", {}, rows.map(([k, v]) => h("div", {}, h("dt", {}, k), h("dd", {}, v)))),
    h("p", {}, f.reason),
    f.suggest && !j.paused && control(d, j, f));
}

function control(d, j, f) {
  const s = f.suggest, id = `fix-${j.job_id}-${f.cluster}-${f.path}`;
  const change = (value, text) => { setValue(d, j, f, value); refresh(text || `${j.name}: checked with the new value.`); };
  let input;
  if (s.kind === "choose") {
    input = h("select", { id, onchange: (e) => change(e.target.value) }, h("option", { value: "" }, "Choose a value"),
      s.options.map((o) => h("option", { value: String(o), selected: String(f.chosen) === String(o) }, label(o) + (s.value === o ? " (suggested)" : ""))));
  } else if (s.kind === "remove") {
    input = h("button", { type: "button", id, onclick: () => change(f.chosen === null ? "" : null) }, f.chosen === null ? "Keep the field" : "Take the field out");
  } else if (s.kind === "set") {
    input = h("button", { type: "button", id, onclick: () => change(f.chosen === undefined ? s.value : "") }, f.chosen === undefined ? `Set to ${plain(s.value)}` : "Undo");
  } else {
    input = h("input", { id, type: s.kind === "number" ? "number" : "text", value: f.chosen ?? "", maxLength: 300, autocomplete: "off", placeholder: s.value != null ? `suggested: ${s.value}` : "", onchange: (e) => change(e.target.value.trim()) });
  }
  return h("div", { className: "control" }, s.kind === "set" || s.kind === "remove" ? h("span", {}, "New value ") : h("label", { htmlFor: id }, "New value "), input, h("small", {}, s.why));
}

function label(node) {
  const t = result.node_types[node];
  return t ? `${node}: ${t.vcpus} cores, ${t.memory_gb} GB, ${t.arch}, $${t.usd_per_hour.toFixed(2)}/h` : plain(node);
}

function fixResult(u, d, j, fix) {
  if (fix.state === "incomplete") return h("div", { className: "fix" }, h("b", {}, "Still refused."), h("ul", {}, fix.left.map((l) => h("li", {}, h("code", {}, l.path), " ", l.reason))));
  return h("div", { className: "fix ready" },
    h("p", {}, h("b", {}, "Passes the new policy. "), fix.fits_old
      ? "It passes the live policy too, so this job can change before the apply."
      : h("span", { className: "red" }, "The live policy refuses it, so this job cannot change before the apply, and it cannot start after it. An override breaks the deadlock.")),
    !fix.fits_old && h("ul", {}, fix.old_refuses.map((l) => h("li", {}, "Live rule on ", h("code", {}, l.path), ": ", l.reason))),
    fix.notes.map((n) => h("p", {}, n)),
    fix.saving !== null && h("p", {}, fix.saving >= 0 ? `About $${fix.saving.toFixed(2)} less a month.` : `About $${(-fix.saving).toFixed(2)} more a month.`),
    j.bundle && h("label", { className: "check" }, h("input", { type: "checkbox", id: "merged-" + j.job_id, checked: fix.merged, onchange: (e) => {
      d.fixes[j.job_id].merged = e.target.checked; refresh("Noted.");
    } }), " The team has merged and deployed this in its bundle"));
}

function otherChanges(u, d) {
  const hard = u.other.filter((o) => o.action === "delete" || o.action === "replace");
  return h("div", { className: "edit" }, h("p", {}, "The plan also changes things that this check does not judge:"),
    h("ul", {}, u.other.slice(0, 50).map((o) => h("li", {}, `${o.action}: `, h("code", {}, o.address)))),
    hard.length > 0 && h("label", { className: "check" }, h("input", { type: "checkbox", id: "look-other", checked: u.other_looked, onchange: (e) => look(u, d, "other", e.target.checked) }), " I looked at the deletes and replacements"));
}

function rulesTable(u) {
  const over = u.route === "override";
  return h("div", { className: "scroll" }, h("table", {},
    h("thead", {}, h("tr", {}, ["Field", "Live rule", "New rule", over ? "In this release" : ""].filter(Boolean).map((t) => h("th", {}, t)))),
    h("tbody", {}, u.rules.map((r) => h("tr", {}, h("td", {}, h("code", {}, r.path)), h("td", {}, rule(r.before)), h("td", {}, rule(r.after)),
      over && h("td", {}, r.wide ? h("b", {}, "Waits: " + rule(r.wide)) : "Ships now"))))));
}

function drawRelease() {
  return h("section", { className: "release", "aria-label": "Release plan" },
    h("div", { className: "row" }, h("h2", {}, "Release plan"), h("button", { type: "button", onclick: (e) => copy(e.target, result.markdown) }, "Copy the whole plan")),
    h("p", {}, "Built from your choices, in the order to do it. This page runs nothing."),
    h("ol", {}, result.release.map((s) => h("li", {}, h("h3", {}, s.title), s.text && h("p", {}, s.text),
      h("ul", {}, s.items.map((i) => h("li", {}, h("p", {}, h("b", {}, i.title)), i.text && h("p", {}, i.text), i.code && code(i.code))))))));
}

/* -- the visitor's own files ------------------------------------------------------------------------------- */

function openForm() {
  asked++; // an answer that is still on its way must not draw over the form
  main.removeAttribute("aria-busy");
  form = { unit: "", plan: "", jobs: "", groups: "", production: true, ...state.workspaces?.[0] };
  drawForm();
}

function drawForm() {
  const area = (key, title, help) => {
    const text = h("textarea", { id: "own-" + key, rows: 7, spellcheck: false, value: form[key], oninput: (e) => { form[key] = e.target.value; } });
    return h("div", { className: "field" }, h("label", { htmlFor: "own-" + key }, title), h("small", {}, help), text,
      h("label", { className: "file" }, "or choose a file ", h("input", { type: "file", accept: ".json,application/json", onchange: async (e) => {
        const file = e.target.files[0];
        if (!file) return;
        if (file.size > 2e6) { $("#form-error").textContent = "This file is larger than 2 MB. Use the command line for it."; return; }
        form[key] = text.value = await file.text();
      } })));
  };
  main.replaceChildren(h("form", { className: "own", onsubmit: submitForm, noValidate: true },
    h("h2", {}, "Check my own plan"),
    h("p", {}, "One workspace at a time. A plan can hold secrets: take them out first. The server reads the files for this check and does not store or log them. Your browser keeps them until you close the tab or press Reset sample data."),
    h("p", {}, h("button", { type: "button", id: "example", onclick: fillExample }, "Fill in an example to edit")),
    h("div", { className: "field" }, h("label", { htmlFor: "own-unit" }, "Terragrunt unit or workspace name"),
      h("input", { id: "own-unit", type: "text", maxLength: 200, value: form.unit, oninput: (e) => { form.unit = e.target.value; } })),
    area("plan", "Plan JSON", "From terraform show -json tfplan, or tfplan.json from terragrunt run --all --json-out-dir."),
    area("jobs", "Job list", "From databricks jobs list --expand-tasks -o json. That list leaves out who a job runs as. If the plan changes who may use the policy, add run_as_user_name from databricks jobs get."),
    area("groups", "Groups, if the plan changes who may use the policy", '{"group name": ["member", "member"]}'),
    h("p", { id: "form-error", className: "why", role: "alert" }),
    h("div", { className: "row start" }, h("button", { type: "submit", className: "primary", id: "run-own" }, "Check this plan"),
      h("button", { type: "button", onclick: () => { location.hash = "#workspaces"; } }, "Back"))));
  window.scrollTo(0, 0);
}

async function fillExample() {
  try {
    const res = await fetch("/api/example", { signal: AbortSignal.timeout(20000) });
    if (!res.ok) throw new Error();
    const x = await res.json();
    form = { ...form, unit: x.unit, plan: JSON.stringify(x.plan, null, 1), jobs: JSON.stringify(x.jobs, null, 1), groups: JSON.stringify(x.groups) };
    drawForm();
  } catch { $("#form-error").textContent = "The example could not be loaded. Try again in a moment."; }
}

async function submitForm(e) {
  e.preventDefault();
  const missing = [["unit", "a workspace name"], ["plan", "the plan JSON"], ["jobs", "the job list"]].filter(([k]) => !form[k].trim()).map(([, t]) => t);
  if (missing.length) { $("#form-error").textContent = `Still needed: ${missing.join(", ")}.`; return; }
  const before = [state, order];
  state = { ...fresh(), workspaces: [{ ...form }], unit: form.unit.trim(), apply_at: new Date().toISOString().slice(0, 16) };
  order = [];
  $("#form-error").textContent = "Checking…";
  // The form stays as it is until the answer is good.
  const send = $("#run-own");
  send.disabled = true;
  const problem = await refresh("Your plan is checked.");
  send.disabled = false;
  if (problem) { [state, order] = before; save(); return; }
  if (problem === "") { form = null; location.hash = "#workspaces"; window.scrollTo(0, 0); }
}

$("#own").addEventListener("click", () => { if (location.hash !== "#own") location.hash = "#own"; });
$("#reset").addEventListener("click", () => {
  state = fresh(); form = null; order = [];
  if (location.hash) history.replaceState(null, "", "#workspaces");
  refresh("The sample is back as it was.").then(() => window.scrollTo(0, 0));
});
/** The form has an address of its own, so that Back leaves the form and not the site. */
window.addEventListener("hashchange", () => {
  if (location.hash === "#own") { openForm(); return; }
  const left = form;
  form = null;
  if (result && !left) { draw(); window.scrollTo({ top: Math.min(window.scrollY, main.offsetTop) }); } else refresh();
});

try { state = { ...fresh(), ...JSON.parse(sessionStorage.getItem(KEY) || "{}") }; } catch { state = fresh(); }
if (location.hash === "#own") openForm(); else refresh();
