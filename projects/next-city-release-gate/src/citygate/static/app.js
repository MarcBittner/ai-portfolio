"use strict";

const $ = (id) => document.getElementById(id);
const SCORE_LABELS = { retrieval: "Right section found", grounding: "Answer backed by the text", refusal: "Refused when it should" };
const WRITERS = { model: "a live model", recorded: "a recorded answer of a Claude model", rules: "rules, no model" };
let state = null;

function h(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, value);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

async function call(path, body) {
  const options = body === undefined ? {} : { method: "POST" };
  if (body) Object.assign(options, { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request did not work. Try again.");
  return data;
}

function marked(text, quote) {
  const pre = h("pre", {});
  const lines = quote.split("\n").map((l) => l.trim()).filter(Boolean);
  let rest = text;
  // Quoted lines appear in the section in the same order, so one pass finds them all.
  for (const line of lines) {
    const at = rest.indexOf(line);
    if (at < 0) continue;
    pre.append(rest.slice(0, at), h("mark", {}, line));
    rest = rest.slice(at + line.length);
  }
  pre.append(rest);
  return pre;
}

function answerBlock(result) {
  const parts = [h("p", { class: "question" }, result.question), h("p", { class: "answer" }, result.answer)];
  if (result.district_from_map) {
    parts.push(h("p", { class: "hint" }, `Lot ${result.lot} lies in district ${result.district_from_map} on the made-up district map (point in polygon).`));
  }
  if (result.note) parts.push(h("p", { class: "verdict" }, result.note));
  if (result.section) {
    const checked = result.problems.length ? `Check failed: ${result.problems.join(", ")}.` : "Checked: the quote and every number are in this section.";
    parts.push(h("h3", {}, `Quoted from section ${result.section.id}, ${result.section.title}`),
      marked(result.section.text, result.quote),
      h("p", { class: "hint" }, `Worded by ${WRITERS[result.writer]}. ${checked}`));
  }
  return parts;
}

function renderExample() {
  const ex = state.example;
  const box = $("example");
  box.replaceChildren(h("p", { class: "hint" }, ex.served
    ? `Served by live version ${state.version}.`
    : "Harbor is not live. This is what the last test run got."), ...answerBlock(ex));
  if (ex.right) {
    box.append(h("p", { class: "verdict bad" }, `Wrong: section ${ex.right.section} says ${ex.right.value}.`));
  }
  if (!ex.served && ex.cut_parts.length) {
    box.append(h("h3", {}, "The table, as the search sees it: cut apart"),
      h("p", { class: "hint" }, "A row without the header line does not say which number is the front yard."));
    ex.cut_parts.forEach((part, i) => {
      if (part.includes("|")) box.append(h("p", { class: "hint" }, `Piece ${i + 1} of the cut text`), h("pre", { class: "piece" }, part));
    });
  }
}

function status(city) {
  if (city.live) return ["Live", "good"];
  if (city.passed) return ["Passed, off", ""];
  return ["Not ready", "bad"];
}

function renderBoard() {
  const open = new Set([...document.querySelectorAll("#board details[open]")].map((d) => d.dataset.key));
  $("board").replaceChildren(...state.board.map((city) => {
    const [label, tone] = status(city);
    const row = h("div", { class: "city" },
      h("div", { class: "city-head" }, h("strong", {}, city.name), h("span", { class: `badge ${tone}` }, label),
        h("span", {}, `${city.total - city.missed} of ${city.total} questions pass`)),
      h("div", { class: "scores" }, ...Object.entries(SCORE_LABELS).map(([key, text]) =>
        h("span", {}, `${text}: ${city.scores[key][0]}/${city.scores[key][1]}`))));
    if (city.missed) row.append(h("p", { class: "hint" }, city.reason));
    const details = h("details", { "data-key": city.key }, h("summary", {}, "Test questions"),
      h("p", { class: "hint" }, `Districts: ${city.districts.join(", ")}. Lengths in ${city.units}.`),
      h("ul", { class: "qs" }, ...city.questions.map((q) => h("li", { class: q.passed ? "" : "miss" },
        h("div", {}, h("strong", {}, q.passed ? "Pass: " : "Miss: "), q.question),
        h("div", {}, q.answer),
        h("div", { class: "hint" }, q.passed ? `Worded by ${WRITERS[q.writer]}.` : q.why)))));
    details.open = open.has(city.key);
    row.append(details);
    return row;
  }));
}

function renderVerdict() {
  const harbor = state.board.find((c) => c.key === state.waiting.key);
  const last = state.last;
  let text;
  let tone = "bad";
  if (harbor.live) {
    text = `${harbor.name} is live: all ${harbor.total} questions pass, and so do the other cities. Version ${state.version} serves.`;
    tone = "good";
  } else if (last && last.action === "rollback") {
    text = `Rolled back to version ${last.version}. ${harbor.name} is off again.`;
    tone = "";
  } else {
    const verb = harbor.missed === 1 ? "question misses" : "questions miss";
    text = harbor.missed
      ? `${harbor.name} not ready: ${harbor.missed} of ${harbor.total} ${verb}. ${harbor.reason}`
      : `${harbor.name} passes, but the release was refused: ${((last && last.failed) || []).join(", ")} failed.`;
    if (last && last.action === "release" && !last.ok) text = `Scored just now, kept off. ${text}`;
  }
  $("verdict").textContent = text;
  $("verdict").className = `verdict ${tone}`;
}

function renderShared() {
  const box = $("shared-result");
  const last = state.last;
  box.replaceChildren();
  if (last && last.action === "shared") {
    const verdict = last.ok
      ? `Accepted: every live city passes. Version ${last.version} serves.`
      : `Refused. Version ${last.version} keeps serving, unchanged.`;
    box.append(h("p", { class: `verdict ${last.ok ? "good" : "bad"}` }, verdict),
      h("div", { class: "table" }, h("table", {},
        h("tr", {}, h("th", {}, "City"), h("th", {}, "Misses before"), h("th", {}, "Misses with the shortcut")),
        ...last.effect.map((e) => h("tr", {}, h("td", {}, e.waiting ? `${e.name} (waiting)` : e.name),
          h("td", {}, `${e.before} of ${e.total}`), h("td", {}, `${e.after} of ${e.total}`))))),
      ...last.broken.map((b) => h("p", {}, h("strong", {}, `${b.name} breaks. `),
        `"${b.question}" got this answer: "${b.answer}" ${b.why}`)));
  }
  $("version").textContent = `Version ${state.version} serves now.`;
  $("rollback").disabled = !state.can_roll_back;
  $("rollback-why").textContent = state.can_roll_back ? "" : "Nothing to go back to: no later version has been released.";
}

function renderSettings() {
  const s = state.waiting.settings;
  $("cut").value = s.cut;
  $("search").value = s.search;
  $("keep_tables").checked = s.keep_tables;
  $("rerank").checked = s.rerank;
  $("synonyms").replaceChildren(h("span", {}, "Words that mean the same:"), ...state.waiting.offered_synonyms.map((pair) => {
    const [left, right] = pair.split("=");
    const box = h("input", { type: "checkbox", value: pair });
    box.checked = s.synonyms.includes(pair);
    return h("label", { class: "check" }, box, ` "${left}" also means "${right}"`);
  }));
}

function render(next, keepSettings) {
  state = next;
  renderVerdict();
  if (!keepSettings) renderSettings();
  renderExample();
  renderBoard();
  renderShared();
  const live = state.board.filter((c) => c.live);
  const chosen = $("as_city").value;
  $("as_city").replaceChildren(...live.map((c) => h("option", { value: c.key }, c.name)));
  const preferred = live.find((c) => c.key === chosen) || live.find((c) => c.key === "quillmoor") || live[0];
  $("as_city").value = preferred.key;
  $("release").textContent = `Score and release ${state.waiting.name}`;
  const released = state.board.some((c) => c.key === state.waiting.key && c.live);
  $("release").disabled = released;
  if (released) $("release").textContent = `${state.waiting.name} is released`;
  $("settings").disabled = released;
  $("settings-title").textContent = released
    ? `${state.waiting.name}'s settings (its one file): locked while released. Roll back or reset to change them.`
    : `${state.waiting.name}'s settings (its one file): change them, then score again`;
  $("foot").textContent = `Meaning search: ${state.model}, in PostgreSQL with pgvector. ` +
    (state.gateway ? "A question you ask below is worded by a live model when its reply passes the check." : "No live model is connected: answers are recorded ones of a Claude model, or built by rules.");
}

async function act(button, path, body, keepSettings) {
  const buttons = [$("release"), $("shared"), $("rollback"), $("reset")];
  const before = buttons.map((b) => b.disabled);
  buttons.forEach((b) => { b.disabled = true; });
  const label = button && button.textContent;
  if (button) button.textContent = "Working…";
  try {
    const next = await call(path, body);
    buttons.forEach((b, i) => { b.disabled = before[i]; });
    if (button) button.textContent = label;
    render(next, keepSettings);
    return true;
  } catch (error) {
    buttons.forEach((b, i) => { b.disabled = before[i]; });
    if (button) button.textContent = label;
    $("verdict").textContent = error.message;
    $("verdict").className = "verdict bad";
    return false;
  }
}

$("release").addEventListener("click", () => act($("release"), "/api/release", {
  city: state.waiting.key,
  cut: $("cut").value,
  search: $("search").value,
  keep_tables: $("keep_tables").checked,
  rerank: $("rerank").checked,
  synonyms: [...document.querySelectorAll("#synonyms input:checked")].map((i) => i.value),
}));
// The other actions must not undo choices the visitor has ticked but not scored yet.
$("shared").addEventListener("click", () => act($("shared"), "/api/shared", null, true));
$("rollback").addEventListener("click", () => act($("rollback"), "/api/rollback", null));
$("reset").addEventListener("click", async () => {
  if (!(await act($("reset"), "/api/reset", null))) return;
  $("ask-result").replaceChildren();
  $("question").value = $("question").defaultValue;
  document.querySelectorAll("#board details").forEach((d) => { d.open = false; });
  if (step > 0) endTour();
});

$("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const box = $("ask-result");
  box.replaceChildren(h("p", {}, "Searching…"));
  try {
    const result = await call("/api/ask", { as_city: $("as_city").value, question: $("question").value });
    const other = result.other;
    const blocks = [];
    if (other) {
      blocks.push(h("p", { class: "verdict good" }, `Rows of ${other.city} this question could read: ${other.seen} of ${other.held}.`),
        h("p", {}, `Why: the database transaction was set to ${result.as_name}. A row rule in PostgreSQL shows that transaction no other city's rows, even to a query that asks for them by name.`));
    }
    blocks.push(...answerBlock(result));
    if (result.refused && result.pieces.length) {
      blocks.push(h("p", { class: "hint" }, `Search returned only ${result.as_name} text: sections ${[...new Set(result.found_sections)].join(", ")}.`));
    }
    box.replaceChildren(...blocks);
  } catch (error) {
    box.replaceChildren(h("p", { class: "verdict bad" }, error.message));
  }
});

const TOUR = [
  ["verdict", "Harbor was scored and is not ready. Below, see the question it misses and its table of distances cut in two."],
  ["shared", "A quick fix for every city at once? Press Change the shared code and see which city it breaks."],
  ["settings", "Fix Harbor's own file: tick Keep tables whole, \"street\" also means \"front\" and \"cars\" also means \"parking\". Then press Score and release Harbor."],
  ["ask-panel", "Last: press Ask. Quillmoor asks about a Brackenford zone and gets nothing of Brackenford's."],
];
let step = -1;

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
}

function showStep(next) {
  endTour();
  if (next >= TOUR.length) return;
  step = next;
  const [id, text] = TOUR[step];
  $("tour").hidden = false;
  $("tour-text").textContent = `Step ${step + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
  $(id).classList.add("spot");
  $(id).scrollIntoView({ block: "center", behavior: "smooth" });
}

$("tour-start").addEventListener("click", async () => {
  // The tour starts from a city that is not yet released.
  if (state && state.board.some((c) => c.key === state.waiting.key && c.live)) $("reset").click();
  showStep(0);
});
$("tour-next").addEventListener("click", () => showStep(step + 1));

act(null, "/api/state").then((ok) => { if (!ok) $("release").disabled = true; });
