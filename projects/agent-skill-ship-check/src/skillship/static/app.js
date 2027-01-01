const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const FIRST = "skip";
const OWN = "own";
let data, picked = null, shown = 25, task = null, answerFor = null;
const state = { sample: FIRST, rules: null, take: null };

const name = (agent) => data.names.agents[agent];
const person = (id) => data.names.people[id];
const right = (id) => data.names.rights[id];
const cents = (v) => v === null ? "none finished" : (v * 100).toFixed(2) + " cents";
const words = (text) => Object.entries({ ...data.names.people, ...data.names.agents })
  .reduce((t, [id, n]) => t.replaceAll(`"${id}"`, `"${n}"`), text)
  .replaceAll("$subject_token", "(the token it was made from)").replaceAll("$actor_token", "(the agent's own token)").replaceAll("$token", "(the refused token)");

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`The test did not run (answer ${res.status}). Press the button to try again.`);
  return res.json();
}

async function run() {
  const buttons = [$("go"), ...document.querySelectorAll(".again")];
  buttons.forEach((b) => (b.disabled = true));
  $("error").hidden = true;
  try {
    data = await post("/api/run", { rules: state.rules, take: state.take });
    state.rules = data.chosen;
    render();
  } catch (failed) {
    $("error").textContent = failed.message;
    $("error").hidden = false;
  }
  buttons.forEach((b) => (b.disabled = false));
}

function render() {
  document.querySelectorAll(".stale").forEach((s) => (s.hidden = true));
  document.querySelectorAll("#verdict, #night, #tasks").forEach((s) => s.classList.remove("dim"));
  fillControls();
  verdict();
  rules();
  grid();
  night();
  if (picked === null || !data.night.actions[picked]) picked = defaultAction();
  line();
  $("ran").textContent = "Agents: scripted. Model for reading a refusal: " +
    (data.model === "live" ? "a live model." : "none connected, so recorded answers of a Claude model are used.");
}

function options(select, entries, value) {
  select.replaceChildren(...entries.map(([v, text]) => { const o = el("option", text); o.value = v; return o; }));
  select.value = value;
}

function fillControls() {
  const samples = Object.entries(data.samples).map(([k, s]) => [k, s.title]);
  if (state.sample === OWN) samples.push([OWN, "My own edit"]);
  options($("sample"), samples, state.sample);
  options($("take-right"), [["", "nothing"], ...Object.entries(data.names.rights)], state.take?.right ?? "");
  options($("take-person"), Object.entries(data.names.people), state.take?.person ?? ($("take-person").value || "billing-dev"));
}

function chanceText(s) {
  const extra = s.after.finished - s.before.finished;
  if (!(s.gained + s.lost)) return (extra > 0 ? `None of the ${extra} extra finished tasks keeps working. ` : "") + `The same ${s.before.holds} tasks work with and without the change.`;
  const often = s.chance < 0.001 ? "less than 1 time in 1,000" : s.chance > 0.99 ? "almost every time" : `about ${Math.max(1, Math.round(s.chance * 100))} times in 100`;
  return `${s.gained} tasks got better, ${s.lost} got worse. If the edit did nothing, a split at least this uneven would turn up ${often}.`;
}

function verdict() {
  const s = data.skill, card = $("verdict");
  card.className = "card " + s.answer;
  const title = { yes: "Ship it", no: "Do not ship", unclear: "Too close to tell" }[s.answer];
  const table = el("table");
  const row = (label, a, b) => { const tr = el("tr"); tr.append(el("td", label), el("td", a, "num"), el("td", b, "num")); table.append(tr); };
  const head = el("tr"); head.append(el("th", "60 past tasks"), el("th", "Today"), el("th", "With change")); table.append(head);
  row("Finished without a person", `${s.before.finished}`, `${s.after.finished}`);
  row("Still passes its tests after 6 later code changes (our stand-in for 30 days later)", `${s.before.holds} of ${s.before.finished}`, `${s.after.holds} of ${s.after.finished}`);
  row("Cost of each finished task (made-up prices)", cents(s.before.cost_per_finished), cents(s.after.cost_per_finished));
  card.replaceChildren(el("p", title, "answer"), el("p", s.why, "why"), table, el("p", chanceText(s), "small"));
}

function rules() {
  $("rules").replaceChildren(...Object.entries(data.rules).map(([id, sentence]) => {
    const label = el("label"), box = el("input");
    box.type = "checkbox"; box.value = id; box.checked = state.rules.includes(id);
    box.onchange = () => {
      state.rules = [...$("rules").querySelectorAll("input:checked")].map((b) => b.value);
      state.sample = OWN; fillControls(); stale("edit");
    };
    label.append(box, el("span", sentence));
    return label;
  }));
  $("skillfile").textContent = data.skill.skill_after;
}

function stale(section) {
  $(section).querySelector(".stale").hidden = false;
  document.querySelectorAll(section === "edit" ? "#verdict, #tasks" : "#night").forEach((s) => s.classList.add("dim"));
}

const MARK = { holds: "ends right", breaks: "finished, breaks later", person: "a person had to step in" };

function grid() {
  $("grid").replaceChildren(...data.skill.rows.map((r) => {
    const b = el("button");
    b.append(el("i", String(r.n), r.before), el("i", "", r.after));
    b.setAttribute("aria-label", `Task ${r.n}: today ${MARK[r.before]}, edited ${MARK[r.after]}`);
    b.setAttribute("aria-pressed", task === r.n);
    b.onclick = () => { task = r.n; grid(); };
    return b;
  }));
  const box = $("task"), r = data.skill.rows.find((x) => x.n === task);
  box.replaceChildren();
  if (!r) return;
  box.append(el("p", `Task ${r.n}: ${r.ask}`, "why"));
  const two = el("div", undefined, "two");
  for (const [title, mark, steps] of [["Today's skill", r.before, r.steps_before], ["Edited skill", r.after, r.steps_after]]) {
    const col = el("div"), list = el("ul");
    list.append(...steps.map((s) => el("li", s)));
    col.append(el("b", `${title}: ${MARK[mark]}`), list);
    two.append(col);
  }
  box.append(two);
}

const row = (a) => ({ at: a[0], request: data.night.requests.find((r) => r.id === a[1]), agent: a[2], right: a[3], target: a[4], code: a[5], limit: data.night.limits[a[6]], token: data.night.tokens[a[7]], newly: a[8] });
const FILTERS = {
  stopped: ["Stopped actions", (a) => a[5] !== "allowed"],
  newly: ["Stopped because of the right you took", (a) => a[8] === 1],
  shared: ["The builder, asked by two people", (a) => a[2] === "builder"],
  all: ["Every action", () => true],
};

function night() {
  const n = data.night;
  const table = $("requests");
  const head = el("tr"); ["Asked at", "Person", "Agent", "Allowed on this request"].forEach((h) => head.append(el("th", h)));
  table.replaceChildren(head, ...n.requests.map((q) => {
    const tr = el("tr");
    tr.append(el("td", q.at), el("td", person(q.person)), el("td", name(q.agent) + (q.sub_agent ? `, which starts the ${name(q.sub_agent)}` : "")),
      el("td", q.allowed.filter((r) => n.held[q.person].includes(r)).map(right).join(", ")));
    return tr;
  }));
  let counts = `${n.actions.length.toLocaleString("en-US")} actions: ${n.allowed.toLocaleString("en-US")} let through, ${n.stopped} stopped.`;
  if (state.take && n.newly) {
    const who = [...new Set(n.actions.filter((a) => a[8]).map((a) => name(a[2])))];
    counts += ` ${n.newly} of them only because the ${person(state.take.person)} no longer has “${right(state.take.right)}” (${who.join(", ")}).`;
  } else if (state.take) counts += " Taking that right stopped nothing more: no action that was let through used it for that person.";
  const shared = n.actions.filter((a) => a[2] === "builder");
  const by = (p) => shared.filter((a) => row(a).request.person === p).length;
  counts += ` The builder took two requests within one hour: ${by("billing-dev")} actions carry the billing developer, ${by("support-dev")} the support developer, none both.`;
  $("counts").textContent = counts;
  const show = $("show").value || "stopped";
  options($("show"), Object.entries(FILTERS).map(([k, f]) => [k, f[0]]), show);
  actions();
}

function actions() {
  const list = data.night.actions.map((a, i) => [a, i]).filter(([a]) => FILTERS[$("show").value][1](a));
  const head = el("tr"); ["Time", "For", "Agent", "Action", "Result"].forEach((h) => head.append(el("th", h)));
  $("actions").replaceChildren(head, ...list.slice(0, shown).map(([a, i]) => {
    const r = row(a), tr = el("tr", undefined, i === picked ? "picked" : ""), open = el("button", `${right(r.right)}: ${r.target}`), what = el("td");
    what.append(open);
    const result = el("td", r.code === "allowed" ? "let through" : "stopped", r.code === "allowed" ? "pass" : "stop");
    if (r.newly) result.append(" ", el("span", "new", "tag"));
    tr.append(el("td", r.at), el("td", person(r.request.person)), el("td", name(r.agent)), what, result);
    tr.onclick = () => { picked = i; actions(); line(); $("line").scrollIntoView({ block: "nearest", behavior: "smooth" }); };
    return tr;
  }));
  if (!list.length) { const tr = el("tr"), td = el("td", "No action fits. Choose another view."); td.colSpan = 5; tr.append(td); $("actions").append(tr); }
  $("more").hidden = list.length <= shown;
}

function defaultAction() {
  const a = data.night.actions;
  const deep = a.findIndex((x) => x[2] === "doc-writer" && x[5] === "missing_right");
  return deep >= 0 ? deep : Math.max(0, a.findIndex((x) => x[5] !== "allowed"));
}

function line() {
  const a = row(data.night.actions[picked]), q = a.request, card = $("line");
  const chain = el("ul", undefined, "chain");
  const link = (label, text, cls) => { const li = el("li", undefined, cls); li.append(el("span", label), el("span", text)); chain.append(li); };
  link("Person", `${person(q.person)}, asked at ${q.at}: “${q.ask}”`);
  link("Allowed", q.allowed.filter((r) => data.night.held[q.person].includes(r)).map(right).join(", "));
  link("Agent", name(q.agent));
  if (a.agent !== q.agent) link("Sub-agent", `${name(a.agent)}, started by the ${name(q.agent)}`);
  link("Action", `${right(a.right)}: ${a.target}, at ${a.at}`);
  if (a.code === "allowed") link("Let through", `The token ran until ${a.token.exp} and held this right.`, "end-ok");
  else link("Stopped", a.limit, "end-no");
  const token = el("details");
  token.append(el("summary", "The signed pass (token) behind it"), el("pre", words(JSON.stringify(a.token, null, 1))));
  card.replaceChildren(el("h2", "One agent action, traced to a person"), el("p", "From the night of agent work, not one of the 60 tasks.", "small"), chain, token);
  if (a.code === "allowed") { card.append(el("p", "Pick any action in the night below to trace it.", "small")); return; }
  const ask = el("button", "Ask a model what the agent does next"), out = el("div"), index = picked;
  ask.id = "recover";
  ask.onclick = async () => {
    ask.disabled = true;
    try {
      const r = await post("/api/recover", { take: state.take, action: index });
      const who = { live: "A live model picked this call.", recorded: "Recorded answer of a Claude model to this kind of refusal.", rule: "Plain rule, no model." }[r.ran];
      out.replaceChildren(el("p", `${who} ${r.note}`, "small"), el("pre", `${r.call.method} ${r.call.path}\n${JSON.stringify(r.call.body, null, 1)}`),
        el("p", r.result, "why"), el("p", "The error the agent was given:", "small"), el("pre", words(JSON.stringify(r.refusal, null, 1))));
    } catch (failed) { out.replaceChildren(el("p", failed.message, "error")); }
    ask.disabled = false;
  };
  card.append(ask, out);
}

$("sample").onchange = () => {
  state.sample = $("sample").value;
  if (state.sample !== OWN) state.rules = data.samples[state.sample].rules;
  stale("edit");
};
const taken = () => { const r = $("take-right").value; state.take = r ? { person: $("take-person").value, right: r } : null; stale("night"); };
$("take-right").onchange = taken;
$("take-person").onchange = taken;
$("go").onclick = async () => {
  await run();
  if ($("error").hidden) $("verdict").append(el("p", "Tested just now on all 60 tasks. A script does the tasks, so the same change gives the same answer.", "why"));
};
document.querySelectorAll(".again").forEach((b) => (b.onclick = () => { picked = null; run(); }));
$("show").onchange = () => { shown = 25; actions(); };
$("more").onclick = () => { shown += 25; actions(); };

function reset() {
  Object.assign(state, { sample: FIRST, rules: data.samples[FIRST].rules, take: null });
  picked = null; task = null; shown = 25; $("show").value = "stopped"; $("take-person").value = "billing-dev";
  endTour();
  window.scrollTo(0, 0);
  return run();
}
$("reset").onclick = reset;

const TOUR = [
  ["This change tells agents to switch off a failing test. They finish all 60 tasks, and the answer is still: do not ship.", "verdict", () => choose("skip", null)],
  ["Another change: run the tests and never copy a shared number. More tasks end right, so: ship it.", "verdict", () => choose("shared", null)],
  ["The billing developer loses “change files”. The fixer, its doc writer and the builder are stopped for that person only.", "night",
    async () => { await choose("shared", { person: "billing-dev", right: "files:write" }); $("show").value = "newly"; picked = data.night.actions.findIndex((a) => a[8] && a[2] === "doc-writer"); actions(); line(); }],
  ["The refusal says what was missing and which call to make. A model reads it, and code checks the call.", "line", async () => { $("recover")?.click(); }],
];
let step = -1;

async function choose(sample, take) {
  Object.assign(state, { sample, rules: data.samples[sample].rules, take });
  picked = null; shown = 25; $("show").value = "stopped";
  await run();
}

async function showStep(n) {
  step = n;
  const [text, target, act] = TOUR[n];
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-text").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Close" : "Next";
  $("tour-next").disabled = true;
  await act();
  $(target).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tour-next").disabled = false;
}
function endTour() { step = -1; $("tour").hidden = true; document.body.classList.remove("touring"); }
$("tour-start").onclick = () => showStep(0);
$("tour-next").onclick = () => (step >= TOUR.length - 1 ? endTour() : showStep(step + 1));

run();
