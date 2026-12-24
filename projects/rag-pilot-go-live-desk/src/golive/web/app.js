import { documentsScreen, questionsScreen, limitsScreen } from "./edit.js";

const KEEP = "rag-pilot-go-live-desk";
const STEPS = [
  ["source", "Document says it", "Not in source"], ["whole", "In one piece", "Cut apart"], ["found", "Search finds it", "Not found"],
  ["prompt", "Reaches the prompt", "Crowded out"], ["permitted", "Asker may read it", "Leak"],
  ["current", "Current version", "Old version"], ["answer", "Answers or declines", "Declined"]];

export const state = { screen: "check", w: null, trial: null, run: null, plan: null, note: null, open: null, reply: null, edit: 0, busy: "" };
let labels;
let turn = 0;

export function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (["value", "checked", "disabled", "selected"].includes(name)) node[name] = value;
    else if (value !== false && value != null) node.setAttribute(name, value === true ? "" : value);
  }
  for (const child of children.flat(3)) if (child != null && child !== false) node.append(child);
  // A select takes its value only once its options exist.
  if (tag === "select" && "value" in attrs) node.value = attrs.value;
  return node;
}
export const field = (label, control) => h("label", { class: "field" }, label, control);
export const pick = (value, options, onchange, more = {}) =>
  h("select", { ...more, value: String(value), onchange: (e) => onchange(e.target.value) }, options.map(([v, text]) => h("option", { value: v }, text)));
export const days = (n) => `${+n.toFixed(2)} day${n === 1 ? "" : "s"}`;
const money = (n) => `$${Math.round(n).toLocaleString("en-US")}`;
const people = (n) => n.toLocaleString("en-US");
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const option = (knob, value) => labels.option[knob][String(value)];
export const copy = (x) => JSON.parse(JSON.stringify(x));

export function say(text, good = false) {
  const box = document.getElementById("message");
  box.textContent = text;
  box.className = good ? "good" : "";
  box.hidden = !text;
}

export async function call(path, body) {
  let reply;
  try {
    reply = await fetch(`api/${path}`, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The desk did not answer. Your work is still in this browser. Try again in a few seconds.");
  }
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(typeof data.detail === "string" ? data.detail : `The desk refused this (${reply.status}).`);
  return data;
}

function keep() {
  try { localStorage.setItem(KEEP, JSON.stringify({ w: state.w, trial: state.trial })); } catch { /* private window: works without */ }
}

/** Take a new workspace or trial only after the server has accepted it. A newer call wins over an older one. */
export async function apply(w, trial, more = {}) {
  const mine = ++turn;
  try {
    const run = await call("run", { workspace: w, trial });
    if (mine !== turn) return false;
    const replan = state.plan && w !== state.w;
    Object.assign(state, { w, trial, run, note: null, reply: null, plan: replan ? null : state.plan }, more);
    say("");
    keep();
    render();
    if (replan && state.screen === "check") await findPlan();
    return true;
  } catch (e) {
    if (mine === turn) { say(e.message); render(false); }
    return false;
  }
}

async function working(name, job) {
  if (state.busy) return;
  // Only the check screen shows this work. Another screen may hold text the reader is typing.
  state.busy = name;
  render(false);
  try { await job(); say(""); } catch (e) { say(e.message); }
  state.busy = "";
  render(false);
}

function findPlan() {
  const w = state.w;
  return working("plan", async () => {
    const plan = await call("plan", { workspace: w });
    if (w === state.w) state.plan = plan;
  }).then(() => { if (w !== state.w && !state.plan) return findPlan(); });
}

const show = (id) => document.getElementById(id)?.scrollIntoView({ block: "start" });
const planPressed = () => findPlan().then(() => { if (state.plan && state.screen === "check") show("plans"); });
const tryPlan = (plan) => apply(state.w, copy(plan.config)).then((done) => { if (done) window.scrollTo(0, 0); });

async function reset(screen = "check") {
  const w = await call("sample");
  Object.assign(state, { plan: null, open: null, edit: 0 });
  await apply(w, copy(w.pilot), { screen });
}

function verdict() {
  const { w, run } = state;
  const late = run.days - w.days_left;
  let headline = "Nobody can open yet";
  if (run.people_open) headline = `${people(run.people_open)} of ${people(run.people)} people can open`;
  if (run.people_open && run.days) headline += late > 0 ? `, but ${days(late)} late` : ` after ${days(run.days)} of work`;
  const limit = (key, label, attrs = {}) => field(label, h("input", {
    id: `limit-${key}`, type: "number", min: 0, step: "any", value: w[key], ...attrs,
    onchange: (e) => apply({ ...w, [key]: e.target.value === "" ? -1 : Number(e.target.value) }, state.trial) }));
  return h("section", { class: "card verdict" },
    h("p", { class: "intro" }, h("b", {}, "For the engineer who has to take a document assistant (RAG) live at a customer. "),
      "The customer agreed on test questions. This desk runs them through the pipeline, shows where answers are lost, and finds the least work that lets each team start. ",
      h("span", { class: "soft" }, "The sample customer is invented. To use your own pilot, edit the other screens.")),
    h("div", {},
      h("p", { class: "say" }, headline),
      h("p", {}, `${run.failed} of ${plural(w.questions.length, "agreed question")} fail. `,
        run.leaks ? `In ${run.leaks} the prompt holds text the asker may not read. ` : "No prompt holds text the asker may not read. ",
        h("span", { class: "soft" }, run.changes.length ? `With ${plural(run.changes.length, "change")} to the pilot, ${money(run.cost)} a month.` : `This is the pilot as it runs today, ${money(run.cost)} a month.`)),
      h("div", { class: "row gap" },
        h("button", { class: "main", id: "find", disabled: Boolean(state.busy), onclick: planPressed }, state.busy === "plan" ? "Trying every combination" : "Find the least work"),
        h("button", { id: "back", disabled: !run.changes.length, onclick: () => apply(w, copy(w.pilot)) }, "Back to the pilot"))),
    h("div", { class: "limits" },
      limit("days_left", "Working days left"),
      field("Restricted text must be filtered", pick(w.filter_rule, [["prompt", "before the prompt"], ["search", "inside the search"]],
        (v) => apply({ ...w, filter_rule: v }, state.trial), { id: "limit-rule" })),
      limit("cost_ceiling", "Prompt cost ceiling, $ a month")),
    h("div", { class: "teams" }, run.teams.map((t) => h("div", { class: `team ${t.open ? "open" : ""}` },
      h("b", {}, h("span", {}, t.name), h("span", {}, t.open ? "Open" : "Wait")),
      h("p", { class: "small" }, `${people(t.people)} people. ${t.why}`)))));
}

function matrix() {
  const { w, run } = state;
  const results = Object.fromEntries(run.questions.map((q) => [q.id, q]));
  const rows = w.teams.flatMap((team) => {
    const own = w.questions.filter((q) => q.team === team.name);
    return own.length ? [h("tr", {}, h("th", { scope: "rowgroup", colspan: STEPS.length + 2 }, team.name)), ...own.flatMap((q) => questionRows(q, results[q.id]))] : [];
  });
  return h("section", { class: "card" },
    h("h2", {}, "Where each answer is lost"),
    h("p", { class: "soft small" }, "Each question is cut, searched, filtered and checked, left to right. Open one to see its prompt. Held-back questions check a plan but do not help to choose it."),
    h("div", { class: "scroll", tabindex: 0, role: "region", "aria-label": "Questions by step" }, h("table", { class: "matrix" },
      h("thead", {}, h("tr", {}, h("th", {}, "Agreed question"), STEPS.map(([, title]) => h("th", { class: "step" }, title)), h("th", { class: "against" }, "Against the pilot"))),
      h("tbody", {}, rows))));
}

function questionRows(q, r) {
  const open = state.open === q.id;
  const cell = ([key, title, lost]) => {
    const how = r.steps[key];
    const word = key === "answer" && !r.declined ? "Made up" : lost;
    return h("td", { class: "step" }, how === "lost" ? h("b", { class: key === "permitted" ? "leak" : "" }, word)
      : how === "ok" ? h("i", { role: "img", "aria-label": `${title}: yes` }) : h("span", { class: "soft", "aria-label": "not reached" }, "·"));
  };
  const tag = r.ok === r.was_ok ? null : r.ok ? h("span", { class: "tag good" }, "Fixed") : h("span", { class: "tag bad" }, "Broken");
  const row = h("tr", {},
    h("td", {}, h("button", { class: "ask", id: `ask-${q.id}`, "aria-expanded": String(open), onclick: () => { state.open = open ? null : q.id; state.reply = null; render(); } },
      h("span", {}, q.id), q.text, " ", q.held_back && h("em", { class: "tag" }, "held back")),
      h("p", { class: "where" }, STEPS.filter(([key]) => r.steps[key] === "lost").map(([key, , lost]) => h("b", { class: key === "permitted" ? "leak" : "" }, key === "answer" && !r.declined ? "Made up" : lost)),
        r.ok ? h("span", { class: "tag good" }, "Passes") : null)),
    STEPS.map(cell), h("td", { class: "against" }, tag));
  return open ? [row, detail(q, r)] : [row];
}

const tally = (names) => [...new Set(names)].map((name) => {
  const n = names.filter((x) => x === name).length;
  return n > 1 ? `${name} (${n} passages)` : name;
}).join(", ");

function detail(q, r) {
  const doc = state.w.documents.find((d) => d.id === q.document);
  const passages = r.prompt.map((p, n) => h("div", { class: `passage ${p.forbidden ? "leak" : p.outdated ? "old" : p.answers ? "good" : ""}` },
    h("b", {}, `${n + 1}. ${p.document} `),
    p.forbidden && h("span", { class: "tag leak" }, `${q.team} may not read this`), " ",
    p.outdated && h("span", { class: "tag lost" }, "replaced by a newer version"), " ",
    p.answers && h("span", { class: "tag good" }, "holds the agreed answer"),
    h("pre", {}, p.text)));
  const reply = state.reply;
  return h("tr", { class: "detail" }, h("td", { colspan: STEPS.length + 2 }, h("div", {},
    h("p", { class: "reason" }, r.ok ? (q.expect === "decline" ? "Declined, as agreed: nothing this team may read answers it." : "The right passage reaches the prompt, with nothing forbidden or outdated next to it.") : r.reason),
    h("p", { class: "small soft" }, q.expect === "decline" ? "Agreed result: the assistant declines." : `Agreed answer: ${q.facts.join(", ")}. Source: ${doc ? doc.title : q.document}.`),
    h("p", { class: "gap" }, h("b", {}, r.prompt.length ? "What the prompt holds" : "The prompt is empty"),
      r.removed.length ? h("span", { class: "soft" }, ` Removed by the filter after search: ${tally(r.removed)}.`) : null),
    h("div", { class: "gap" }, passages),
    h("button", { id: "answer", disabled: Boolean(state.busy), onclick: () => working("answer", async () => {
      const asked = state.run;
      const got = await call("answer", { workspace: state.w, trial: state.trial, question: q.id });
      if (asked === state.run && state.open === q.id) state.reply = got;
    }) }, state.busy === "answer" ? "Answering" : "Answer this question"),
    reply && h("div", { class: "reply", role: "status" },
      h("span", { class: `tag ${reply.source === "model" ? "good" : ""}` }, reply.source === "model" ? `Written by a model: ${reply.label}` : reply.label),
      h("p", { class: "text" }, reply.text),
      h("p", { class: "small soft" }, reply.passages.length ? `From passage ${reply.passages.join(", ")}. ` : "", reply.checked),
      reply.facts.length ? h("p", { class: "small" }, "Agreed facts, word for word: ", reply.facts.map((f) => h("span", { class: `tag ${f.said ? "good" : "lost"}` }, `${f.fact}: ${f.said ? "said" : "not said"}`)).flatMap((x) => [x, " "])) : null))));
}

function settings() {
  const { w, trial, run } = state;
  return h("section", { class: "card" },
    h("h2", {}, "Pipeline settings"),
    h("p", { class: "soft small" }, "Change one and all questions run again. Colored rows differ from the pilot."),
    Object.keys(labels.knob).map((knob) => h("div", { class: `setting ${trial[knob] !== w.pilot[knob] ? "changed" : ""}` },
      h("label", { for: `set-${knob}` }, labels.knob[knob]),
      pick(trial[knob], Object.entries(labels.option[knob]), (v) => apply(w, { ...trial, [knob]: knob === "passages" ? Number(v) : v }), { id: `set-${knob}` }))),
    h("div", { class: "row gap" },
      h("button", { id: "adopt", disabled: !run.changes.length, onclick: () => apply({ ...w, pilot: copy(trial) }, trial) }, "Make this the pilot"),
      h("span", { class: "soft small" }, "Use this once the changes are done: work is then counted from here.")));
}

function plans(p) {
  const same = p.full && JSON.stringify(p.full.config) === JSON.stringify(p.by_date.config);
  const card = (title, plan) => h("div", { class: "plan" },
    h("p", { class: "soft small" }, title),
    h("p", { class: "big" }, plan.people ? `Open to ${people(plan.people)} of ${people(state.run.people)} people` : "Opens to nobody"),
    h("p", {}, `${days(plan.days)} of work, ${money(plan.cost)} a month. ${plan.teams.length ? `${plan.teams.join(", ")}.` : ""}`),
    h("ul", {}, plan.changes.map((c) => h("li", {}, h("b", {}, `${labels.knob[c.knob]}: ${option(c.knob, c.to)}`), ` (${days(c.days)}). `,
      h("span", { class: "soft" }, c.rule ? "The filter rule asks for it. " : "", c.without.length ? `Without it ${c.without.join(", ")} fail${c.without.length === 1 ? "s" : ""}.` : "")))),
    plan.held_back.asked ? h("p", { class: "small" }, `Held-back questions, not used to choose: ${plan.held_back.asked - plan.held_back.failed.length} of ${plan.held_back.asked} pass. `,
      plan.held_back.failed.length ? [h("span", { class: "tag lost" }, `${plan.held_back.failed.join(", ")} fail`), " A team opens only when its own pass. To plan for one of them, stop holding it back."] : null) : null,
    h("button", { onclick: () => tryPlan(plan) }, "Try this plan"));
  const gap = p.full && !same ? p.full.days - p.by_date.days : 0;
  return h("section", { class: "card lower", id: "plans", "aria-live": "polite" }, h("h2", {}, "The least work"), h("div", { class: "plans" },
    card(same ? `All questions not held back pass, within ${days(state.w.days_left)}` : `Best within ${days(state.w.days_left)}`, p.by_date),
    same || !p.full ? null : card(`${p.full.people === state.run.people ? "Every team" : "All questions not held back"}: ${days(gap)} more work`, p.full),
    p.over_ceiling ? card(`These pass together only above the ceiling of ${money(state.w.cost_ceiling)}`, p.over_ceiling) : null,
    p.stuck.length ? h("div", { class: "plan" }, h("p", { class: "big" }, "No setting fixes these"), h("ul", {}, p.stuck.map((s) => h("li", {}, h("b", {}, s.id), ` ${s.reason}`)))) : null),
    !p.full && !p.over_ceiling && !p.stuck.length ? h("p", { class: "gap" }, "No combination passes all questions that are not held back at once.") : null,
    h("p", { class: "small soft gap" }, `${p.tried.toLocaleString("en-US")} combinations tried: all that keep the filter rule. Cost is prompt text for the average question, times the questions and price under Teams and effort.`));
}

function single() {
  const p = state.plan;
  if (!p) return null;
  return h("section", { class: "card lower" },
    h("h2", {}, "One change at a time"),
    h("p", { class: "soft small" }, "What each setting does to the pilot on its own. Held-back questions are left out."),
    h("div", { class: "scroll" }, h("table", { class: "single" },
      h("thead", {}, h("tr", {}, ["Change", "Work", "Fixes", "Breaks", "Leaks"].map((t) => h("th", {}, t)))),
      h("tbody", {}, p.single.map((s) => h("tr", {},
        h("td", {}, `${labels.knob[s.knob]}: ${option(s.knob, s.to)}`), h("td", { "data-label": "Work" }, days(s.days)),
        h("td", { "data-label": "Fixes" }, s.fixes.join(", ") || "nothing"),
        h("td", { "data-label": "Breaks" }, s.breaks.length ? h("span", { class: "tag bad" }, s.breaks.join(", ")) : "nothing"),
        h("td", { "data-label": "Leaks" }, s.leaks > 0 ? h("span", { class: "tag bad" }, `${s.leaks} more`) : s.leaks < 0 ? h("span", { class: "tag good" }, `${-s.leaks} fewer`) : "same")))))));
}

export function download(name, text, type = "text/plain") {
  const link = h("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function noteCard() {
  return h("section", { class: "card lower" },
    h("div", { class: "row" }, h("h2", {}, "Go-live note"),
      h("button", { id: "note", disabled: Boolean(state.busy), onclick: () => working("note", async () => {
        const asked = state.run;
        const { text } = await call("note", { workspace: state.w, trial: state.trial });
        if (asked === state.run) state.note = text;
      }) }, "Write the note"),
      state.note && h("button", { onclick: () => download("go-live-note.md", state.note) }, "Download")),
    h("p", { class: "soft small" }, "For the steering group: who opens, who waits, the work, the cost and what still fails with the settings above."),
    state.note && h("pre", { class: "note" }, state.note));
}

function go(key) {
  if (state.screen === key) return;
  Object.assign(state, { screen: key, edit: 0 });
  say("");
  render();
  if (key === "check" && !state.plan && state.hadPlan) findPlan();
}
const asked = () => { const key = location.hash.slice(1); return SCREENS.some(([k]) => k === key) ? key : "check"; };
window.addEventListener("hashchange", () => { if (state.w) go(asked()); });

const SCREENS = [["check", "Go-live check"], ["documents", "Documents"], ["questions", "Questions"], ["limits", "Teams and effort"]];

/** `clean` false keeps typed text on the editing screens after a refused save. */
export function render(clean = true) {
  if (!state.w || (!clean && state.screen !== "check")) return;
  if (asked() !== state.screen) history.replaceState(null, "", `#${state.screen}`);
  const focus = document.activeElement?.id;
  const scrolled = [...document.querySelectorAll(".scroll")].map((s) => s.scrollLeft);
  document.getElementById("customer").textContent =
    `Pilot: ${state.w.name}. ${plural(state.w.documents.length, "document")}, ${plural(state.w.questions.length, "agreed question")}.`;
  document.getElementById("tabs").replaceChildren(
    ...SCREENS.map(([key, title]) => h("button", { id: `tab-${key}`, "aria-current": state.screen === key ? "page" : false, onclick: () => { location.hash = key; } }, title)),
    h("button", { id: "reset", onclick: () => reset().catch((e) => say(e.message)) }, "Reset sample data"));
  state.hadPlan = Boolean(state.plan) || (state.hadPlan && state.screen !== "check");
  const screen = { documents: documentsScreen, questions: questionsScreen, limits: limitsScreen }[state.screen];
  document.getElementById("main").replaceChildren(...(screen ? [screen()] : [verdict(), state.plan ? plans(state.plan) : "", h("div", { class: "work" }, h("div", {}, matrix(), single(), noteCard()), h("div", { class: "side first" }, settings()))]));
  document.querySelectorAll(".scroll").forEach((s, n) => { s.scrollLeft = scrolled[n] || 0; });
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
}

async function start() {
  labels = await call("labels");
  state.screen = asked();
  let kept;
  try { kept = JSON.parse(localStorage.getItem(KEEP)); } catch { kept = null; }
  if (kept?.w && kept?.trial) {
    try {
      const run = await call("run", { workspace: kept.w, trial: kept.trial });
      Object.assign(state, { ...kept, run });
      render();
      return;
    } catch { /* kept by an older version of this page: start from the sample */ }
  }
  await reset(state.screen);
}

export const knobLabels = () => labels;
start().catch((e) => {
  say(e.message);
  document.getElementById("main").replaceChildren(h("button", { class: "main", onclick: () => location.reload() }, "Load the page again"));
});
