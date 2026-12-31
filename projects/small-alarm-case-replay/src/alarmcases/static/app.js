const $ = (id) => document.getElementById(id);
let settings;
let report;
let runs = 0;
let tourStep = 0;

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  Object.assign(node, attrs);
  return node;
}

function row(cells, className, labels = []) {
  const tr = el("tr", null, { className: className || "" });
  for (const [i, cell] of cells.entries()) {
    const td = el("td");
    if (labels[i]) td.dataset.label = labels[i];
    td.append(...[].concat(cell));
    tr.append(td);
  }
  return tr;
}

function button(text, action) {
  return el("button", text, { type: "button", className: "quiet", onclick: action });
}

function startingPoints(key) {
  return settings.rules.find((r) => r.key === key).points;
}

function setControls(rule, points, line) {
  $("rule").value = rule;
  $("points").value = points;
  $("line").value = line;
  showValues();
}

function showValues() {
  $("points-out").textContent = `${$("points").value} (started at ${startingPoints($("rule").value)})`;
  $("line-out").textContent = $("line").value;
}

async function run() {
  const mine = ++runs;
  const body = { rule: $("rule").value, points: Number($("points").value), line: Number($("line").value) };
  $("verdict").className = "";
  $("verdict").textContent = "Working through the week…";
  let next;
  try {
    const answer = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!answer.ok) throw new Error();
    next = await answer.json();
  } catch {
    if (mine === runs) {
      $("verdict").className = "bad";
      $("verdict").textContent = "The week could not be worked through. Press the button to try again.";
    }
    return false;
  }
  if (mine !== runs) return false;
  report = next;
  render();
  return true;
}

function render() {
  const missed = report.attacks.filter((a) => !a.found);
  $("alarms-day").textContent = report.alarms_per_day;
  $("cases-day").textContent = report.cases_per_day;
  const counted = `${report.cases_total} cases in the week instead of ${report.alarms_total} alarms.`;
  $("verdict").className = missed.length ? "bad" : "ok";
  $("verdict").textContent = missed.length
    ? `${counted} Missed: ${missed.map((a) => a.name).join("; ")}.`
    : `${counted} All five attacks are still found.`;
  $("detail").hidden = true;

  $("attacks").replaceChildren(...report.attacks.map((a) => {
    const gathered = a.found
      ? [`Found ${a.found_at}`, el("small", `in case ${a.case}`)]
      : ["Missed", el("small", `best score ${a.best_score}, a case needs ${report.line}. ` +
          `Would have shown it: ${a.showing.rule}, ${a.showing.when}`)];
    const open = a.found
      ? button("Open its case", () => showCase(a.case))
      : button("Why it was missed", () => showMissed(a));
    return row([
      [a.name, el("small", a.who)],
      [`${a.signals} separate alarms`, el("small", `among ${report.alarms_total}; the first ${a.first_alarm}`)],
      gathered,
      open,
    ], a.found ? "" : "missed", [null, "Alarm by alarm", "Gathered into cases"]);
  }));

  $("days").replaceChildren(...report.days.map((d) => row([d.day, d.alarms, d.cases])));

  $("cases").replaceChildren(...report.cases.map((c) => row([
    c.number,
    [c.who, ...(c.attack ? [el("small", `Hidden attack: ${c.attack}`)] : [])],
    c.opened,
    c.score,
    c.owner,
    button("Open", () => showCase(c.number)),
  ], c.attack ? "attack" : "", ["Case", null, "Opened", "Points", "Owner"])));
}

function openDetail(...nodes) {
  const detail = $("detail");
  detail.replaceChildren(...nodes);
  detail.hidden = false;
  detail.focus({ preventScroll: true });
  detail.scrollIntoView({ behavior: "smooth", block: "start" });
}

function showCase(number) {
  const c = report.cases[number - 1];
  const table = el("table");
  const head = el("thead");
  head.append(el("tr"));
  for (const title of ["When", "Alarm", "Points"]) head.firstChild.append(el("th", title));
  const body = el("tbody");
  body.append(...c.signals.map((s) => row([
    s.when,
    [s.rule, el("small", `${s.technique} ${s.technique_name}`), ...(s.attack ? [el("small", "Part of the hidden attack")] : [])],
    [String(s.points), el("small", s.note)],
  ], s.attack ? "attack" : "")));
  table.append(head, body);
  const box = el("div", null, { className: "scroll" });
  box.append(table);
  openDetail(
    el("h2", `Case ${c.number}: ${c.who}`),
    el("p", `Owner: ${c.owner}. Opened ${c.opened} with ${c.score} points; a case needs ${report.line}.`),
    el("p", `Time to look at it: ${c.limit}, so by ${c.due}. ` + (c.left
      ? `When its newest alarm arrived (${c.newest}), ${c.left} were still left.`
      : `Its newest alarm (${c.newest}) arrived after that time had run out.`)),
    el("small", "Made-up service level: 1 hour for a score a quarter or more above what a case needs, otherwise 4 hours."),
    box,
  );
}

function showMissed(a) {
  openDetail(
    el("h2", `Missed: ${a.name}`),
    el("p", `On ${a.who}. Its best score in the week is ${a.best_score} and a case needs ${report.line}, ` +
      "so no case shows it."),
    el("p", `The alarm that would have shown it: ${a.showing.rule}, ${a.showing.when}.`),
    el("p", a.showing.why),
  );
}

const TOUR = [
  {
    before: () => reset(false),
    text: () => `Step 1 of 4. The starting week: ${report.alarms_per_day} alarms a day become ` +
      `${report.cases_per_day} cases a day, and all five attacks are found.`,
    next: "Turn a noisy rule down",
  },
  {
    before: () => {
      const t = settings.tempting;
      setControls(t.rule, t.points, t.line);
      return run();
    },
    text: () => `Step 2 of 4. Script alarms are noisy, so they now score ${settings.tempting.points} points. ` +
      `The list falls to ${report.cases_total} cases, and one attack is gone.`,
    next: "Show what was lost",
  },
  {
    before: () => showMissed(report.attacks.find((a) => !a.found)),
    text: () => "Step 3 of 4. This is the alarm that would have shown it. A shorter list is not enough.",
    next: "Try a safer change",
  },
  {
    before: () => {
      setControls("wrong_passwords", 5, settings.line);
      return run();
    },
    text: () => `Step 4 of 4. Turning down wrong passwords instead gives ${report.cases_total} cases ` +
      `instead of ${report.starting_cases_total}, and all five are still found.`,
    next: "Close tour",
  },
];

async function showStep(step) {
  $("tour-next").disabled = true;
  const done = await TOUR[step].before();
  $("tour-next").disabled = false;
  if (done === false) return;
  tourStep = step;
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[step].text();
  $("tour-next").textContent = TOUR[step].next;
}

function closeTour() {
  $("tour").hidden = true;
}

function reset(top = true) {
  if (top) {
    closeTour();
    window.scrollTo(0, 0);
  }
  setControls(settings.tempting.rule, startingPoints(settings.tempting.rule), settings.line);
  return run();
}

async function start() {
  try {
    const answer = await fetch("/api/settings");
    if (!answer.ok) throw new Error();
    settings = await answer.json();
  } catch {
    $("verdict").className = "bad";
    $("verdict").textContent = "The page could not load. Reload it to try again.";
    return;
  }
  $("rule").replaceChildren(...settings.rules.map((r) => el("option", r.name, { value: r.key })));
  $("rule").onchange = () => {
    $("points").value = startingPoints($("rule").value);
    showValues();
  };
  $("points").oninput = showValues;
  $("line").oninput = showValues;
  $("controls").onsubmit = (event) => {
    event.preventDefault();
    closeTour();
    run();
  };
  $("reset").onclick = () => reset();
  $("tour-start").onclick = () => showStep(0);
  $("tour-next").onclick = () => (tourStep === TOUR.length - 1 ? closeTour() : showStep(tourStep + 1));
  reset(false);
}

start();
