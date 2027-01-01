const $ = (id) => document.getElementById(id);
const OUTCOMES = { kept: "Step kept", half: "Step half kept", not: "Step not kept" };
const TOUR = [
  "Two weeks of this leader's work are listed under Their last two weeks. An underlined number in the talk opens the rows it counts.",
  "Pick one of the three sentences. Each is something a good leader really says.",
  "Under each answer, one line says what that sentence opened or closed.",
  "After the third pick come the note and the meeting two weeks later. Then press Choose differently and compare.",
];

let leaders = [];
let state;

function fresh() {
  return { leader: null, choices: "", record: null, finished: {}, tour: 0, busy: false };
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

async function guarded(work) {
  if (state.busy) return;
  state.busy = true;
  $("error").hidden = true;
  try {
    await work();
  } catch {
    $("error").textContent = "The server did not answer. Press the button again.";
    $("error").hidden = false;
  } finally {
    state.busy = false;
  }
}

const rich = (value) =>
  value.parts.map((part) =>
    part.figure
      ? el("button", { type: "button", class: "figure", title: "Show the rows counted", onclick: (event) => showRows(part.figure, event.currentTarget) }, part.text)
      : part.text);

const plain = (value) => value.parts.map((part) => part.text).join("");

function line(entry) {
  const coach = entry.who === "coach";
  return el("p", { class: "line " + (coach ? "coach" : "leader-line") },
    el("b", {}, coach ? "You, the coach" : state.leader.name), ...rich(entry));
}

function renderStart() {
  $("leaders").replaceChildren($("leaders").querySelector("legend"), ...leaders.map((leader, i) =>
    el("label", { class: "leader" },
      el("input", { type: "radio", name: "leader", value: leader.id, ...(i === 0 && { checked: "" }) }),
      el("span", {}, el("b", {}, `${leader.name}, ${leader.role.toLowerCase()}`), leader.brief))));
  $("go").disabled = false;
  $("start").hidden = false;
  $("session").hidden = true;
  $("lede").hidden = false;
}

function table(head, rows) {
  return el("table", {},
    el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))),
    el("tbody", {}, ...rows.map(([id, cells]) => el("tr", { "data-id": id }, ...cells.map((c) => el("td", {}, String(c)))))));
}

function renderRecord() {
  const { changes, calendar, told } = state.record;
  const fifth = { service: "Service", team: "Team", asked_by: "Asked for by" };
  const key = Object.keys(fifth).find((k) => k in changes[0]);
  const fill = (id, title, node) => {
    $(id).open = false;
    $(id).querySelector("summary").textContent = title;
    $(id).querySelector("div").replaceChildren(node);
  };
  fill("d-changes", `Changes (${changes.length})`, table(
    ["Opened", "By", "Change", fifth[key], "Approval"],
    changes.map((c) => [c.id, [`${c.day} ${c.at}`, c.author, c.title, c[key],
      c.wait === null ? `still waiting for ${c.asked}` : `${c.approver}, after ${c.wait} h`]])));
  fill("d-calendar", `Calendar (${calendar.length} entries)`, table(
    ["Day", "What", "With", "Hours"], calendar.map((m) => [m.id, [m.day, m.what, m.who, m.hours]])));
  fill("d-told", `Who was told what, and when (${told.length})`, table(
    ["Day", "From", "To", "What"], told.map((t) => [t.id, [t.day, t.from, t.to, t.what]])));
  $("counted").hidden = true;
}

function showRows(name, from) {
  const figure = state.record.figures[name];
  const details = $("d-" + figure.table);
  details.open = true;
  const ids = new Set(figure.rows);
  for (const row of details.querySelectorAll("tbody tr")) {
    row.hidden = ids.size > 0 && !ids.has(row.dataset.id);
    row.classList.toggle("counted", ids.has(row.dataset.id));
  }
  const text = ids.size ? "Only the rows behind it are shown." : "No row matches, so all rows are shown.";
  $("counted").replaceChildren(`Counted: ${figure.what}: ${figure.value}. ${text} `,
    el("button", { type: "button", onclick: showAll }, "Show all rows"), " ",
    el("button", { type: "button", onclick: () => from.scrollIntoView({ block: "center" }) }, "Back to the sentence"));
  $("counted").hidden = false;
  $("counted").scrollIntoView({ block: "start" });
}

function showAll() {
  for (const row of document.querySelectorAll("#record tbody tr")) {
    row.hidden = false;
    row.classList.remove("counted");
  }
  $("counted").hidden = true;
}

function entry(term, value) {
  return [el("dt", {}, term), el("dd", {}, ...value)];
}

function renderTalk(data) {
  const name = state.leader.name;
  $("turns").replaceChildren(...data.turns.map((turn, i) =>
    el("div", { class: "turn" },
      ...turn.lines.map(line),
      el("p", { class: "effect" }, el("b", {}, "What the sentence did: "), ...rich(turn.effect)),
      el("button", { type: "button", class: "again", onclick: () => choose(state.choices.slice(0, i)) }, "Choose differently here"))));
  $("options").replaceChildren(...(data.options.length
    ? [el("h2", {}, "What do you say?"), ...data.options.map((option) =>
        el("button", { type: "button", class: "option", onclick: () => choose(state.choices + option.id) }, plain(option)))]
    : []));
  $("note").replaceChildren();
  $("later").replaceChildren();
  if (data.note) {
    const note = data.note;
    $("note").append(el("article", { class: "sheet" },
      el("h2", {}, `Note for ${name}`),
      el("dl", {},
        ...entry("Your goal", rich(note.goal)),
        ...entry("What lay behind it", rich(note.behind)),
        ...entry("Your step, in your words", ["“", ...rich(note.step), "”"]),
        ...entry("By", rich(note.day)),
        ...entry("You will know when", rich(note.sign)),
        ...entry("What I will ask first next time", rich(note.next_first))),
      el("p", { class: "small" }, `This note goes to ${name} only. Nothing goes to an employer.`)));
    const later = data.later;
    const smaller = later.smaller && el("p", {}, el("b", {}, "The smaller step: "), "“", ...rich(later.smaller.step), "” By: ",
      ...rich(later.smaller.day), ". Sign: ", ...rich(later.smaller.sign));
    $("later").append(el("article", { class: "sheet" },
      el("h2", {}, "Two weeks later"),
      el("p", {}, el("span", { class: "outcome" }, OUTCOMES[later.outcome])),
      ...later.lines.map(line),
      ...(smaller ? [smaller] : [])));
    remember(data);
  }
  renderCompare(data);
}

function remember(data) {
  const list = (state.finished[data.leader] ||= []);
  const at = list.findIndex((d) => d.choices === data.choices);
  if (at >= 0) list.splice(at, 1);
  list.push(data);
}

function renderCompare() {
  const list = (state.finished[state.leader.id] || []).slice(-2);
  if (list.length < 2) return $("compare").replaceChildren();
  $("compare").replaceChildren(
    el("h2", {}, "Two endings, side by side"),
    el("div", { class: "pair" }, ...list.map((d, i) =>
      el("article", { class: "sheet ending" },
        el("h2", {}, i ? "Latest" : "Before"),
        el("dl", {},
          ...d.turns.flatMap((turn, n) => entry(["First", "Second", "Third"][n] + " you said", [plain(turn.lines[0])])),
          ...entry("Step", [plain(d.note.step)]),
          ...entry("By", [plain(d.note.day)]),
          ...entry("Sign", [plain(d.note.sign)]),
          ...entry("Two weeks later", [el("span", { class: "outcome" }, OUTCOMES[d.later.outcome])]))))));
}

const talkUrl = (choices) => `/api/leaders/${state.leader.id}/talk?choices=${choices}`;

function choose(choices) {
  return guarded(async () => {
    const data = await get(talkUrl(choices));
    const back = choices.length < state.choices.length;
    state.choices = choices;
    renderTalk(data);
    const turns = $("turns").children;
    const target = back ? $("options") : turns[turns.length - 1];
    target?.scrollIntoView({ block: "start", behavior: "smooth" });
  });
}

function start() {
  return guarded(async () => {
    const id = document.querySelector('input[name="leader"]:checked').value;
    state.leader = leaders.find((leader) => leader.id === id);
    const [record, data] = await Promise.all([get(`/api/leaders/${id}/record`), get(talkUrl(""))]);
    state.record = record;
    state.choices = "";
    renderRecord();
    $("who").replaceChildren(
      el("h2", {}, `${state.leader.name}, ${state.leader.role.toLowerCase()}`),
      line({ who: "leader", parts: [{ text: state.leader.goal }] }),
      line({ who: "leader", parts: [{ text: state.leader.opening }] }));
    renderTalk(data);
    $("start").hidden = true;
    $("lede").hidden = true;
    $("session").hidden = false;
    showTour();
    window.scrollTo(0, 0);
  });
}

function showTour() {
  $("tour").hidden = state.tour >= TOUR.length;
  if ($("tour").hidden) return;
  $("tour-text").textContent = `Tour ${state.tour + 1} of ${TOUR.length}: ${TOUR[state.tour]}`;
  const last = state.tour === TOUR.length - 1;
  $("tour-next").textContent = last ? "Done" : "Next";
  $("tour-close").hidden = last;
}

$("go").addEventListener("click", start);
$("back").addEventListener("click", () => { renderStart(); window.scrollTo(0, 0); });
$("reset").addEventListener("click", () => { state = fresh(); renderStart(); window.scrollTo(0, 0); });
$("tour-next").addEventListener("click", () => { state.tour += 1; showTour(); });
$("tour-close").addEventListener("click", () => { state.tour = TOUR.length; showTour(); });

state = fresh();
guarded(async () => {
  leaders = await get("/api/leaders");
  renderStart();
});
