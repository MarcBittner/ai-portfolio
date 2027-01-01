const $ = (id) => document.getElementById(id);

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...children.filter((c) => c !== null && c !== false));
  return node;
}

const table = (head, rows) => (rows.forEach((tr) => [...tr.children].forEach((td, i) => { td.dataset.label = head[i]; })),
  el("div", { class: "scroll" },
    el("table", {},
      el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))),
      el("tbody", {}, ...rows))));

const row = (...cells) => el("tr", {}, ...cells.map((c) => el("td", {}, c)));

const picked = () => ({
  change: $("change").value || "reason",
  draft: document.querySelector("input[name=draft]:checked").value,
});

let state = null;
let latest = 0;

async function call(url, options) {
  const response = await fetch(url, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "The server could not do that. Try again.");
  return body;
}

async function load() {
  const asked = ++latest;
  const { change, draft } = picked();
  $("status").textContent = "Reading the system…";
  try {
    const next = await call(`/api/state?change=${change}&draft=${draft}`);
    if (asked !== latest) return;
    state = next;
    render();
    $("status").textContent = "";
  } catch (error) {
    $("status").textContent = error.message;
  }
}

function render() {
  if (!$("change").options.length) {
    for (const c of state.changes) $("change").append(el("option", { value: c.key }, c.title));
    $("change").value = state.change;
  }
  $("request").textContent = `The request: ${state.request}`;
  $("document").href = `/change-document?change=${state.change}&draft=${state.draft}`;

  const feeds = { accounts: "sends accounts to the calculator and the branch screen", calculator: "sends charges to the file and the printer" };
  $("map").replaceChildren(...state.programs.map((p) =>
    el("article", { class: `program ${p.key}${p.touched ? " hit" : ""}` },
      el("h3", {}, p.name),
      el("p", { class: "job" }, p.job + (feeds[p.key] ? `; ${feeds[p.key]}` : "")),
      el("p", { class: "mark" }, p.touched ? "Touched" : "Not touched"),
      p.touched && el("ul", {}, ...p.why.map((w) => el("li", {}, w))))));
  $("others").replaceChildren(...state.otherReaders.map((o) => el("p", {}, o)));
  $("byhand").textContent = `Listed by hand, the analysis cannot see it: ${state.byHand}`;

  $("verdict").replaceChildren();
  $("contract").replaceChildren();
  $("cases").replaceChildren(table(
    ["Case", "Born", "Balance", "Fee date", "Should be", "Account"],
    state.cases.map((c) => row(`${c.no}. ${c.title}`, c.born, c.balance, c.feeDate, c.expected, c.number))));

  const plan = state.plan;
  $("plan-summary").textContent = `${plan.effort} days of work. Done ${plan.done}, counted from today, ${plan.today}.`;
  $("plan").replaceChildren(table(
    ["Step", "Who", "Days", "From", "To", "How the days were reached"],
    plan.steps.map((s) => row(s.title, s.who, String(s.days), s.start, s.end, s.how))).firstChild);

  renderAudit(state.audit);
  $("approval").textContent = "";
}

function renderAudit(audit) {
  $("badge").textContent = audit.closed ? "Closed" : "Open";
  $("badge").classList.toggle("closed", audit.closed);
  $("waiting").textContent = audit.released && !audit.closed
    ? "The two-person rule is released into your copy. The point stays Open until you try to break it and the proof is taken."
    : "";
  const touched = state.programs.filter((p) => p.touched).length;
  $("summary").replaceChildren(...[
    [`${touched} of 5 programs touched`, "#touched"],
    [`${state.cases.length} test cases`, "#tests-title"],
    [`planned finish ${state.plan.done}`, "#plan-title"],
    [`audit point A-14: ${audit.closed ? "Closed" : "Open"}`, "#audit"],
  ].map(([text, href]) => el("a", { href }, text)));
  $("proof").replaceChildren(...(audit.closed ? [
    el("div", { class: "sheet" },
      el("h3", {}, "Proof"),
      el("p", {}, "The rule, read from the database:"),
      el("ul", {}, ...audit.rules.map((r) => el("li", {}, el("code", {}, r)))),
      el("p", {}, `Tried on your copy, ${audit.at}:`),
      el("ul", {}, ...audit.checks.map((c) => el("li", {}, `${c.what}. ${c.result}.`))),
      el("p", {}, "Fingerprint of the rule, the results and the time: ", el("code", {}, audit.fingerprint))),
  ] : []));
}

function renderRun(run) {
  const failed = run.cases.filter((c) => !c.passed);
  const where = [...new Set(failed.flatMap((c) => c.fields.filter((f) => !f.ok).map((f) => f.name.split(",")[0].toLowerCase())))];
  const places = where.length > 1 ? `${where.slice(0, -1).join(", ")} and ${where.at(-1)}` : where[0];
  const verdict = el("div", { class: `verdict ${run.passed ? "good" : "bad"}` },
    el("strong", {}, run.passed
      ? `All ${run.cases.length} cases passed.`
      : `${failed.length} of ${run.cases.length} cases failed, in: ${places}.`),
    el("p", {}, run.wayBackHolds
      ? "Way back checked: today's programs give the same results on the changed database."
      : "Way back fails: today's programs give other results on the changed database."));
  if (run.note) verdict.append(el("p", {}, run.note));
  if (run.released) verdict.append(el("p", {}, "The fixed version is now released into your copy. Try to approve your own fee change below."));
  if (!run.passed) {
    const first = failed[0];
    const field = first.fields.find((f) => !f.ok);
    verdict.append(
      el("p", {}, `First failure, case ${first.no}. ${field.name}: ${field.new}. Expected: ${field.expected}.`),
      el("p", {}, "The line in the nightly file, today and changed. Every column has a fixed width:"),
      el("pre", {}, `${"today".padEnd(9)}${first.oldLine}\n${"changed".padEnd(9)}${first.newLine}`));
  }
  $("verdict").replaceChildren(verdict);

  $("cases").replaceChildren(...run.cases.map((c) => {
    const data = state.cases.find((d) => d.no === c.no);
    return el("details", { class: c.passed ? "case good" : "case bad" },
      el("summary", {}, `${c.passed ? "Passed" : "Failed"} · ${c.no}. ${c.title}`),
      el("p", {}, `Born ${data.born}. Balance ${data.balance}. Fee date ${data.feeDate}. Should be: ${data.expected}.`),
      table(["Field", "Today", "Changed", "Expected", "Result"],
        c.fields.map((f) => row(f.name, f.old, f.new, f.expected, f.ok ? "Matches" : "Differs"))));
  }));

  const name = (fresh) => (fresh ? "changed" : "today's");
  $("contract").replaceChildren(
    el("h3", {}, "Interface check before release"),
    el("p", { class: "hint" }, "A contract test: the general ledger's loader says what it accepts, and each file is checked against it before either is released."),
    table(["File written by", "Read by", "Lines", "Refused", "Why"],
      run.pairs.filter((p) => run.loaderChanged || !p.newReader).map((p) => row(`${name(p.newWriter)} writer`, run.loaderChanged ? `${name(p.newReader)} loader` : "today's loader", String(p.lines), String(p.refused), p.ok ? "accepted" : p.firstError))),
    el("p", {}, run.readerFirst ? "So the loader is released first, then the writer." : run.loaderChanged ? "" : "This version does not change the loader."));
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("run");
  button.disabled = true;
  $("status").textContent = "Running the tests… visitors take turns.";
  try {
    const run = await call("/api/run", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(picked()),
    });
    renderRun(run);
    renderAudit(run.audit);
    $("status").textContent = run.passed ? "All cases passed. See Test cases below." : "Some cases failed. See Test cases below.";
    $("verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    $("status").textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

$("change").addEventListener("change", load);
for (const radio of document.querySelectorAll("input[name=draft]")) radio.addEventListener("change", load);

$("approve").addEventListener("click", async () => {
  $("approval").textContent = "Trying…";
  try {
    const result = await call("/api/approve", { method: "POST" });
    renderAudit(result.audit);
    $("approval").textContent = result.message + (result.audit.closed ? " A-14 is Closed; the proof is below." : "");
  } catch (error) {
    $("approval").textContent = error.message;
  }
});

$("reset").addEventListener("click", async () => {
  await call("/api/reset", { method: "POST" });
  location.reload();
});

const tour = [
  ["1. Under The change, keep the student waiver or pick another. The orange boxes, the cases and the dates follow.", "change"],
  ["2. With First attempt chosen, press Run the tests. The ledger file, the list of charges sent to the accounting book, fails.", "run"],
  ["3. Choose Fixed version and press Run the tests again. Everything passes and the change is released into your copy.", "form"],
  ["4. Press Approve my own fee change. You are refused, and A-14 turns Closed with its proof.", "approve"],
];
let step = 0;

function showStep() {
  const [text, target] = tour[step];
  $("tour").hidden = false;
  $("tour-text").textContent = text;
  $("tour-next").textContent = step === tour.length - 1 ? "Close tour" : "Next";
  $(target).scrollIntoView({ behavior: "smooth", block: "center" });
}

$("tour-start").addEventListener("click", () => { step = 0; showStep(); });
$("tour-next").addEventListener("click", () => {
  if (++step === tour.length) $("tour").hidden = true;
  else showStep();
});

// A reload must not bring back the browser's remembered choice.
$("form").reset();
load();
