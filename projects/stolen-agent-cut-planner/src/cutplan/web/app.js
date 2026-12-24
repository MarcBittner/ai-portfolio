const $ = (id) => document.getElementById(id);
const KEEP = "stolen-agent-cut-planner";
const TEXTS = ["iam", "cluster", "log", "inventory"], NUMBERS = ["window", "days", "approvals"];
const HOW = { narrow: "Cut", approve: "On approval", split: "Own account" };
const EFFECT = { stops: ["Stops", "bad"], unknown: ["Not allowed today", "warn"], approval: ["Needs approval", "warn"], works: ["Works", "ok"] };
const ORDER = Object.keys(EFFECT);
const MOST = 100;
let input = null, plan = null, asked = 0, loading = false;

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className = v;
    else if (k in node && !k.includes("-")) node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return node;
}
const button = (text, go) => el("button", { type: "button", onclick: go }, text);
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const names = (list) => list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
const short = (w) => w.split("/").pop().replace(/^person:/, "");
const td = (h, cls, ...kids) => el("td", { "data-h": h, class: cls }, ...kids);
const chip = (text, cls) => el("span", { class: `chip ${cls}` }, text);
const table = (id, heads, rows) => $(id).replaceChildren(el("thead", {}, el("tr", {}, heads.map((x) => el("th", {}, x)))), el("tbody", {}, rows));
const errors = (box, list) => { box.hidden = !list.length; box.replaceChildren(...list.map((x) => el("li", {}, x))); };
const remember = () => { try { localStorage.setItem(KEEP, JSON.stringify(input)); } catch { /* private window or too large: nothing is remembered */ } };

class Refused extends Error { constructor(list) { super(list[0]); this.list = list; } }

async function call(path, body) {
  let res;
  try {
    res = await fetch(`api/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000) });
  } catch { throw new Refused(["The server did not answer. Your input is still here. Try again."]); }
  if (res.ok) return res;
  throw new Refused((await res.json().catch(() => ({}))).errors || [`The server refused this (${res.status}).`]);
}

/** Plan with `next`; it becomes the current input only when the server accepts it. */
async function replan(next, box = $("errors")) {
  const mine = ++asked;
  try {
    const got = await (await call("plan", next)).json();
    if (mine !== asked) return false;
    input = next; plan = got;
    errors($("errors"), []); errors($("ownerrors"), []); $("answer").classList.remove("dim");
    remember(); draw();
    return true;
  } catch (e) {
    if (!(e instanceof Refused)) throw e;
    if (mine === asked) {
      errors(box, [...e.list, ...(plan ? ["The plan on this page is still the one from before."] : [])]);
      if (box === $("errors")) $("answer").classList.add("dim");
    }
    return false;
  }
}

function drawTop() {
  const agents = plan.stolen.map(short), risk = plan.jewels.filter((j) => j.before.length), open = plan.jewels.filter((j) => j.after.length);
  const total = plan.jewels.length, who = agents.length > 3 ? `these ${agents.length} workloads` : names(agents);
  $("question").textContent = !agents.length ? "Suppose an AI agent is hijacked tonight. How far does it get?"
    : `Suppose ${who} ${agents.length > 1 ? "are" : "is"} hijacked tonight. How far does the attacker get?`;
  const stopped = [...new Set(plan.stopped.map((r) => short(r.workload)))];
  const today = `To ${risk.length} of ${count(total, "crown jewel")}.`;
  $("answer").textContent = !agents.length ? "Choose at least one agent below."
    : !risk.length ? `To none of the ${count(total, "crown jewel")}.`
    : !plan.changes.length ? `${today} Nothing that fits these limits closes a path.`
    : `${today} ${count(plan.changes.length, "change")} in ${count(plan.days, "day")} ${open.length ? `leave ${open.length} open` : "close every path"}, ${stopped.length ? `but would stop ${stopped.length > 3 ? count(stopped.length, "workload") : names(stopped)}` : "and nothing in the log stops"}.`;
  const t = plan.tidy;
  $("compare").textContent = t && plan.changes.length ? `The usual least-privilege clean-up, all ${t.permissions} permissions cut to what was used, takes ${count(t.days, "day")} and ${t.open.length ? `still leaves ${t.open.length} open` : "closes them too"}.` : "";
}

function drawNext() {
  const box = $("next"), all = plan.all_closed, log = plan.log.days, open = plan.jewels.filter((j) => j.after.length);
  const say = (text, name, go) => { box.hidden = false; box.replaceChildren(el("b", {}, "Next step"), el("span", {}, text), button(name, go)); };
  if (plan.stopped.length && input.window < log) {
    const s = plan.stopped[0];
    say(`${short(s.workload)} last ran ${count(s.days_ago, "day")} ago. ${count(input.window, "day")} of log cannot show that. The log has ${log}.`, "Use the whole log", () => replan({ ...input, window: log }));
  } else if (all && all.days > input.days) {
    say(`${count(all.days, "day")} would close every path${all.stops_nothing ? " and stop nothing in the log" : ""}.`, "Plan with these days", () => replan({ ...input, days: all.days }));
  } else if (plan.needs_approvals) {
    say(`People use a permission on the path to ${names(open.map((j) => j.name))}. Closing it takes ${count(plan.needs_approvals, "approval")} a week.`, "Allow these approvals", () => replan({ ...input, approvals: plan.needs_approvals }));
  } else if (open.some((j) => j.needed_by_stolen.length)) {
    const j = open.find((x) => x.needed_by_stolen.length);
    say(`${names(j.needed_by_stolen.map(short))} needs ${j.name} for its own work. No permission change can close that. The work itself has to move.`, "Show who uses what", () => $("replay").scrollIntoView());
  } else if (plan.changes.length && !open.length) {
    say("Every path in these files is closed. Give each owner their part.", "Download the handover", download);
  } else box.hidden = true;
}

function drawWho() {
  const on = new Set(plan.stolen);
  $("whosum").textContent = `Stolen: ${plan.stolen.length > 3 ? count(plan.stolen.length, "workload") : names(plan.stolen) || "none"}. Change`;
  $("agents").replaceChildren(...plan.workloads.map((w) => el("label", {}, el("input", { type: "checkbox", checked: on.has(w.name), onchange: (e) => {
    const next = new Set(plan.stolen);
    if (e.target.checked) next.add(w.name); else next.delete(w.name);
    replan({ ...input, stolen: [...next] }).then((ok) => { if (!ok) drawWho(); });
  } }), ` ${w.name} `, el("small", {}, w.reads ? `reads ${w.reads}` : `runs as ${w.account}`))));
}

function drawJewels() {
  const way = (steps, struck) => el("ol", { class: "way" }, steps.map((s) => el("li", {}, struck && s.cut ? [el("s", {}, s.says), el("b", {}, ` cut in ${s.cut}`)] : s.says)));
  table("jewels", ["Crown jewel", "After the plan", "The path there today"], plan.jewels.map((j) => {
    const state = !plan.stolen.length ? chip("No agent chosen", "warn") : !j.before.length ? chip("Out of reach today", "ok") : j.after.length ? chip("Still reachable", "bad") : chip("Closed", "ok");
    const other = j.after.length > 0 && j.before.some((s) => s.cut);
    return el("tr", {}, td("Jewel", "name", el("div", {}, el("b", {}, j.name), el("small", {}, `Weight ${j.weight} of 10`))),
      td("After", "", el("div", {}, state, j.needed_by_stolen.length > 0 && el("small", {}, `${names(j.needed_by_stolen.map(short))} uses it itself`))),
      td("Path", "", j.before.length ? el("div", {}, way(j.before, true), other && [el("small", {}, "This path stays open:"), way(j.after, false)]) : "No path found"));
  }));
}

function drawChanges() {
  const jobs = plan.changes.some((c) => c.how.includes("split"));
  $("changenote").textContent = !plan.changes.length ? "No change in this plan."
    : `${!plan.approvals ? "No approvals" : plan.approvals < 1 ? "Less than one approval a week" : `About ${count(Math.round(plan.approvals * 10) / 10, "approval")} a week`} in this plan. The days are standard estimates: 1 to cut a permission, 0.5 if nobody used it, 2 more for an approval role${jobs ? ", 3 more to give a job its own account" : ""}.`;
  table("changes", ["Owner", "Permission", "What to do", "Evidence in the log", "Days"], plan.changes.map((c) => el("tr", {},
    td("Owner", "owner", c.owner), td("Permission", "name", el("div", {}, el("b", {}, c.name), el("small", {}, c.text))),
    td("Do", "", el("div", {}, c.how.map((h) => chip(HOW[h], "ok")), " ", c.what, c.without.length > 0 && el("small", {}, `Without it the attacker still reaches: ${names(c.without)}`))), td("Evidence", "", c.evidence), td("Days", "n", String(c.days)))));
  $("download").disabled = $("showfiles").disabled = !plan.changes.length;
  $("diffs").hidden = true; $("showfiles").textContent = "Show the changed files";
}

function drawReplay() {
  const by = new Map();
  for (const r of plan.replay) by.set(r.workload, [...(by.get(r.workload) || []), r]);
  const rows = [...by].map(([name, list]) => ({ name, list, worst: Math.min(...list.map((r) => ORDER.indexOf(r.effect))) })).sort((a, b) => a.worst - b.worst || a.name.localeCompare(b.name));
  $("replaynote").textContent = `All ${plan.log.days} days of the log, ${plan.log.first} to ${plan.log.last}, are replayed against the changed files. A job that runs less often than the log is long cannot be seen here. Ask its owner.${rows.length > MOST ? ` The first ${MOST} of ${rows.length} are shown.` : ""}`;
  table("replay", ["Afterwards", "Who", "What they used", "Last used"], rows.slice(0, MOST).map(({ name, list, worst }) => {
    const [text, cls] = EFFECT[ORDER[worst]], hit = list.filter((r) => ORDER.indexOf(r.effect) === worst), now = [...new Set(hit.filter((r) => r.now !== r.identity).map((r) => r.now))];
    const last = hit.reduce((a, r) => Math.min(a, r.days_ago), Infinity);
    return el("tr", {}, td("Afterwards", "", chip(text, cls)), td("Who", "name", name),
      td("Used", "", el("div", {}, hit.slice(0, 4).map((r) => el("div", {}, `${r.action} on ${r.resource.replace(/^arn:aws:[^:]*:[^:]*:[^:]*:/, "")}`)), hit.length > 4 && el("small", {}, `and ${hit.length - 4} more`), now.length > 0 && el("small", {}, `now through ${names(now)}`))),
      td("Last used", "n", last === 0 ? "on the last day" : `${count(last, "day")} before the end`));
  }));
}

function draw() {
  for (const k of NUMBERS) $(k).value = input[k];
  for (const k of TEXTS) if (document.activeElement !== $(k)) $(k).value = input[k];
  drawTop(); drawNext(); drawWho(); drawJewels(); drawChanges(); drawReplay();
  drawWarnings();
}

function drawWarnings() {
  errors($("errors"), [...(plan.exact ? [] : ["These files are too large to try every combination. A cheaper plan may exist."]), ...plan.warnings.slice(0, 6), ...(plan.warnings.length > 6 ? [`${plan.warnings.length - 6} more like these.`] : [])]);
}

$("showfiles").onclick = () => {
  const box = $("diffs"), show = box.hidden;
  box.hidden = !show; $("showfiles").textContent = show ? "Hide the changed files" : "Show the changed files";
  const paint = (line) => el("span", { class: line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : "" }, `${line}\n`);
  if (show) box.replaceChildren(...plan.diffs.slice(0, 60).map((d) => el("div", {}, el("b", {}, d.name), el("pre", { tabIndex: 0 }, d.diff.split("\n").slice(2).map(paint)))));
};

async function download() {
  if (loading) return;
  loading = true;
  try {
    const url = URL.createObjectURL(await (await call("handover", input)).blob());
    el("a", { href: url, download: "access-handover.zip" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    drawWarnings();
  } catch (e) { if (!(e instanceof Refused)) throw e; errors($("errors"), e.list); } finally { loading = false; }
}
$("download").onclick = download;

for (const k of NUMBERS) $(k).onchange = () => $(k).reportValidity() && replan({ ...input, [k]: Number($(k).value) });
$("limits").onsubmit = (e) => e.preventDefault();
$("own").onclick = async () => {
  $("own").disabled = true; $("own").textContent = "Checking…";
  const ok = await replan({ ...input, ...Object.fromEntries(TEXTS.map((k) => [k, $(k).value])), stolen: null }, $("ownerrors"));
  $("own").disabled = false; $("own").textContent = "Check these files";
  if (ok) { if (!plan.stolen.length) $("who").open = true; scrollTo(0, 0); }
};

async function fresh() {
  try {
    const res = await fetch("api/sample");
    if (!res.ok) throw new TypeError();
    return await res.json();
  } catch { errors($("errors"), ["The server did not answer. Reload the page in a moment."]); return null; }
}
$("reset").onclick = async () => {
  const sample = await fresh();
  if (sample && await replan(sample)) { $("who").open = false; for (const k of TEXTS) $(k).value = sample[k]; scrollTo(0, 0); }
};

let kept = null;
try { kept = JSON.parse(localStorage.getItem(KEEP)); } catch { /* unreadable: start with the sample */ }
if (!kept || !TEXTS.every((k) => typeof kept[k] === "string") || !await replan(kept)) {
  const sample = await fresh();
  if (sample) await replan(sample);
}
