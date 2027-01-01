const $ = (id) => document.getElementById(id);
const LIMITS = ["right_percent", "slips", "learners"];
let start = null;

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

function limits() {
  return Object.fromEntries(LIMITS.map((key) => [key, Number($(key).value)]));
}

function limitsValid() {
  return LIMITS.every((key) => $(key).value !== "" && $(key).checkValidity());
}

async function post(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "The request failed.");
  return data;
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function highlighted(text, quote) {
  const at = text.indexOf(quote);
  return el("blockquote", {}, text.slice(0, at), el("mark", {}, quote), text.slice(at + quote.length));
}

function renderAnswer(result) {
  const box = $("answer");
  const source = {
    recorded: "Recorded answer of a Claude model",
    search: "Search in the text, no model",
    check: "Stopped by code, before any model or search",
  }[result.source];
  box.replaceChildren(el("h2", {}, "What the learner gets"), el("span", { class: "tag" }, source));
  if (result.status === "patient_data") {
    const seen = result.found.map((f) => el("li", {}, `“${f.text}”: ${f.label} (kind ${f.kind} of 18)`));
    box.append(
      el("p", { class: "refusal" }, "Refused. This question holds patient data. Ask again without it."),
      el("p", {}, "What was seen, under the US health privacy rule (HIPAA, 45 CFR 164.514(b)(2)):"),
      el("ul", {}, ...seen),
      el("p", {}, "The one line written to the log:"),
      el("code", {}, result.log_line),
    );
  } else if (result.status === "not_in_text") {
    box.append(el("p", { class: "refusal" }, "Refused. The approved text does not answer this question."));
  } else if (result.status === "quote_missing") {
    box.append(el("p", { class: "refusal" }, "Not shown. The answer quoted words that are not in the text."));
  } else {
    box.append(
      el("p", { class: "answer" }, result.answer || "No written answer. This is the closest passage in the text."),
    );
    for (const p of result.passages) {
      box.append(
        el("h3", {}, `Section ${p.section}: ${p.title}`),
        highlighted(p.text, p.quote),
        el("p", { class: "year" }, "From the FY 2027 text (US fiscal year, from October 2026). Quote found letter by letter."
          + (p.last_year ? "" : " Last year's text has the same words.")),
      );
      if (p.last_year) {
        box.append(el("div", { class: "changed" },
          el("p", {}, "This rule changed this year. The answer uses the new text. Last year's text (FY 2026) said:"),
          el("blockquote", {}, p.last_year)));
      }
    }
  }
}

function table(head, rows) {
  return el("div", { class: "scroll" },
    el("table", {},
      el("tr", {}, ...head.map((h) => el("th", {}, h))),
      ...rows.map((row) => el("tr", {}, ...row.map((cell) => el("td", {}, String(cell)))))));
}

function proof(line) {
  if (line.key === "answers") {
    const rows = [...line.proof].sort((a, b) => a.ok - b.ok);
    return [
      el("p", {}, "Each test question, the section it needs and the section the answer quoted. Misses first."),
      table(["Question", "Needs", "Quoted", "Result"], rows.map((r) => [
        r.question, r.expected.join(", ") || "refusal", r.got.join(", ") || "refusal", r.ok ? "right" : "wrong",
      ])),
    ];
  }
  if (line.key === "patient") {
    return [
      el("p", {}, "All made up. The checks were written while looking at the test set. The fresh questions were "
        + "written by a model afterwards, and the checks were not changed. Misses first."),
      table(["Planted patient data", "Set", "Result"], [...line.planted].sort((a, b) => a.ok - b.ok)
        .map((r) => [r.question, r.set, r.ok ? "stopped" : "got through"])),
      table(["Harmless look-alike", "Set", "Result"], [...line.harmless].sort((a, b) => a.ok - b.ok)
        .map((r) => [r.question, r.set, r.ok ? "let through" : "wrongly stopped"])),
    ];
  }
  if (line.key === "money") return line.sum.map((text) => el("p", {}, text));
  return [
    el("p", {}, "A missed limit comes first, otherwise the highest failure rate of this run. The others:"),
    table(["Risk", "Owner"], line.others.map((r) => [r.risk, r.owner])),
  ];
}

function renderBoard(board) {
  $("verdict").textContent = board.release ? "Release" : "Not yet";
  $("verdict").className = board.release ? "good" : "bad";
  $("reason").textContent = board.reason;
  const open = new Set([...document.querySelectorAll("#lines details[open]")].map((d) => d.dataset.key));
  $("lines").replaceChildren(...board.lines.map((line) => {
    const word = line.key === "risk" ? "Owned" : line.passed ? "Met" : "Missed";
    const node = el("details", { "data-key": line.key },
      el("summary", {},
        el("span", { class: `mark ${line.passed ? "good" : "bad"}` }, `${word}. `),
        el("strong", {}, `${line.title}: `), line.summary),
      ...proof(line));
    node.open = open.has(line.key);
    return node;
  }));
}

async function ask() {
  showError("");
  if (!limitsValid()) return showError("A board limit is empty or out of range.");
  const text = $("own").value.trim();
  const body = text ? { text, limits: limits() } : { question_id: $("pick").value, limits: limits() };
  $("go").disabled = true;
  try {
    const data = await post("/api/ask", body);
    $("results").hidden = false;
    renderAnswer(data.result);
    renderBoard(data.board);
    $("results").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    showError(error.message);
  } finally {
    $("go").disabled = false;
  }
}

async function decide() {
  showError("");
  $("limit-error").hidden = limitsValid();
  if (!limitsValid()) return;
  try {
    renderBoard(await post("/api/board", limits()));
  } catch (error) {
    showError(error.message);
  }
}

function showChosen() {
  $("chosen").textContent = $("pick").selectedOptions[0].textContent;
}

function tour(open) {
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
}

function reset() {
  $("own").value = "";
  $("pick").selectedIndex = 0;
  for (const key of LIMITS) $(key).value = start.limits[key];
  $("results").hidden = true;
  tour(false);
  showChosen();
  $("lines").replaceChildren();
  showError("");
  $("limit-error").hidden = true;
  window.scrollTo(0, 0);
}

async function askPicked(id) {
  $("own").value = "";
  $("pick").value = id;
  showChosen();
  await ask();
}

const TOUR = [
  ["1 of 4. A rule and its exception. Ask about glaucoma in both eyes: the answer shows two sections.",
    "Ask it", () => askPicked("glaucoma")],
  ["2 of 4. Now a question with a name, a record number and a birth date in it.",
    "Ask it", () => askPicked("patient")],
  ["3 of 4. The board wants no patient data to get through. Suppose it accepted 3, and watch the decision.",
    "Allow 3", async () => { $("slips").value = 3; await decide(); $("board").scrollIntoView(); }],
  ["4 of 4. Each board line opens its proof. The genetic disorder question shows a rule that changed this year.",
    "Close tour", null],
];
let step = 0;

function showStep() {
  tour(true);
  $("tour-text").textContent = TOUR[step][0];
  $("tour-next").textContent = TOUR[step][1];
}

$("tour-start").addEventListener("click", () => { step = 0; showStep(); });
$("tour-next").addEventListener("click", async () => {
  const action = TOUR[step][2];
  if (!action) { tour(false); return; }
  $("tour-next").disabled = true;
  await action();
  $("tour-next").disabled = false;
  step += 1;
  showStep();
});
$("ask").addEventListener("submit", (event) => { event.preventDefault(); ask(); });
$("pick").addEventListener("change", () => { $("own").value = ""; showChosen(); });
$("reset").addEventListener("click", reset);
for (const key of LIMITS) $(key).addEventListener("change", decide);

fetch("/api/start").then((r) => r.json()).then((data) => {
  start = data;
  $("pick").replaceChildren(...data.questions.map((q) => el("option", { value: q.id }, q.question)));
  for (const key of LIMITS) $(key).value = data.limits[key];
  showChosen();
});
