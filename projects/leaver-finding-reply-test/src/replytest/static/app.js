"use strict";
const $ = (id) => document.getElementById(id);
let run = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function list(items) {
  const ul = el("ul");
  items.forEach((item) => ul.append(el("li", item)));
  return ul;
}

function block(title, ...nodes) {
  const section = el("section");
  section.append(el("h2", title), ...nodes);
  return section;
}

function table(head, rows) {
  const box = el("div", undefined, "scroll");
  const t = el("table");
  const tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr);
  rows.forEach((row) => {
    const line = el("tr");
    row.forEach((cell) => line.append(el("td", String(cell))));
    t.append(line);
  });
  box.append(t);
  return box;
}

function fold(summary, ...nodes) {
  const details = el("details");
  details.append(el("summary", summary), ...nodes);
  return details;
}

function chosen() {
  return document.querySelector("input[name=reply]:checked").value;
}

async function get(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error("the server answered " + answer.status);
  return answer.json();
}

function draw(data) {
  const page = data.page;
  $("decision").textContent = data.decision;
  const sheet = $("sheet");
  const rating = el("p");
  rating.append(el("span", page.rating, "rating " + page.rating), document.createTextNode(" " + page.fact),
    el("br"), el("span", "The tool proposes a rating. The audit director decides it.", "fine"));
  const owners = el("ul");
  page.owners.forEach((o) => owners.append(el("li", `${o.who}, by ${o.by}: ${o.what}`)));
  if (!page.owners.length) owners.append(el("li", "Nobody: there is nothing to fix."));
  const external = fold("The two questions the external auditors will ask",
    ...data.external.map((q) => el("p", `${q.question} ${q.answer}`)),
    el("p", "Whether this matters for the financial statements is not decided by this tool.", "fine"));
  const words = fold("The same page in audit words",
    list([
      "Condition: what we found.",
      "Criteria: what should happen.",
      "Cause (root cause): why it happened.",
      "Effect: what it could cost.",
      "ITGC (IT general controls): controls over who can get into systems and change them. Removing a leaver's access is one.",
    ]));
  sheet.replaceChildren(
    el("p", "To the audit committee: access of people who have left", "title"),
    block("What should happen", list(page.should)),
    block("What we found", list(page.found)),
    block("Why it happened", el("p", page.why_note), list(page.why)),
    block("What it could cost", list(page.cost)),
    block("How serious", rating),
    block("What management says, and what the records say", el("p", `Management: “${page.says}”`), list(page.records)),
    block("Who fixes it, and by when", owners),
    block("Scope", el("p", page.scope, "fine"), el("p", "Tell the external auditors: they rely on this rule too."),
      external, words),
  );
  $("result").hidden = false;
}

async function test() {
  const mine = ++run;
  const reply = chosen();
  $("test").disabled = true;
  try {
    const data = await get("/api/test?reply=" + reply);
    if (mine !== run) return;
    draw(data);
    $("paper").href = "/api/paper?reply=" + reply;
    $("decision").scrollIntoView({ block: "start" });
  } catch (error) {
    if (mine !== run) return;
    $("result").hidden = false;
    $("sheet").replaceChildren();
    $("decision").textContent = `The test did not run (${error.message}). Press “Test this reply” again.`;
  } finally {
    $("test").disabled = false;
  }
}

function reference(data) {
  const c = data.practice.counts;
  $("practice-line").textContent =
    `In ${data.practice.total} practice cases: ${c["too mild"]} too mild, ${c["too harsh"]} too harsh, ` +
    `${c["cannot say"]} could not be said.`;
  $("fold-months").replaceChildren(table(
    ["Month", "All payouts", "Large payouts", "Properly approved", "Days the setting was off"],
    data.months.map((m) => [m.month, m.payouts, m.large, m.approved, m.days_off])));
  $("fold-logs").replaceChildren(table(["Log", "Keeps", "Reaches back to", "Rows"],
    data.logs.map((l) => [l.log, `${l.days} days`, l.from, l.rows])),
    el("p", "Before those dates nobody can show from these logs that an account was not used."));
  const lists = data.lists;
  $("fold-lists").replaceChildren(table(["List", "Workers on it", "On this list only"],
    Object.keys(lists.on_list).map((name) => [name, lists.on_list[name], lists.only_on_one[name]])),
    el("p", `${lists.workers} workers in all. ${lists.service_accounts} company accounts belong to programs, not people.`));
  $("fold-table").replaceChildren(el("p", data.table.set_by),
    table(["Rating", "When"], data.table.ratings.map((r) => [r.rating, r.means])),
    list(data.table.how_to_apply));
  const f = data.first_run;
  $("fold-practice").replaceChildren(
    el("p", "An AI helper that saw only the rating table and the situations wrote the expected rating for each case before the rules existed."),
    el("p", `First run: ${f.too_mild} too mild, ${f.too_harsh} too harsh, ${f.cannot_say} could not be said, ${f.right} matched. ${f.changed}`),
    el("p", `Now: ${c["too mild"]} too mild, ${c["too harsh"]} too harsh, ${c["cannot say"]} could not be said, ${c.right} matched.`),
    table(["Case", "Situation and reply", "Expected", "Tool says", "Result"], data.practice.cases.map((p) =>
      [p.case, `${p.about} Reply ${p.reply}.`, `${p.expected}: ${p.reason}`, p.got, p.kind])));
  const noticed = data.damaged.filter((d) => d.noticed).length;
  $("fold-damaged").replaceChildren(
    el("p", `${data.damaged.length} damaged sets of records, ${noticed} noticed. None gave the answer that nobody has access.`),
    table(["What was damaged", "Noticed", "What the tool said"],
      data.damaged.map((d) => [d.set, d.noticed ? "Yes" : "No", d.said])));
}

const STEPS = [
  { text: "Step 1 of 4. The team says the accounts were not used. Press Next to test it: proven for one person, not provable for the other, still High.", reply: "A" },
  { text: "Step 2 of 4. Now they point to the manager's approval. Press Next to test every large payout of the half year.", reply: "B" },
  { text: "Step 3 of 4. The approval held, so High became Medium. Press Next to test “we closed both accounts”.", reply: "C" },
  { text: "Step 4 of 4. Closed is true, and the rating and the finding stay. Print the page or download the working paper below it.", reply: null },
];
let step = -1;

function mark(id) {
  document.querySelectorAll(".mark").forEach((n) => n.classList.remove("mark"));
  if (id) $(id).classList.add("mark");
}

function endTour() {
  step = -1;
  mark(null);
  $("tour").hidden = true;
}

function showStep() {
  $("tour").hidden = false;
  $("tour-text").textContent = STEPS[step].text;
  $("tour-next").textContent = step === STEPS.length - 1 ? "Finish" : "Next";
}

async function tourNext() {
  const now = STEPS[step];
  if (!now.reply) return endTour();
  document.querySelector(`input[value=${now.reply}]`).checked = true;
  $("tour-next").disabled = true;
  await test();
  $("tour-next").disabled = false;
  if (step < 0) return;
  step += 1;
  mark("decision");
  showStep();
}

$("test").addEventListener("click", test);
$("print").addEventListener("click", () => window.print());
$("tour-start").addEventListener("click", () => { step = 0; mark("replies"); showStep(); });
$("tour-next").addEventListener("click", tourNext);
$("tour-close").addEventListener("click", endTour);
$("reset").addEventListener("click", () => {
  run += 1;
  endTour();
  document.querySelector("input[value=A]").checked = true;
  $("result").hidden = true;
  $("sheet").replaceChildren();
  $("decision").textContent = "";
  $("paper").href = "/api/paper?reply=A";
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  window.scrollTo(0, 0);
});

get("/api/reference").then(reference).catch(() => {
  $("practice-line").textContent = "The practice figures did not load. Reload the page to try again.";
});
