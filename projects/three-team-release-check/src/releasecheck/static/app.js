"use strict";
// Text reaches the page through textContent only.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
};
const VERDICT = { stop: "Stop", release: "Release", "cannot tell": "Cannot tell" };

let rules = {};
let latest = null;

function fail(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

async function ask(url, body) {
  const response = await fetch(url, body ? {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  } : undefined);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "The server did not answer. Please try again.");
  return data;
}

async function check(next) {
  fail("");
  $("check").disabled = true;
  try {
    latest = await ask("/api/check", { rules: next });
    rules = next;
    draw();
    return true;
  } catch (error) {
    fail(error instanceof TypeError ? "The server cannot be reached. Please try again." : error.message);
    return false;
  } finally {
    $("check").disabled = false;
  }
}

function caseBox(shown, title) {
  const line = (term, value, wrong) => [el("dt", { textContent: term }), el("dd", { textContent: value, className: wrong ? "wrong" : "" })];
  return el("div", { className: "case" },
    el("h3", { textContent: `${title} ${shown.case}: ${shown.kind}` }),
    el("dl", {},
      ...line("What came in", shown.input),
      ...line(`Old version answered (right in ${shown.old_passed} of ${shown.runs} runs)`, shown.old, shown.old_passed * 2 < shown.runs),
      ...line(`New version answers (right in ${shown.new_passed} of ${shown.runs} runs)`, shown.new, shown.new_passed * 2 < shown.runs),
      ...line("What the client says is right", shown.client)));
}

function releaseBox(r) {
  const tone = (r.grader || []).filter((g) => !g.used);
  const text = el("div", {},
    el("div", { className: "head" },
      el("span", { className: "verdict", textContent: VERDICT[r.decision] }),
      el("h3", { textContent: `${r.who}: ${r.tool.toLowerCase()}` })),
    el("p", { textContent: r.reason }),
    el("p", { className: "small", textContent: `Score, old to new: ${r.old_score} to ${r.new_score} of 100, on ${r.total} cases.` }),
    ...tone.map((g) => el("p", {
      className: "small",
      textContent: `A second model grades these letters. On ${g.label} it agreed with a person on only ${g.agree} of ${g.total} marks, so that score is not used.`,
    })));
  const box = el("article", { className: `release ${r.decision === "cannot tell" ? "cannot" : r.decision}`, id: `release-${r.key}` }, text);
  if (r.decision === "stop" && r.shown) box.append(caseBox(r.shown, "The case that broke it, case"));
  return box;
}

function drawStuck(stuck) {
  $("stuck").hidden = !stuck;
  if (!stuck) return;
  const more = stuck.more ? `${stuck.more} more like it ${stuck.more === 1 ? "fails" : "fail"} the same way.` : "";
  const writer = stuck.writer === "model" ? "Sentence worded by a model and checked by code."
    : `Sentence written by a fixed rule${stuck.writer === "rule" ? "" : ` (${stuck.writer.replace("rule, ", "")})`}.`;
  $("stuck").replaceChildren(
    el("h2", { textContent: "Where a team is stuck" }),
    el("p", { textContent: stuck.sentence }),
    el("p", { className: "small", textContent: `${more} ${writer}`.trim() }),
    el("details", {}, el("summary", { textContent: `Show case ${stuck.case}` }), caseBox(stuck.shown, "Case")));
}

function fillRule(key) {
  const r = latest.releases.find((x) => x.key === key);
  $("rule-count").value = r.rule.may_break;
  $("rule-never").replaceChildren(
    el("option", { value: "", textContent: "no kind" }),
    ...Object.entries(r.kinds).map(([value, label]) => el("option", { value, textContent: label })));
  $("rule-never").value = r.rule.never || "";
}

function drawRuleForm() {
  const chosen = $("rule-client").value || latest.releases[0].key;
  $("rule-client").replaceChildren(...latest.releases.map((r) => el("option", { value: r.key, textContent: r.who })));
  $("rule-client").value = chosen;
  fillRule(chosen);
}

function drawCount(count) {
  const { check: mine, average } = count;
  $("count-lead").textContent = `Both were tried on ${count.pairs} made-up pairs of old and new versions where we know the truth.`;
  const row = (label, a, b) => el("tr", {}, el("th", { textContent: label, scope: "row" }), el("td", { textContent: a }), el("td", { textContent: b }));
  $("count-table").replaceChildren(
    el("tr", {}, el("th", {}), el("th", { textContent: "This check" }), el("th", { textContent: "Average may fall 2 points" })),
    row("Judged rightly", `${mine.right} of ${count.pairs}`, `${average.right} of ${count.pairs}`),
    row("Real falls let through", `${mine.slipped} of ${mine.falls}`, `${average.slipped} of ${average.falls}`),
    row("Good releases held for nothing", `${mine.held} of ${mine.good}`, `${average.held} of ${average.good}`),
    ...Object.keys(mine.by_truth).map((truth) => row(`Right on: ${truth}`, `${mine.by_truth[truth]} of 8`, `${average.by_truth[truth]} of 8`)));
}

function drawHow() {
  const rows = latest.releases.map((r) => el("tr", {},
    el("th", { textContent: r.who, scope: "row" }),
    el("td", { textContent: `${r.worse} worse, ${r.better} better` }),
    el("td", { textContent: r.p.toFixed(r.p < 0.001 ? 4 : 3) }),
    el("td", { textContent: r.broken.length ? r.broken.join(", ") : "none" })));
  const marks = latest.releases.flatMap((r) => r.grader || []).map((g) => el("li", {
    textContent: `${g.label}: agreed on ${g.agree} of ${g.total}; of ${g.person_failed} letters the person failed, the grader failed ${g.caught}. ${g.used ? "Used." : "Not used."}`,
  }));
  $("how-body").replaceChildren(
    el("p", { textContent: "Each case was run 5 times on each version. A case is broken when its passes fell by more than chance explains (Fisher's exact test, 5 in 100): from 5 of 5 to 1 or 0, or from 4 to 0." }),
    el("p", { textContent: "A case counts as worse or better when it changes between mostly right and mostly wrong. An exact coin-toss test on those changed cases says whether a fall is more than chance. A net loss of more than 5 cases in 100 that the test cannot confirm is answered with cannot tell." }),
    el("p", { textContent: "A release stops when a case of the protected kind breaks, when more cases break than the client allows, or when a fall beyond chance is larger than that number." }),
    el("div", { className: "scroll" }, el("table", {},
      el("tr", {}, ...["Client", "Changed cases", "Chance of this by luck (p)", "Broken cases"].map((t) => el("th", { textContent: t }))), ...rows)),
    el("h3", { textContent: "The letter grader against a made-up person, 40 letters" }),
    el("ul", {}, ...marks));
}

function draw() {
  const stopped = latest.releases.filter((r) => r.decision === "stop").length;
  const unsure = latest.releases.filter((r) => r.decision === "cannot tell").length;
  const changed = Object.keys(rules).length ? " (with your rule)" : "";
  $("summary").textContent = `${stopped} of 3 stopped${unsure ? `, ${unsure} cannot be told` : ""}${changed}`;
  $("releases").replaceChildren(...latest.releases.map(releaseBox));
  drawStuck(latest.stuck);
  drawRuleForm();
  drawCount(latest.count);
  drawHow();
  $("intro").hidden = true;
  $("result").hidden = false;
}

function reset() {
  rules = {};
  latest = null;
  endTour();
  fail("");
  $("rule-client").replaceChildren();
  $("how").open = false;
  $("result").hidden = true;
  $("intro").hidden = false;
  window.scrollTo(0, 0);
}

// The tour: four steps, each one does or shows a real thing, the last one closes it.
const STEPS = [
  { text: "1 of 4. Three teams changed an AI tool. Next presses Check the three releases.", at: () => $("check") },
  { text: "2 of 4. One release is stopped, though its total score went up. The case that broke it is shown with it.", at: () => $("releases").firstElementChild },
  { text: "3 of 4. Each client has its own rule. Change it here, press Apply the rule, and the decision follows.", at: () => $("rule") },
  { text: "4 of 4. The same check on made-up pairs with known answers, next to a plain average rule.", at: () => $("count") },
];
let step = -1;

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
}

function showStep(n) {
  endTour();
  step = n;
  $("tour").hidden = false;
  $("tour-text").textContent = STEPS[n].text;
  $("tour-next").hidden = n === STEPS.length - 1;
  const target = STEPS[n].at();
  if (target) {
    target.classList.add("marked");
    target.scrollIntoView({ block: n === 0 ? "nearest" : "start" });
  }
}

$("tour-start").addEventListener("click", () => showStep(0));
$("tour-close").addEventListener("click", endTour);
$("tour-next").addEventListener("click", async () => {
  const n = step + 1;
  if (step === 0 && !(await check(rules))) return;
  showStep(n);
});
$("check").addEventListener("click", () => { endTour(); check(rules); });
$("reset").addEventListener("click", reset);
$("rule-client").addEventListener("change", (e) => fillRule(e.target.value));
$("rule").addEventListener("submit", async (event) => {
  event.preventDefault();
  const key = $("rule-client").value;
  const next = { ...rules, [key]: { may_break: Number($("rule-count").value), never: $("rule-never").value || null } };
  if (await check(next)) document.getElementById(`release-${key}`).scrollIntoView({ block: "start" });
});

ask("/api/start").then((start) => {
  $("inputs").replaceChildren(...start.clients.map((c) => el("li", {},
    el("b", { textContent: `${c.who}: ` }), `${c.tool.toLowerCase()}. ${c.cases} cases, ${start.runs} runs, old and new.`)));
}).catch(() => fail("The three projects could not be loaded. Please reload the page."));
