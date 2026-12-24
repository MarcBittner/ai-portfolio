const $ = id => document.getElementById(id);
const STORE = "late-project-move-planner";
const RULES = [
  ["rampNew", "Weeks to learn new code", 1], ["rampKnown", "Weeks to settle back into known code", 1],
  ["licenceWait", "Weeks to get a gaming licence", 1], ["teaching", "Person-weeks lost a week per learner", 0.1], ["moveCost", "Cost of one move ($ thousand)", 1],
];
let state, answer, choice = "best", own = [], turn = 0, timer, sample;

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) e[k] = v;
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(x => x != null));
  return e;
}
const money = k => k >= 1000 ? `$${(k / 1000).toFixed(2)}m` : `$${+k.toFixed(1)}k`;
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const lands = l => l.finish == null ? "not within a year" : `week ${l.finish}`;
const at = (o, id) => o.landings.find(l => l.project === id);
const project = id => state.portfolio.projects.find(p => p.id === id);

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("The planner cannot be reached. Your changes are kept in this page. Change a value to try again."); }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error ?? "The planner did not answer. Your changes are kept in this page. Change a value to try again.");
  return data;
}
const fail = (where, message) => { $(where).textContent = message ?? ""; $(where).hidden = !message; };
const save = () => { try { localStorage.setItem(STORE, JSON.stringify(state)); } catch { /* private window */ } };

/// change: what the reader edited, so that the page can say what it did to the advice.
async function solve(change) {
  const mine = ++turn;
  const before = answer;
  try {
    const next = await call("api/plan", { portfolio: state.portfolio, ask: state.ask, maxMoves: 3, own, earlier: change && before ? before.best.moves : null });
    if (mine !== turn) return;
    answer = next;
    fail("error");
    save();
    if (change && before) showChange(change, before);
    render();
  } catch (e) {
    if (mine === turn) fail("error", e.message);
  }
}

const wording = moves => moves.length ? moves.map(m => `${m.person} to ${m.project}`).join(", and ") : "move nobody";
const key = o => JSON.stringify(o.moves);

function showChange(change, before) {
  const same = key(before.best) === key(answer.best);
  const box = $("changed");
  const old = answer.earlier;
  const why = answer.earlierBlocked ? `The last advice is no longer possible: ${answer.earlierBlocked}`
    : same ? `It still holds: ${verdict(answer.best)}`
    : `The last advice would now give: ${verdict(old)}`;
  box.replaceChildren(
    h("h2", {}, same ? "The advice stays the same" : "The advice changed"),
    h("p", {}, `You changed ${change}.`), h("p", {}, why),
    same ? null : h("p", {}, h("b", {}, "New advice: "), `${wording(answer.best.moves)}. ${verdict(answer.best)}`));
  box.hidden = false;
  document.querySelector(".bar-note")?.remove();
  document.body.append(h("div", { class: "bar-note", role: "status" },
    h("span", {}, same ? "The advice stays the same." : `The advice changed: ${wording(answer.best.moves)}.`),
    h("button", { type: "button", onclick: e => { e.target.parentNode.remove(); pick("best"); box.scrollIntoView({ behavior: "smooth", block: "start" }); } }, "See why")));
}

function verdict(o) {
  const missed = state.portfolio.projects.filter(p => p.hard && at(o, p.id).weeksLate > 0);
  const dates = missed.length ? `${missed.map(p => p.id).join(" and ")} ${missed.length > 1 ? "miss their" : "misses its"} fixed date` : "Each fixed date is kept";
  return `${dates}, total cost ${money(o.total)}.`;
}

function pick(name) { choice = name; render(); }

const outcome = () => answer[choice] ?? answer.now;

function render() {
  const { focus } = answer;
  if (choice === "asked" && !answer.asked) choice = "best";
  const s = $("situation");
  s.classList.toggle("fine", !focus);
  if (focus) {
    const p = project(focus), l = at(answer.now, focus);
    s.replaceChildren(h("b", {}, focus), ` (${p.site}) lands in ${lands(l)}. ${p.hard ? "Its fixed date is" : "It is due in"} week ${p.due}. `,
      state.ask?.count ? `${project(state.ask.project)?.site ?? "The site"} asks for ${plural(state.ask.count, "more developer")} on ${state.ask.project === focus ? "it" : state.ask.project}. ` : "",
      `${plural(state.portfolio.people.length, "developer")} on ${plural(state.portfolio.projects.length, "project")}. Pick a choice to see what follows from it.`);
  } else s.textContent = "Every project lands on time with the people where they are now.";

  const watch = state.ask?.count && !focus ? state.ask.project : focus ?? state.portfolio.projects[0].id;
  const card = (name, title, o, line) => h("button", { type: "button", class: "choice", "aria-pressed": String(choice === name), onclick: () => pick(name) },
    h("b", {}, title),
    ...(o ? [h("span", { class: "big " + (at(o, watch).weeksLate ? "bad" : "good") }, lands(at(o, watch))),
      h("span", { class: "sub" }, `${watch}${at(o, watch).weeksLate ? `, ${plural(at(o, watch).weeksLate, "week")} late` : ", on time"}`),
      h("span", {}, `Total cost ${money(o.total)}`)] : [h("span", { class: "sub" }, line)]));
  $("choices").replaceChildren(...[
    card("now", "Move nobody", answer.now),
    answer.asked && card("asked", "Send the people they ask for", answer.asked),
    card("best", "Best moves", answer.best),
    card("own", "Try my own moves", answer.own, "Choose who goes where and compare."),
  ].filter(Boolean));
  $("ownbox").hidden = choice !== "own";
  renderOwn();

  const o = outcome();
  $("landtitle").textContent = { now: "When each project lands if nobody moves", asked: `When each project lands if you send the ${state.ask?.count}`, best: "When each project lands with the best moves", own: "When each project lands with your moves" }[choice];
  const last = Math.min(52, Math.max(...[answer.now, o].flatMap(x => x.landings.map(l => l.finish ?? 52)), ...state.portfolio.projects.map(p => p.due)) + 1);
  $("landings").replaceChildren(...state.portfolio.projects.map(p => {
    const l = at(o, p.id), was = at(answer.now, p.id);
    const gap = (l.finish ?? 53) - (was.finish ?? 53);
    const shift = gap ? `, ${plural(Math.abs(gap), "week")} ${gap > 0 ? "later" : "earlier"} than now` : "";
    return h("div", { class: "land" },
      h("div", { class: "top" }, h("span", {}, h("b", {}, p.id), ` ${p.site}`),
        h("span", { class: l.weeksLate ? "bad" : "" }, `${lands(l)}, ${p.hard ? "fixed date" : "due"} week ${p.due}${l.weeksLate ? `: ${plural(l.weeksLate, "week")} late, ${money(l.cost)}` : ""}${shift}`)),
      h("div", { class: "track", "aria-hidden": "true" },
        h("div", { class: "fill" + (l.weeksLate ? " late" : ""), style: `width:${100 * Math.min(l.finish ?? 52, last) / last}%` }),
        h("div", { class: "wasmark", style: `left:${100 * Math.min(was.finish ?? 52, last) / last}%` }),
        h("div", { class: "duemark", style: `left:${100 * p.due / last}%` })));
  }));
  $("reasons").replaceChildren(...reasons(o));

  const keep = $("weekproject").value;
  $("weekproject").replaceChildren(...state.portfolio.projects.map(p => h("option", {}, p.id)));
  $("weekproject").value = project(keep) ? keep : watch;
  renderWeeks();

  $("candidatebox").hidden = !focus;
  if (focus) {
    $("candidatetitle").textContent = `Everyone who could help ${focus}, one at a time`;
    $("candidates").replaceChildren(h("tr", {}, ["Person", "Comes from", `${focus} lands`, "Fixed dates missed", "Total cost", "Why"].map(t => h("th", {}, t))),
      ...answer.candidates.map(c => c.outcome
        ? h("tr", {}, h("td", {}, c.person), h("td", {}, c.from), h("td", {}, lands(at(c.outcome, focus))), h("td", {}, String(c.outcome.hardMissed)), h("td", {}, money(c.outcome.total)), h("td", {}, starts(c.outcome.details[0])))
        : h("tr", {}, h("td", {}, c.person), h("td", {}, c.from), h("td", { colspan: 4 }, c.blocked))));
  }
  $("note").value = note(o);
  $("copied").textContent = "";
}

function starts(d) {
  const parts = [d.waitsForLicence ? `has no gaming licence for that site, so joins in week ${d.joins}` : `joins in week ${d.joins}`,
    d.knew ? "knows the code already" : "has to learn the code"];
  const joinsLate = (at(outcome(), d.to).finish ?? 99) < d.joins;
  parts.push(d.productive ? `is productive from week ${d.productive}` : joinsLate ? "comes too late to help" : "is not productive before it lands");
  return parts.join(", ");
}

function reasons(o) {
  const r = state.portfolio.rules;
  const out = [];
  if (choice === "own" && !own.length) return [h("p", {}, "No moves yet. Choose a person and a project above.")];
  if (!o.moves.length) out.push(h("p", {}, choice === "best" && answer.focus ? "No allowed move is worth its cost. Leave people where they are, or change the date or the scope." : "Nobody moves."));
  else out.push(h("ul", {}, o.details.map(d => h("li", {}, h("b", {}, `${d.person} to ${d.to}`), `: ${starts(d)}. Leaves ${d.from}, which lands in ${lands(at(o, d.from))}.`))));
  if (choice === "asked") {
    out.push(h("p", {}, "This is how a head count picks: the right skill, from the projects with most weeks to spare. It does not look at licences or at who knows the code."));
    if (answer.askedNote) out.push(h("p", {}, answer.askedNote));
    const learners = o.details.filter(d => !d.knew).length;
    if (learners) out.push(h("p", {}, `Each learner costs the team ${r.teaching} person-weeks a week while they are taught. New code takes ${plural(r.rampNew, "week")}.`));
  }
  const losers = o.landings.filter(l => l.weeksLate > at(answer.now, l.project).weeksLate);
  if (o.moves.length) out.push(h("p", {}, h("b", {}, "What slips because of it: "), losers.length ? losers.map(l => `${l.project} by ${plural(l.weeksLate - at(answer.now, l.project).weeksLate, "week")} (${money(l.cost - at(answer.now, l.project).cost)})`).join(", ") + "." : "nothing goes past its date that was not late already."));
  out.push(h("p", {}, h("b", {}, "Total: "), `${money(o.lateCost)} for late weeks + ${money(o.moveCost)} for ${plural(o.moves.length, "move")} = ${money(o.total)}.`));
  if (choice === "best") {
    for (const m of answer.margins) out.push(h("p", {}, m.extraWork ? `${m.project} keeps its date if it needs up to ${+m.extraWork} person-weeks more than estimated${m.extraWork >= 100 ? ", or beyond" : ""}.` : `${m.project} has no room at all: half a person-week more and it misses its date.`));
    out.push(h("p", { class: "hint" }, `${answer.plansTried.toLocaleString("en-US")} plans of up to ${plural(answer.movesAllowed, "move")} were tried. Fixed dates come first, then cost.${answer.movesAllowed < 3 ? " This portfolio is too large to try three moves." : ""}`));
  }
  return out;
}

function renderWeeks() {
  const id = $("weekproject").value, p = project(id), r = state.portfolio.rules;
  const rows = (answer.weeks[choice] ?? answer.weeks.now)[id];
  $("weekrule").textContent = `Starts with ${p.work} person-weeks. Done in a week = people who know the code, minus ${r.teaching} for each person learning it.`;
  $("weeks").replaceChildren(h("tr", {}, ["Week", "Know the code", "Learning", "Done", "Left"].map(t => h("th", {}, t))),
    ...rows.map(w => h("tr", {}, [`${w.week}${w.week === p.due ? " (due)" : ""}`, w.working, w.learning, +w.output.toFixed(2), w.left].map(v => h("td", {}, String(v))))));
}

function renderOwn() {
  const [who, where] = [$("ownperson").value, $("ownproject").value];
  $("ownperson").replaceChildren(...state.portfolio.people.map(d => h("option", { value: d.id }, `${d.id} (${d.project})`)));
  $("ownproject").replaceChildren(...state.portfolio.projects.map(p => h("option", {}, p.id)));
  if (state.portfolio.people.some(d => d.id === who)) $("ownperson").value = who;
  $("ownproject").value = project(where) ? where : answer.focus ?? state.portfolio.projects[0].id;
  const helper = answer.candidates.find(c => c.outcome)?.person;
  if (!who && helper) $("ownperson").value = helper;
  $("ownnote").textContent = own.length ? `Moves so far: ${wording(own)}.` : "Moves so far: none.";
}

function note(o) {
  const lines = [`Decision for this week: ${wording(o.moves)}.`, ""];
  for (const d of o.details) lines.push(`- ${d.person} leaves ${d.from} and joins ${d.to} in week ${d.joins}.`);
  if (o.details.length) lines.push("");
  for (const p of state.portfolio.projects) {
    const l = at(o, p.id), was = at(answer.now, p.id);
    if (l.weeksLate || l.finish !== was.finish) lines.push(`- ${p.id} (${p.site}): lands in ${lands(l)}, due week ${p.due}${l.weeksLate ? `, ${plural(l.weeksLate, "week")} late` : ", on time"}. Without a move: ${lands(was)}.`);
  }
  lines.push("", `Cost of late weeks and moves: ${money(o.total)}. If nobody moves: ${money(answer.now.total)}.`);
  return lines.join("\n");
}

const later = change => { clearTimeout(timer); timer = setTimeout(() => { own = own.filter(m => state.portfolio.people.some(d => d.id === m.person)); solve(change); writeSheet(); }, 350); };

/// A cell that edits one value and says in words what was changed.
function cell(row, field, name, type, attrs = {}) {
  const input = h("input", { type, "aria-label": `${row.id ?? "Rule"}: ${name}`, ...attrs });
  if (type === "checkbox") input.checked = row[field]; else input.value = row[field] ?? "";
  input.oninput = () => {
    const old = row[field];
    if (type === "checkbox") row[field] = input.checked;
    else if (input.value === "" && field === "ends") row[field] = null;
    else if (input.value === "" || !input.checkValidity()) { fail("error", `${row.id ? row.id + ": " : ""}${name} needs a number from ${input.min} to ${input.max}. The last valid value is still used.`); return; }
    else row[field] = +input.value;
    const say = v => v === true ? "yes" : v === false ? "no" : v ?? "none";
    later(`${row.id ? row.id + ": " : ""}${name.toLowerCase()} from ${say(old)} to ${say(row[field])}`);
  };
  return input;
}

function renderFacts() {
  const { projects, people, rules } = state.portfolio;
  $("projects").replaceChildren(h("tr", {}, ["Project", "Needs", "Work left (person-weeks)", "Due week", "Fixed date", "Cost per week late ($ thousand)", "Needs a gaming licence", "May be stopped"].map(t => h("th", {}, t))),
    ...projects.map(p => h("tr", {}, h("td", {}, p.id), h("td", {}, p.skill),
      h("td", {}, cell(p, "work", "Work left", "number", { min: 0.5, max: 1000, step: 0.5 })), h("td", {}, cell(p, "due", "Due week", "number", { min: 1, max: 52, step: 1 })),
      h("td", {}, cell(p, "hard", "Fixed date", "checkbox")), h("td", {}, cell(p, "lateCost", "Cost per week late", "number", { min: 0, max: 100000, step: "any" })),
      h("td", {}, cell(p, "licensed", "Needs a gaming licence", "checkbox")), h("td", {}, cell(p, "mayStop", "May be stopped", "checkbox")))));
  $("people").replaceChildren(h("tr", {}, ["Person", "Works on", "Do not move", "Contract ends (week)", "Skills", "Gaming licence for", "Already knows"].map(t => h("th", {}, t))),
    ...people.map(d => h("tr", {}, h("td", {}, d.id), h("td", {}, d.project), h("td", {}, cell(d, "locked", "Do not move", "checkbox")),
      h("td", {}, cell(d, "ends", "Contract ends", "number", { min: 0, max: 1000, step: 1, placeholder: "none" })),
      h("td", {}, d.skills.join(", ")), h("td", {}, d.licences.join(", ") || "none"), h("td", {}, d.knows.join(", ") || "only this one"))));
  const count = h("input", { type: "number", min: 0, max: 10, step: 1, "aria-label": "Developers asked for" });
  const goal = h("select", { "aria-label": "Project they are asked for" }, projects.map(p => h("option", {}, p.id)));
  count.value = state.ask?.count ?? 0;
  goal.value = state.ask?.project ?? projects[0].id;
  count.oninput = goal.onchange = () => {
    if (count.value === "" || !count.checkValidity()) return fail("error", "Developers asked for needs a whole number from 0 to 10. The last valid value is still used.");
    state.ask = { project: goal.value, count: +count.value };
    later(`the request to ${plural(+count.value, "developer")} for ${goal.value}`);
  };
  $("ask").replaceChildren(h("label", {}, "A site asks for", count), h("label", {}, "more developers on", goal));
  const most = { rampNew: 26, rampKnown: 26, licenceWait: 52, teaching: 2, moveCost: 100000 };
  $("rules").replaceChildren(...RULES.map(([f, name, step]) => h("label", {}, name, cell(rules, f, name, "number", { min: 0, max: most[f], step }))));
}

function writeSheet() {
  const q = v => /[",\t]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v;
  const yes = v => v ? "yes" : "no";
  const { projects, people } = state.portfolio;
  $("sheet").value = [
    "# project, name, site, skill, work left, due week, fixed date, cost per week late, licence needed, may stop",
    ...projects.map(p => ["project", q(p.id), q(p.site), q(p.skill), p.work, p.due, yes(p.hard), p.lateCost, yes(p.licensed), yes(p.mayStop)].join(", ")),
    "# person, name, skills, gaming licence for, works on, already knows, contract ends week, do not move",
    ...people.map(d => ["person", q(d.id), q(d.skills.join("; ")), q(d.licences.join("; ")), q(d.project), q(d.knows.join("; ")), d.ends ?? "", yes(d.locked)].join(", ")),
  ].join("\n");
}

async function load(next) {
  clearTimeout(timer);
  state = next; own = []; choice = "best"; answer = null;
  $("changed").hidden = true;
  document.querySelector(".bar-note")?.remove();
  fail("sheeterror"); fail("error");
  renderFacts(); writeSheet();
  await solve();
}

$("weekproject").onchange = renderWeeks;
$("ownadd").onclick = () => {
  const [person, to] = [$("ownperson").value, $("ownproject").value];
  const before = own;
  own = [...own.filter(m => m.person !== person), { person, project: to }];
  solve().then(() => { if (!$("error").hidden) { own = before; renderOwn(); } });
};
$("ownclear").onclick = () => { own = []; solve(); };
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("note").value); $("copied").textContent = "Copied."; }
  catch { $("note").select(); $("copied").textContent = "Selected. Press Ctrl+C to copy."; }
};
$("use").onclick = async () => {
  try {
    const portfolio = await call("api/sheet", { text: $("sheet").value, rules: state.portfolio.rules });
    await load({ portfolio, ask: portfolio.projects.some(p => p.id === state.ask?.project) ? state.ask : null });
    scrollTo({ top: 0, behavior: "smooth" });
  } catch (e) { fail("sheeterror", e.message); }
};
$("reset").onclick = async () => {
  try { localStorage.removeItem(STORE); } catch { /* private window */ }
  try { await load(await call("api/sample")); scrollTo({ top: 0, behavior: "smooth" }); } catch (e) { fail("sheeterror", e.message); }
};

try {
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem(STORE)); } catch { /* unreadable or blocked */ }
  if (kept?.portfolio) await load(kept);
  if (!answer) await load(await call("api/sample"));
} catch (e) { $("situation").textContent = "The planner did not load."; fail("error", e.message + " Reload the page."); }
