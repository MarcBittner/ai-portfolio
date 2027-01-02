"use strict";

const $ = (id) => document.getElementById(id);
const OFFICES = { us: "United States", uk: "United Kingdom", nl: "Netherlands" };
const NAMES = { form: "the first form", interview: "the interview", license: "the license check",
  references: "references", dates: "sailing dates" };
const OUTCOMES = { ready: "ready", gave_up: "gave up", waiting: "still waiting", silent: "silent" };
const signed = (n) => (n > 0 ? `+${n}` : `${n}`);
let view = null;
let asked = 0;

function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

async function get(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error();
  return r.json();
}

function fail() {
  $("error").textContent = "The count could not be loaded. Press the button again.";
  $("error").hidden = false;
}

function table(id, heads, rows, empty) {
  const t = $(id);
  t.replaceChildren();
  const head = t.insertRow();
  heads.forEach((h) => head.appendChild(node("th", h)));
  rows.forEach((cells) => {
    const tr = t.insertRow();
    cells.forEach((c) => tr.insertCell().textContent = c);
  });
  if (!rows.length) t.insertRow().insertCell().textContent = empty;
}

function drawSteps() {
  $("steps").replaceChildren(...view.steps.map((s) => {
    const li = node("li", undefined, s.key === view.worst.step ? "worst" : "");
    li.append(node("h3", s.label), node("p", `${s.came_in} nurses got this far`, "came"));
    const dl = node("dl");
    [["went on", s.went_on], ["gave up", s.gave_up], ["still waiting", s.waiting], ["silent", s.silent]]
      .forEach(([word, n]) => dl.append(node("dd", String(n)), node("dt", word)));
    li.append(dl);
    if (s.key === view.worst.step) li.append(node("p", "Most are lost here", "mark"));
    return li;
  }));
}

function draw() {
  const ready = view.baseline.ready;
  const changed = view.change !== "none";
  $("headline").textContent = `${view.worst.text}`;
  $("reports-line").textContent = view.reports.worst === view.worst.step
    ? "The three office reports point at the same step."
    : `The three office reports point at ${NAMES[view.reports.worst]} instead.`;
  $("picture-note").textContent = changed
    ? "Last season with this change, counting only what is sure. Each box is the wait for that step."
    : "Last season as it happened. Each box is the wait for that step.";
  drawSteps();
  $("ready-line").textContent = changed
    ? `Ready on sailing day: ${ready}. With this change: ${view.sure} for sure, up to ${view.up_to}.`
    : `Ready on sailing day: ${ready}. Nothing changed.`;
  const by = view.gain_by_office;
  $("office-line").textContent = changed
    ? "More nurses for sure, by office: " + Object.keys(OFFICES).map((o) => `${OFFICES[o]} ${signed(by[o])}`).join(", ") + "."
    : "";
  $("file-line").textContent = changed
    ? `Counted file by file, as the office reports count, this change would show up to ${signed(view.by_file)}. ` +
      `Counted nurse by nurse it brings ${signed(view.sure - ready)} for sure, up to ${signed(view.up_to - ready)}.`
    : "";
  $("price-line").textContent = changed ? `Price: ${view.price.text}` : "";
  $("agree-line").textContent = changed ? `Who must agree: ${view.price.agree}` : "";
  $("copy").disabled = !changed;
  $("copy-note").textContent = changed ? "" : "Choose a change first.";
  $("copy-text").hidden = true;
}

function meetingText() {
  const choice = $("change").selectedOptions[0].textContent;
  return [
    `Step where we lose most nurses: the wait for ${NAMES[view.worst.step]}.`,
    `Number: ${view.worst.lost} of ${view.worst.came_in} gave up there last season.`,
    `Change: ${choice}. Ready on sailing day ${view.baseline.ready}; with it ${view.sure} for sure, up to ${view.up_to}.`,
    `Price: ${view.price.text}`,
    `Who must agree: ${view.price.agree}`,
  ].join("\n");
}

function drawBehind(b) {
  const c = b.count;
  $("left-out-line").textContent = `${b.left_out.length} of ${b.applications} applications are left out of the count: ` +
    `${b.left_out.filter((x) => x.why === "status not known").length} with a status word the table does not know, ` +
    `${b.left_out.filter((x) => x.why === "not a nurse").length} not a nurse.`;
  $("count-line").textContent = `Checked on ${c.applications} made-up applications with the right answer written first. ` +
    `Counted nurse by nurse: ${c.ours.wrong.length} nurses at the wrong step or outcome, ` +
    `${c.ours.wrongly_joined} cases of two people joined into one, ${c.left_for_a_person} pairs left for a person. ` +
    `Three office reports added together: ${c.reports.wrong.length} nurses wrong, ${c.reports.wrongly_joined} joined.`;
  for (const [id, part] of [["t-ours", c.ours], ["t-reports", c.reports]]) {
    table(id, ["Nurse", "Office", "Right answer", "Counted as"],
      part.wrong.map((w) => [w.name, w.office, w.right, w.twice ? `counted twice: ${w.said}` : w.said]), "No faults.");
  }
  const who = (x) => `${x.name}, ${x.office}: ${x.step}, ${OUTCOMES[x.outcome]}`;
  const row = (p) => [who(p.a), who(p.b), p.agree.join(", "), p.differ.join(", ")];
  table("t-waiting", ["One file", "Other file", "Agrees", "Does not agree"], b.waiting.map(row), "None.");
  table("t-joined", ["One file", "Other file", "Agrees", "Does not agree", "Confirmed by"],
    b.joined.map((p) => [...row(p), p.confirmed || "not needed"]), "None.");
  $("same-line").textContent = `If all ${b.waiting.length} pairs that wait were one nurse each, the top line would read: ` +
    `${b.if_all_same.lost} of ${b.if_all_same.came_in} at ${NAMES[b.if_all_same.step]}.`;
  table("t-left", ["Nurse or applicant", "Office", "Why", "Status word"],
    b.left_out.map((x) => [x.name, x.office, x.why, x.words.join(", ")]), "None.");
  table("t-words", ["Office", "Its word", "Means"], b.table.map((w) => [w.office, w.word, w.means]), "None.");
}

async function show(change) {
  const mine = ++asked;
  $("error").hidden = true;
  try {
    const [next, behind] = await Promise.all([get(`api/result?change=${change}`),
      view ? null : get("api/behind")]);
    if (mine !== asked) return;
    if (behind) drawBehind(behind);
    view = next;
    $("change").value = change;
    $("result").hidden = false;
    draw();
  } catch {
    fail();
  }
}

function reset() {
  asked += 1;
  view = null;
  $("result").hidden = true;
  $("error").hidden = true;
  $("change").value = "none";
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  $("tour").hidden = true;
  window.scrollTo(0, 0);
}

const TOUR = [
  { text: "1 of 4. Count last season: the step where nurses give up, and what the office reports say.",
    run: async () => { await show("none"); $("headline").scrollIntoView(); } },
  { text: "2 of 4. The license check now starts on the day of application. Read the number, the price and who must agree.",
    run: async () => { await show("early_check"); $("change").scrollIntoView({ block: "center" }); } },
  { text: "3 of 4. Free weeks asked first: large when counted file by file, small when counted nurse by nurse.",
    run: async () => { await show("weeks_first"); $("ready-line").scrollIntoView({ block: "center" }); } },
  { text: "4 of 4. Some nurses applied in two countries. Here is what agrees between their files.",
    run: async () => { $("d-pairs").open = true; $("d-pairs").scrollIntoView(); } },
];
let at = 0;

async function tour(step) {
  at = step;
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[at].text;
  $("tour-next").textContent = at === TOUR.length - 1 ? "Close the tour" : "Next";
  $("tour-next").disabled = true;
  await TOUR[at].run();
  $("tour-next").disabled = false;
}

$("find").addEventListener("click", async () => {
  await show($("change").value);
  if (view) $("headline").scrollIntoView({ behavior: "smooth" });
});
$("change").addEventListener("change", (e) => show(e.target.value));
$("reset").addEventListener("click", reset);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => {
  if (at === TOUR.length - 1) $("tour").hidden = true;
  else tour(at + 1);
});
$("tour-close").addEventListener("click", () => { $("tour").hidden = true; });
$("copy").addEventListener("click", async () => {
  const text = meetingText();
  $("copy-text").textContent = text;
  $("copy-text").hidden = false;
  try {
    await navigator.clipboard.writeText(text);
    $("copy-note").textContent = "Copied: five lines.";
  } catch {
    $("copy-note").textContent = "This browser did not allow copying. Select the five lines below and copy them.";
  }
});
