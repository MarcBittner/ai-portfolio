"use strict";
const $ = (id) => document.getElementById(id);
const WORDS = { PAY: "pay it", PAPERS: "ask for the missing papers", LATE: "reported too late",
  DESK: "send to the dangerous goods desk", HANDLER: "a person decides", ASK: "ask the customer first" };
const LABEL = { release: "RELEASE", stop: "STOP", "cannot tell": "CANNOT TELL", "grader not trusted": "READ FIRST" };
const CLASS = { release: "release", stop: "stop", "cannot tell": "cannot", "grader not trusted": "grader" };
let rules = {};
let report = null;
let chosen = null; // which broken case is open: {client, number}
let asked = 0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== ""));
  return node;
}

const answer = (text) => (WORDS[text] ? `${text} (${WORDS[text]})` : text);

async function call(url, body) {
  const response = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  if (!response.ok) throw new Error();
  return response.json();
}

function fail() {
  $("error").textContent = "The check did not answer. Press the button again.";
  $("error").hidden = false;
}

async function start() {
  try {
    const data = await call("/api/start");
    $("inputs").replaceChildren(...data.releases.map((r) =>
      el("li", {}, el("b", {}, r.team), el("span", {}, `for ${r.who}: old and new version on ${r.cases} cases`))));
  } catch { fail(); }
}

async function run() {
  const mine = ++asked;
  $("check").disabled = true;
  $("error").hidden = true;
  try {
    const data = await call("/api/check", { rules });
    if (mine !== asked) return;
    report = data;
    render();
  } catch { fail(); } finally { if (mine === asked) $("check").disabled = false; }
}

function openCase() {
  const release = report.releases.find((r) => chosen && r.client === chosen.client && r.decision === "stop")
    || report.releases.find((r) => r.decision === "stop");
  if (!release) return { release: null, item: null };
  const item = release.broke.find((b) => chosen && chosen.client === release.client && b.number === chosen.number)
    || release.open_case;
  return { release, item };
}

function ruleControls(release) {
  const own = release.rule;
  const number = el("input", { type: "number", min: "0", max: "100", value: String(own.may_break), id: `may-${release.client}` });
  const kinds = el("select", { id: `never-${release.client}` }, el("option", { value: "" }, "no kind"),
    ...own.kinds.map((k) => el("option", { value: k }, k)));
  kinds.value = own.never;
  const change = () => {
    const value = Math.min(100, Math.max(0, Math.round(Number(number.value) || 0)));
    rules[release.client] = { may_break: value, never: kinds.value };
    chosen = { client: release.client, number: null }; // if this now stops, open its case
    run();
  };
  number.addEventListener("change", change);
  kinds.addEventListener("change", change);
  return el("div", { class: "rule" }, el("b", {}, "This client's rule:"),
    el("label", {}, "cases that may break ", number), el("label", {}, "never break ", kinds));
}

function line(release) {
  const other = release.average_rule !== (release.decision === "stop" ? "stop" : "release");
  return el("div", { class: `box ${CLASS[release.decision]}`, id: `line-${release.client}` },
    el("h2", {}, el("span", { class: "verdict" }, LABEL[release.decision]), `${release.team}, ${release.who}`),
    el("p", { class: "reason" }, release.reason),
    el("p", { class: "note" }, release.total_note),
    other ? el("p", { class: "note warn" }, `A rule on the average alone would ${release.average_rule} it.`) : null,
    ...release.notes.map((n) => el("p", { class: "note warn" }, n)),
    release.decision === "stop" ? el("button", { onclick: () => {
      chosen = { client: release.client, number: null };
      render();
      $("opencase").scrollIntoView({ behavior: "smooth", block: "nearest" });
    } }, "Show the broken case") : null,
    ruleControls(release));
}

function casePanel() {
  const { release, item } = openCase();
  if (!item) return el("div", { class: "box" }, el("p", {}, "Nothing is stopped under these rules, so no broken case is open."));
  const runs = (n) => `right in ${n} of ${item.runs} runs`;
  const picks = release.broke.length > 1 ? el("div", { class: "picks" }, "Broken cases: ", ...release.broke.map((b) =>
    el("button", { "aria-pressed": String(b.number === item.number), onclick: () => { chosen = { client: release.client, number: b.number }; render(); } }, String(b.number)))) : null;
  return el("div", { class: "box stop", id: "opencase" },
    el("h2", {}, `${release.team}: case ${item.number}, ${item.kind}`),
    el("dl", {},
      el("dt", {}, "What came in"), el("dd", {}, item.input),
      el("dt", {}, `The running version answered (${runs(item.old_passes)})`), el("dd", { class: "good" }, answer(item.old_answer)),
      el("dt", {}, `The new version answers (${runs(item.new_passes)})`), el("dd", { class: "bad" }, answer(item.new_answer)),
      el("dt", {}, "The client says right is"), el("dd", {}, answer(item.right))),
    picks);
}

const list = (names) => names.join(" and ").toLowerCase();

function stuckBox(s) {
  if (!s) return el("div", {});
  const more = s.same_kind.length ? ` Case${s.same_kind.length > 1 ? "s" : ""} ${s.same_kind.join(" and ")}, the same kind, fail with it.` : "";
  return el("div", { class: "box stuck" },
    el("h2", {}, `Sit down with the ${s.team.toLowerCase()} team on case ${s.case} (${s.kind}).`),
    el("p", {}, `It failed in each of the last ${s.runs} versions, while the changes touched ${s.changes.map((c) => list(c.sections)).join(", then ")}.${more}`),
    el("details", {}, el("summary", {}, `Read case ${s.case}`),
      el("p", {}, s.input), el("p", {}, `Right is ${answer(s.right)}. The four versions answered ${s.answers.join(", ")}.`)));
}

function countBox(c) {
  const row = (name, a, b) => el("tr", {}, el("td", {}, name), el("td", { class: "n" }, a), el("td", { class: "n" }, b));
  const k = c.check, v = c.average_rule;
  return el("div", { class: "box" },
    el("h2", {}, `Can you trust the check? Tried on ${c.pairs} made-up version pairs with known truth`),
    el("p", { class: "note" }, `The other rule: the average may not fall by more than 2 points. It can only say release or stop, so ${c.pairs - c.release_or_stop} pairs need an answer it cannot give.`),
    el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, el("th", {}, ""), el("th", { class: "n" }, "This check"), el("th", { class: "n" }, "Average rule"))),
      el("tbody", {},
        row(`Judged rightly, of ${c.pairs}`, `${k.right}`, `${v.right}`),
        row(`Judged rightly, of the ${c.release_or_stop} that need only release or stop`, `${k.right_of_release_or_stop}`, `${v.right_of_release_or_stop}`),
        row(`Real falls let through, of ${c.falls}`, `${k.falls_slipped}`, `${v.falls_slipped}`),
        row(`Unchanged versions held for nothing, of ${c.good}`, `${k.good_held}`, `${v.good_held}`)))));
}

function howBody() {
  const out = [el("p", {}, "Every case is run five times on each version. A case counts as broken only when its passes fell by more than chance would explain (Fisher's exact test, one sided, below 0.05). Whether a whole group fell is asked of the cases that changed side (exact binomial test). The logs are written by Inspect, an open evaluation library.")];
  for (const r of report.releases) {
    out.push(el("h2", {}, r.team));
    if (r.grader) out.push(el("p", {}, Object.entries(r.grader).map(([mark, g]) =>
      `Grader model, ${mark}: agreed with the person on ${g.agree} of ${g.of}, ${g.trusted ? "used" : "not used"}.`).join(" ")));
    if (!r.kinds_changed.length) { out.push(el("p", {}, "No case changed side.")); continue; }
    out.push(el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["Kind of case", "Cases", "Got worse", "Got better", "p"].map((h) => el("th", {}, h)))),
      el("tbody", {}, ...r.kinds_changed.map((k) => el("tr", {}, el("td", {}, k.kind), el("td", {}, String(k.cases)),
        el("td", {}, String(k.worse)), el("td", {}, String(k.better)), el("td", {}, k.p < 0.001 ? "below 0.001" : String(k.p))))))));
  }
  return out;
}

function render() {
  $("result").hidden = false;
  $("lines").replaceChildren(...report.releases.map(line));
  $("case").replaceChildren(casePanel());
  $("stuck").replaceChildren(stuckBox(report.stuck));
  $("count").replaceChildren(countBox(report.count));
  $("howbody").replaceChildren(...howBody());
}

/* The tour: four steps, the last one closes it. */
const STEPS = [
  { text: "Step 1 of 4. Check all three releases.", button: "Check", show: "lines", act: run },
  { text: "Step 2 of 4. The claims total rose, yet it is stopped. Read the broken case.", button: "Show the case", show: "case", act: () => {} },
  { text: "Step 3 of 4. Change one client's rule: let the spare parts finder break only 1 case.", button: "Set it to 1", show: "line-parts",
    act: () => { rules.parts = { may_break: 1, never: "safety part" }; chosen = { client: "parts", number: null }; return run(); } },
  { text: "Step 4 of 4. See how often the check is right, next to the average rule.", button: "Show and close", show: "count", act: () => {} },
];
let step = -1;

function guide(at) {
  step = at;
  $("guide").hidden = at < 0;
  if (at < 0) return;
  $("guidetext").textContent = STEPS[at].text;
  $("next").textContent = STEPS[at].button;
}

async function advance() {
  const current = STEPS[step];
  const at = step;
  $("next").disabled = true;
  if (!report && at > 0) await run();
  await current.act();
  $("next").disabled = false;
  const target = $(current.show);
  if (target) {
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    target.classList.add("flash");
    setTimeout(() => target.classList.remove("flash"), 1800);
  }
  guide(at + 1 < STEPS.length ? at + 1 : -1);
}

$("check").addEventListener("click", run);
$("tour").addEventListener("click", () => guide(0));
$("next").addEventListener("click", advance);
$("reset").addEventListener("click", () => {
  asked += 1;
  rules = {};
  report = null;
  chosen = null;
  $("check").disabled = false;
  $("result").hidden = true;
  $("error").hidden = true;
  $("how").open = false;
  guide(-1);
  window.scrollTo(0, 0);
});
start();
