const $ = (id) => document.getElementById(id);
let changes = [];
let lastWeek = false;
let busy = false;
let shown = null;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

const picked = () => changes.find((c) => c.key === document.querySelector("input[name=change]:checked").value);

function controls() {
  $("run").disabled = busy || !changes.length;
  $("add").disabled = busy || lastWeek;
  $("reset").disabled = busy;
  $("tour-next").disabled = busy;
  $("week-note").textContent = lastWeek
    ? "Last week's incident is in the checks. Start over takes it out."
    : "A sixth mistake happened on 22 December 2026 and has no check yet. Adding it proves a new check and runs this change again.";
}

async function load() {
  try {
    const response = await fetch("/api/changes");
    if (!response.ok) throw new Error();
    changes = await response.json();
    $("choices").replaceChildren(...changes.map((c, i) => el("label", { className: "choice" },
      el("input", { type: "radio", name: "change", value: c.key, checked: i === 0 }), el("span", {}, c.task))));
  } catch {
    $("choices").textContent = "The changes did not load. Reload the page.";
  }
  controls();
}

async function check() {
  if (busy) return false;
  busy = true;
  controls();
  const change = picked();
  $("result").hidden = true;
  $("status").textContent = "Running the checks on the server…";
  try {
    const response = await fetch("/api/check", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ change: change.key, lastWeek }),
    });
    if (!response.ok) throw new Error();
    render(change, await response.json());
    $("status").textContent = "";
    $("verdict").scrollIntoView({ block: "start" });
    return true;
  } catch {
    $("status").textContent = "The check did not finish. Press the button again.";
    return false;
  } finally {
    busy = false;
    controls();
  }
}

function markedLines(block) {
  const rows = [
    ...block.removed.map((t) => el("span", { className: "del" }, "− " + t)),
    ...block.added.map((t) => el("span", { className: "add" }, "+ " + t)),
  ];
  return el("div", { className: "code scroll" }, el("pre", {}, ...rows));
}

function finding(f) {
  const facts = el("dl", {},
    el("dt", {}, "Check"), el("dd", {}, f.rule),
    el("dt", {}, "Expected"), el("dd", {}, f.expected),
    el("dt", {}, "Got"), el("dd", {}, f.got));
  const card = el("article", { className: "finding" },
    el("h3", {}, `Back again: ${f.title} (first seen ${f.date})`),
    el("div", {}, f.customers), facts);
  if (f.lines.length) {
    card.append(el("div", {}, f.lines.length === 1
      ? "Take these lines out of the change and the check passes again:"
      : "Take these lines out of the change together and the check passes again:"));
    for (const block of f.lines) {
      card.append(el("div", { className: "sub" }, `${block.file}, line ${block.line}`), markedLines(block));
    }
  } else {
    card.append(el("div", {}, "No small set of lines could be taken out to make the check pass again."));
  }
  return card;
}

function run(label, status, commit, words) {
  const cell = el("td", {}, el("span", { className: `tag ${status}` }, words[status]),
    ...(commit ? [el("span", { className: "sub" }, commit)] : []));
  cell.dataset.label = label;
  return cell;
}

const WORDS = { passed: "passed", failed: "failed", error: "could not run" };

function proofRow(p) {
  const step = (s) => `step ${s.sha}: ${s.subject}`;
  return el("tr", { className: p.lastWeek ? "new-row" : "" },
    el("td", {}, `${p.date}: ${p.title}`, el("span", { className: "sub" }, p.rule)),
    run("Where it was caused", p.broke.status, step(p.broke), WORDS),
    run("Where it was repaired", p.fixed.status, step(p.fixed), WORDS),
    run("On this change", p.change, null, WORDS));
}

function render(change, result) {
  shown = result;
  const stopped = result.verdict === "stopped";
  const count = result.suite.length;
  const verdict = $("verdict");
  verdict.className = result.verdict;
  const own = `The agent's own tests: ${result.ownTests.summary}.`;
  verdict.replaceChildren(
    el("strong", {}, stopped ? "Stopped" : "Ready to ship"),
    el("div", {}, stopped
      ? `This change brings back ${result.stopped.length === 1 ? "a past mistake" : `${result.stopped.length} past mistakes`}. ${own}`
      : `All ${count} proven checks passed. ${own} A mistake with no check yet would not be seen.`));
  $("findings").replaceChildren(...result.stopped.map(finding));
  $("suite").replaceChildren(...result.suite.map(proofRow));
  $("thrown").replaceChildren(...result.thrownOut.map((p) => el("p", { className: "small" },
    `Thrown out: “${p.rule}” (written after ${p.date}). ${p.reason} ` +
    `Caused: ${WORDS[p.broke.status]}. Repaired: ${WORDS[p.fixed.status]}.`)));
  renderDiff(change.diff, result.stopped.flatMap((f) => f.lines));
  $("diff-box").open = false;
  $("result").hidden = false;
  $("verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function renderDiff(diff, marks) {
  let file = "", oldLine = 0, newLine = 0, inHunk = false;
  const out = [];
  const marked = (side, line) => marks.some((m) => m.file === file &&
    line >= (side === "add" ? m.line : m.oldLine) &&
    line < (side === "add" ? m.line + m.added.length : m.oldLine + m.removed.length));
  for (const text of diff.split("\n")) {
    const path = text.match(/^diff --git a\/(\S+)/);
    const hunk = text.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)/);
    if (path) {
      file = path[1];
      inHunk = false;
      out.push(el("span", { className: "file" }, file));
    } else if (hunk) {
      [oldLine, newLine, inHunk] = [Number(hunk[1]), Number(hunk[2]), true];
      out.push(el("span", { className: "sub" }, `from line ${newLine}`));
    } else if (inHunk && text.startsWith("+")) {
      out.push(el("span", { className: marked("add", newLine) ? "add culprit" : "add" }, text));
      newLine += 1;
    } else if (inHunk && text.startsWith("-")) {
      out.push(el("span", { className: marked("del", oldLine) ? "del culprit" : "del" }, text));
      oldLine += 1;
    } else if (inHunk && text.startsWith(" ")) {
      out.push(el("span", {}, text));
      oldLine += 1;
      newLine += 1;
    }
  }
  $("diff").replaceChildren(...out);
}

async function addLastWeek() {
  lastWeek = true;
  if (!(await check())) lastWeek = false;
  controls();
}

function startOver() {
  lastWeek = false;
  shown = null;
  $("result").hidden = true;
  $("status").textContent = "";
  $("tour").hidden = true;
  const first = document.querySelector("input[name=change]");
  if (first) first.checked = true;
  controls();
  window.scrollTo(0, 0);
}

const choose = (key) => { document.querySelector(`input[value=${key}]`).checked = true; };
const TOUR = [
  { text: "1 of 4. The first change reuses invoice numbers. Next checks it.", button: "Next",
    go: () => { lastWeek = false; choose("no-gaps"); return check(); } },
  { text: "2 of 4. Stopped, with the old mistake and the line. Next checks a refund change.", button: "Next",
    go: () => { choose("own-items"); return check(); } },
  { text: "3 of 4. Ready to ship, because no check covers last week yet. Next adds that incident.", button: "Next",
    go: addLastWeek },
  { text: "4 of 4. The same change is now stopped. A new mistake became a check.", button: "Close",
    go: () => {} },
];
let step = 0;

function showStep() {
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[step].text;
  $("tour-next").textContent = TOUR[step].button;
}

$("tour-start").addEventListener("click", () => {
  if (!changes.length) return;
  startOver();
  step = 0;
  showStep();
});
$("tour-next").addEventListener("click", async () => {
  if (step === TOUR.length - 1) { $("tour").hidden = true; return; }
  if (await TOUR[step].go() === false) return;
  step += 1;
  showStep();
});
$("pick").addEventListener("submit", (event) => { event.preventDefault(); check(); });
$("pick").addEventListener("change", () => {
  if (shown) $("status").textContent = "The result below is for the change chosen before. Press Check this change.";
});
$("add").addEventListener("click", addLastWeek);
$("reset").addEventListener("click", startOver);
load();
