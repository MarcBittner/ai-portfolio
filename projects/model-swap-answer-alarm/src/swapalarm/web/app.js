"use strict";

const $ = (id) => document.getElementById(id);
const NAMES = { order: "Order status", returns: "Returns", setup: "Setup help", warranty: "Warranty", billing: "Billing" };
let shown = null;
let previous = null;
let step = 1;

function el(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text !== null && text !== undefined) node.textContent = text;
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
}

const money = (x) => `$${x.toFixed(2)}`;
const shareName = (share) => (share === 1 ? "every answer" : `1 in ${share}`);
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const percent = (part) => (part.scored ? `${Math.round((100 * part.right) / part.scored)}%` : "none");

function headline(r) {
  const who = `${plural(r.customers, "customer")} got a wrong answer that the old model would have got right.`;
  if (r.scorer_changed_at !== null && !r.alarm) return "The scorer changed, not the answers. No alarm about the model.";
  const also = r.also.length ? ` The alarm also went off for ${r.also.join(" and ")}.` : "";
  if (r.alarm) return `${r.alarm.name} answers got worse at ${r.change_clock}. Noticed at ${r.alarm.clock}. ${who}${also}`;
  return `No alarm by 6 AM with ${shareName(r.share)} scored, yet ${r.worse_kind.name.toLowerCase()} answers got worse at ${r.change_clock} (known here because the day is made up). ${who}`;
}

function monitorLine(m) {
  const a = m.after, b = m.before;
  const better = a.hours_up === a.hours && a.seconds <= b.seconds && a.errors <= b.errors && a.cost_per_100 <= b.cost_per_100;
  return `Ordinary monitor from 2 PM, old model in brackets: service up ${a.hours_up} of ${a.hours} hours; ` +
    `response time ${a.seconds} s (${b.seconds} s); errors ${a.errors}% (${b.errors}%); ` +
    `cost per 100 answers ${money(a.cost_per_100)} (${money(b.cost_per_100)}); ` +
    `answers cut off at the length limit yet reported as success: ${a.cut_off} of ${a.requests} (${b.cut_off} of ${b.requests}).` +
    (better ? " Everything else looked better." : "");
}

function rows(r) {
  const body = $("rows");
  body.replaceChildren();
  for (const k of r.kinds) {
    const tr = el("tr");
    tr.append(el("th", k.name, { scope: "row" }));
    for (const part of [k.before, k.after]) {
      const td = el("td", percent(part));
      td.append(el("small", `${part.right} of ${part.scored} scored`));
      tr.append(td);
    }
    const word = el("td", null, { class: "word" });
    if (k.word === "Worse") {
      const button = el("button", "▲ Worse", { type: "button", class: "worse", "aria-label": `${k.name}: worse. Open one wrong answer` });
      button.disabled = !r.example || k.kind !== r.alarm.kind;
      button.addEventListener("click", openTrace);
      word.append(button, el("small", button.disabled ? "no scored example here" : "press to see one"));
    } else {
      word.append(el("span", k.word), el("small", `could still hide ${k.hidden} more wrong in 100`));
    }
    tr.append(word);
    body.append(tr);
  }
}

function counted(count, share) {
  const box = $("counted");
  box.replaceChildren();
  if (!count) {
    box.append(el("p", "The count has not been run yet."));
    return;
  }
  const hours = (x) => (x.hours === null ? "" : `, after ${x.hours} hours in the middle case`);
  const c = count.cusum, s = count.simple;
  box.append(el("p", `With ${shareName(share)} scored. This alarm: on ${c.all.days} days with a drop it noticed ${c.all.noticed}${hours(c.all)}; ` +
    `on ${c.good_days} good days it raised false alarms on ${c.false_alarm_days}.`));
  box.append(el("p", `The usual alert (average score of the last 60 minutes, at least ${plural(count.min_scores, "score")}): ` +
    `noticed ${s.all.noticed}${hours(s.all)}; false alarms on ${s.false_alarm_days} good days.`));
  box.append(el("p", "Both were promised false alarms on at most 1 good day in 30, which is fewer than 2 of 50. A higher figure above broke that promise on days it had not seen."));
  const sizes = [["small", "Small drops (10 or 15 more wrong in 100)"], ["large", "Large drops (25 or 30 in 100)"]];
  for (const [key, label] of sizes) {
    const a = c[key], b = s[key];
    let verdict = "";
    if (b.noticed >= a.noticed && b.hours !== null && b.hours <= a.hours) verdict = " Here the usual alert is as good or sooner.";
    else if (b.hours !== null && b.hours < a.hours) verdict = " The usual alert was sooner on the days it noticed, but noticed fewer.";
    box.append(el("p", `${label}, ${a.days} days: this alarm noticed ${a.noticed}${hours(a)}; the usual alert ${b.noticed}${hours(b)}.` +
      verdict));
  }
  const between = c.all.days - c.small.days - c.large.days;
  if (between) box.append(el("p", `The other ${between} drops were in between; they count in the totals above.`));
  box.append(el("p", `Both were set on 100 other made days to the same promise, then run once on these 100 on ${count.date}.`, { class: "small" }));
}

function openTrace() {
  const r = shown, x = r.example, box = $("trace");
  box.replaceChildren();
  const part = (title, ...nodes) => box.append(el("h3", title), ...nodes);
  box.append(el("h2", `One wrong ${r.alarm.name.toLowerCase()} answer, ${x.clock}`));
  part("Question", el("blockquote", x.question));
  part("Store papers found", el("blockquote", `${x.paper_title}: ${x.paper}`));
  part("Model step", el("p", `${x.model === "new-model" ? "New model" : "Old model"}, ${x.tokens_in} tokens in and ${x.tokens_out} out (a token is a piece of a word), ` +
    `${x.seconds} s, $${x.cost}`));
  part("Answer", el("blockquote", x.answer));
  part("Scorer's verdict", el("p", `${x.verdict}. ${x.why}`));
  part("The old model, same question, same papers", el("blockquote", x.old_answer), el("p", `Scorer: ${x.old_verdict}.`));
  box.append(el("p", "Same question, same papers found, other model: the model step is where it went wrong."));
  part("What was done", el("p", `${r.changed_back_clock}, the person on duty sent ${r.alarm.name.toLowerCase()} questions back to the old model; ` +
    "the other four kinds stay on the new one."), el("pre", r.settings));
  box.append(el("p", "Nothing changes back by itself. In this replay a person does it ten minutes after the alarm.", { class: "small" }));
  box.append(el("a", "Download this trace (OTLP/JSON)", { class: "download", href: `/api/trace/${x.number}.otlp.json`, download: "" }));
  const close = el("button", "Close", { type: "button" });
  close.addEventListener("click", () => { box.hidden = true; });
  box.append(el("br"), close);
  box.hidden = false;
  box.focus({ preventScroll: true });
  box.scrollIntoView({ block: "start" });
  advance("open");
}

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text) node.textContent = text;
  return node;
}

function chart() {
  const r = shown, box = $("chart");
  if (!r) return;
  const width = box.clientWidth, height = 260, left = 8, right = 8, top = 34, bottom = 24;
  const top_value = Math.max(1.25, ...Object.values(r.series).flat().map((p) => p[1] || 0)) * 1.05;
  const x = (h) => left + ((width - left - right) * h) / 24;
  const y = (v) => top + (height - top - bottom) * (1 - v / top_value);
  const root = svg("svg", { width, height, viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": headline(r) });
  root.append(svg("line", { class: "grid", x1: left, x2: width - right, y1: y(0), y2: y(0) }));
  for (const [h, label] of [[0, "6 AM"], [6, "noon"], [12, "6 PM"], [18, "midnight"], [24, "6 AM"]]) {
    root.append(svg("text", { x: x(h), y: height - 6, "text-anchor": h === 0 ? "start" : h === 24 ? "end" : "middle" }, label));
  }
  root.append(svg("line", { class: "limit", x1: left, x2: width - right, y1: y(1), y2: y(1) }));
  root.append(svg("text", { x: left, y: y(1) - 5 }, "alarm line"));
  root.append(svg("line", { class: "mark", x1: x(8), x2: x(8), y1: 16, y2: y(0) }));
  root.append(svg("text", { x: x(8) - 4, y: 12, "text-anchor": "end" }, "2 PM new model"));
  const strong = r.alarm ? r.alarm.kind : r.worse_kind.kind;
  for (const kind of Object.keys(NAMES).sort((a) => (a === strong ? 1 : -1))) {
    let d = "", pen = "M";
    for (const [h, v] of r.series[kind]) {
      if (v === null) { pen = "M"; continue; }
      d += `${pen}${x(h).toFixed(1)} ${y(v).toFixed(1)}`;
      pen = "L";
    }
    const look = kind !== strong ? "line" : r.alarm ? "line strong" : "line missed";
    root.append(svg("path", { class: look, d }));
  }
  const peak = r.series[strong].filter((p) => p[1] !== null && (!r.alarm || p[0] <= r.alarm.t / 3600))
    .reduce((a, b) => (b[1] > a[1] ? b : a), [0, 0]);
  const at = Math.min(Math.max(x(peak[0]), 70), width - 70);
  root.append(svg("text", { class: "name", x: at, y: Math.max(y(peak[1]) - 8, 26), "text-anchor": "middle" },
    r.alarm ? NAMES[strong] : `${NAMES[strong]} (no alarm)`));
  if (r.alarm) {
    const t = x(r.alarm.t / 3600);
    root.append(svg("line", { class: "alarm", x1: t, x2: t, y1: 16, y2: y(0) }));
    root.append(svg("text", { class: "name", x: t + 4, y: 28 }, `▲ alarm ${r.alarm.clock}`));
  }
  const cross = svg("line", { class: "cross", y1: top, y2: y(0), x1: -10, x2: -10 });
  root.append(cross);
  root.addEventListener("pointermove", (event) => {
    const h = Math.min(24, Math.max(0, ((event.offsetX - left) / (width - left - right)) * 24));
    cross.setAttribute("x1", x(h));
    cross.setAttribute("x2", x(h));
    const minutes = (360 + Math.round(h * 60)) % 1440;
    const time = `${((Math.floor(minutes / 60) + 11) % 12) + 1}:${String(minutes % 60).padStart(2, "0")} ${minutes < 720 ? "AM" : "PM"}`;
    const parts = Object.keys(NAMES).map((kind) => {
      const last = r.series[kind].filter((p) => p[0] <= h).pop();
      return `${NAMES[kind]} ${Math.round(100 * ((last && last[1]) || 0))}%`;
    });
    $("tip").textContent = `${time}, share of the way to the alarm: ${parts.join(", ")}`;
  });
  box.replaceChildren(root);
}

function render(r) {
  $("intro").hidden = true;
  $("result").hidden = false;
  $("trace").hidden = true;
  $("headline").textContent = headline(r);
  $("previous").hidden = !previous;
  if (previous) {
    $("previous").textContent = `Before, with ${shareName(previous.share)} scored: ` +
      `${previous.alarm ? `noticed at ${previous.alarm.clock}` : "not noticed"}, ${plural(previous.customers, "customer")}, ` +
      `${money(previous.cost.day)} a day for scoring.`;
  }
  $("monitor").textContent = monitorLine(r.monitor);
  rows(r);
  const scorer = r.scorer_changed_at === null ? "its verdicts held steady" : "its verdicts moved";
  $("scoring").textContent = `Scoring costs ${money(r.cost.day)} a day: ${money(r.cost.answers)} for ${plural(r.scored, "answer")}, ` +
    `${money(r.cost.check)} to check the scorer every hour on 40 stored answers (${scorer}). ` +
    `${plural(r.missing, "score is", "scores are")} missing because the scorer timed out: left out, not counted as right or wrong.`;
  counted(r.count, r.share);
  chart();
}

const STEPS = {
  choose: "set <b>How many answers get scored</b> to <b>1 in 4</b>",
  replay: "press <b>Replay the day</b> again",
  open: "in the table, press <b>▲ Worse</b> to read one wrong answer",
};
let plan = [];

function tour() {
  document.querySelectorAll(".next").forEach((n) => n.classList.remove("next"));
  if (plan[0] === "choose" && $("share").value === "4") {
    plan.shift();
    step += 1;
  }
  const waiting = plan[0];
  $("tour").hidden = step > 4 || !waiting;
  if ($("tour").hidden) return;
  $("tour").innerHTML = `Tour, step ${step} of 4: ${STEPS[waiting]}.`;
  const target = { choose: $("share"), replay: $("go"), open: document.querySelector(".worse") }[waiting];
  if (target) target.classList.add("next");
}

function advance(done) {
  if (plan[0] !== done) return;
  plan.shift();
  step += 1;
  tour();
}

function afterReplay() {
  if (step === 1) {
    plan = shown.alarm ? ["open", "choose", "replay"] : ["choose", "replay", "open"];
    step = 2;
  } else if (plan[0] === "replay") {
    plan.shift();
    step += 1;
    // A replay without an alarm has nothing to open, so the tour ends here.
    if (plan[0] === "open" && !shown.alarm) plan = [];
  }
  tour();
}

async function replay() {
  const button = $("go");
  button.disabled = true;
  $("problem").hidden = true;
  try {
    const response = await fetch(`/api/replay?share=${$("share").value}`);
    if (!response.ok) throw new Error(response.status);
    const result = await response.json();
    if (shown && shown.share !== result.share) previous = shown;
    shown = result;
    render(result);
    afterReplay();
  } catch {
    $("problem").textContent = "The replay did not load. Press Replay the day to try again.";
    $("problem").hidden = false;
  } finally {
    button.disabled = false;
  }
}

$("go").addEventListener("click", replay);
$("share").addEventListener("change", () => { if ($("share").value === "4") advance("choose"); });
$("reset").addEventListener("click", () => {
  shown = previous = null;
  plan = [];
  step = 1;
  $("share").value = "10";
  $("result").hidden = true;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  $("trace").hidden = true;
  $("intro").hidden = false;
  $("tour").hidden = false;
  $("tour").innerHTML = "Tour, step 1 of 4: press <b>Replay the day</b>.";
  document.querySelectorAll(".next").forEach((n) => n.classList.remove("next"));
  window.scrollTo(0, 0);
});
window.addEventListener("resize", chart);
