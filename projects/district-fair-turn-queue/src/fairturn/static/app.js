"use strict";
const $ = (id) => document.getElementById(id);
const NAMES = { fair: "A fair turn for each district", one_line: "One line for everybody" };
const STORE = "fairturn-runs";
const done = {}; // setting -> { token, result }

const el = (tag, attributes = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
};
const saved = () => {
  try { return JSON.parse(sessionStorage.getItem(STORE)) || {}; } catch { return {}; }
};
const save = (runs) => sessionStorage.setItem(STORE, JSON.stringify(runs));
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function call(path, body) {
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body) } : {};
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The server could not answer. Try again.");
  return data;
}

function busy(on) {
  $("go").disabled = on;
  $("reset").disabled = on;
  for (const input of document.querySelectorAll("#setting input")) input.disabled = on;
}

async function follow(token, setting) {
  for (;;) {
    const state = await call(`/api/runs/${token}`);
    if (state.status === "done") return state.result;
    if (state.status === "failed") throw new Error("This run did not finish in time. Press the button again.");
    if (state.status === "waiting") {
      $("status").textContent = state.ahead
        ? `Another visitor's rush is running. You are number ${state.ahead} in line.`
        : "Starting your rush.";
    } else {
      $("status").textContent = `Running "${NAMES[setting]}": ${state.received} applications received, ` +
        `${state.confirmed} confirmed. The buttons wait until this run ends.`;
    }
    await pause(1500);
  }
}

async function go(setting, token) {
  busy(true);
  try {
    if (!token) {
      token = (await call("/api/runs", { setting })).run;
      save({ ...saved(), [setting]: token });
    }
    done[setting] = { token, result: await follow(token, setting) };
    await render();
    $("status").textContent = done.fair && done.one_line
      ? "Both answers are below, side by side."
      : "Done. Now choose the other way of waiting and press the button again.";
  } catch (error) {
    $("status").textContent = error.message;
    if (!done[setting]) { const runs = saved(); delete runs[setting]; save(runs); }
  }
  busy(false);
}

const NS = "http://www.w3.org/2000/svg";
const shape = (tag, attributes, text) => {
  const node = document.createElementNS(NS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
};

// Both pictures share one scale, so their heights can be compared.
function chart(result, top, until) {
  const W = 480, H = 240, L = 36, R = 18, T = 30, B = 34;
  const { t, big, others } = result.series;
  const x = (s) => L + (Math.min(s, until) / until) * (W - L - R);
  const y = (v) => H - B - (v / top) * (H - T - B);
  const svg = shape("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Jobs waiting in line over time. ${result.big_name} peaks at ${Math.max(...big)}; no other ` +
      `district goes above ${Math.max(...others.flat())}.` });
  for (const v of [0, top / 2, top]) {
    svg.append(shape("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "var(--line)" }),
      shape("text", { x: L - 5, y: y(v) + 4, "text-anchor": "end" }, String(Math.round(v))));
  }
  for (let s = 0; s <= until; s += 5) {
    svg.append(shape("text", { x: x(s), y: H - B + 15, "text-anchor": "middle" }, `${s} s`));
  }
  svg.append(shape("text", { x: 0, y: 11 }, "confirmations waiting in line"));
  const path = (values) => values.map((v, i) => `${i ? "L" : "M"}${x(t[i]).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  for (const values of others) {
    svg.append(shape("path", { d: path(values), fill: "none", stroke: "var(--other)", "stroke-width": 1.5 }));
  }
  svg.append(shape("path", { d: path(big), fill: "none", stroke: "var(--big)", "stroke-width": 2.5 }));
  const worker = result.third_worker;
  for (const [at, words, anchor, row] of [[worker.working_at, "3rd worker starts", "start", H - 4],
    [worker.stopped_at, "3rd worker stops", "end", H - 4]]) {
    if (!at) continue;
    svg.append(shape("line", { x1: x(at), x2: x(at), y1: T - 8, y2: H - B, stroke: "var(--ink)",
      "stroke-dasharray": "4 3" }),
    shape("text", { x: x(at), y: row, "text-anchor": anchor }, words));
  }
  const cursor = shape("line", { y1: T, y2: H - B, stroke: "var(--soft)", visibility: "hidden" });
  svg.append(cursor);
  svg.addEventListener("pointermove", (event) => {
    const box = svg.getBoundingClientRect();
    const s = (((event.clientX - box.left) / box.width) * W - L) / (W - L - R) * until;
    const i = Math.max(0, Math.min(t.length - 1, Math.round(s / (t[1] - t[0]))));
    cursor.setAttribute("x1", x(t[i]));
    cursor.setAttribute("x2", x(t[i]));
    cursor.setAttribute("visibility", "visible");
    const tip = $("tip");
    tip.textContent = `${t[i]} s: ${result.big_name} ${big[i]} waiting, most in any other district ` +
      `${Math.max(...others.map((v) => v[i]))}`;
    tip.style.left = `${Math.min(event.clientX + 12, innerWidth - 250)}px`;
    tip.style.top = `${event.clientY + 14}px`;
    tip.hidden = false;
  });
  svg.addEventListener("pointerleave", () => { cursor.setAttribute("visibility", "hidden"); $("tip").hidden = true; });
  return svg;
}

function numbers(result) {
  const { t, big, others } = result.series;
  const rows = t.map((s, i) => [s, big[i], Math.max(...others.map((v) => v[i]))]).filter((_, i) => i % 4 === 0);
  const table = el("table", {}, el("tr", {}, el("th", {}, "Second"), el("th", {}, result.big_name),
    el("th", {}, "Most in another")), ...rows.map((row) => el("tr", {}, ...row.map((v) => el("td", {}, String(v))))));
  return el("details", {}, el("summary", {}, "The numbers behind the picture"), el("div", { class: "scroll" }, table));
}

function card(setting, result, top, until) {
  const c = result.counts;
  const facts = [
    `${result.big_name}'s own families: all confirmed ${result.big_total} s after the rush began.`,
    `${c.sent} applications sent, ${c.stored} stored, ${c.confirmed} confirmed: ${c.lost} lost, ${c.double} double. ` +
      `${c.sent_twice} were sent twice on purpose and stored once.`,
    result.busy_sample
      ? `${c.busy_replies} "busy" replies to ${result.big_name}, ${c.busy_replies_other_districts} to the others: ` +
        `HTTP ${result.busy_sample.status}, "${result.busy_sample.message}". The sender waits ` +
        `${result.busy_sample.retry_after} s and sends the same application again.`
      : "No district was over its share at the web door.",
  ];
  facts.push(`Limit written down before the first run: ${result.limit} s for the other districts.`);
  const third = result.third_worker;
  if (third.asked_at) {
    facts.push(`A third worker (a program that sends confirmations) was asked for at ${third.asked_at} s, when a job had waited ` +
      `${third.oldest_wait_then} s; it worked from ${third.working_at} s and stopped at ${third.stopped_at} s.`);
  }
  const legend = el("p", { class: "legend" },
    el("span", {}, el("i", { class: "key" }), `${result.big_name}, the biggest district`),
    el("span", {}, el("i", { class: "key" }), "each of the other 11"));
  const [bigKey, otherKey] = legend.querySelectorAll("i");
  bigKey.style.background = "var(--big)";
  otherKey.style.background = "var(--other)";
  return el("article", { class: "card", "data-setting": setting },
    el("h3", {}, NAMES[setting]),
    el("p", { class: `answer ${result.others_longest_wait <= result.limit ? "no" : "yes"}` }, result.answer),
    chart(result, top, until), legend,
    el("ul", { class: "facts" }, ...facts.map((words) => el("li", {}, words))),
    numbers(result));
}

function waysList(result) {
  const refused = result.ways.filter((way) => way.refused).length;
  const proven = result.ways.filter((way) => way.open_copy_got_through).length;
  const details = $("ways");
  details.querySelector("summary").textContent =
    `${result.ways.length} ways in, ${refused} refused (ways for one district to reach another's pupils)`;
  details.querySelector("ol").replaceChildren(...result.ways.map((way) => el("li", {},
    el("b", {}, way.title), el("br"),
    `With protection: ${way.refused ? "refused" : "GOT THROUGH"}; ${way.protected_words}.`, el("br"),
    `Same try on a copy without it: ${way.open_copy_got_through ? "got through" : "did not get through"}; ` +
      `${way.open_words}.`, el("br"), el("code", {}, way.guard))));
  let note = $("ways-note");
  if (!note) {
    note = el("p", { id: "ways-note" });
    details.querySelector("ol").before(note);
  }
  note.textContent = `All ran during this rush. ${proven} of ${result.ways.length} got through on the copy ` +
    "without protection.";
}

async function audit() {
  const tokens = Object.values(done).map((run) => run.token).join(",");
  const { findings, price } = await call(`/api/audit?runs=${tokens}`);
  $("findings").replaceChildren(...findings.map((item) => el("li", {},
    el("b", {}, item.title), el("br"), `Proof: ${item.proof}`, el("br"), `Repair: ${item.repair}`, el("br"),
    `Estimate: ${item.hours_estimate} hours. AWS bill: ${item.monthly_change}.`, el("br"),
    el("code", {}, item.where))));
  $("bill").replaceChildren(
    `Before: $${price.monthly_base.toFixed(2)} a month. ${price.tasks} AWS Fargate prices for ${price.region}: ` +
    `$${price.vcpu_hour} per vCPU-hour and $${price.gb_hour} per GB-hour, published ${price.published}, read ` +
    `${price.read}: `, el("a", { href: price.source }, "AWS price list"), ".");
  $("save").href = `/api/audit.md?runs=${tokens}`;
}

async function render() {
  const results = Object.values(done).map((run) => run.result);
  const top = Math.max(10, Math.ceil(Math.max(...results.flatMap((r) => r.series.big)) / 10) * 10);
  const until = Math.ceil(Math.max(...results.map((r) => r.series.t.at(-1))) / 5) * 5;
  $("results").replaceChildren(...["fair", "one_line"].filter((s) => done[s])
    .map((s) => card(s, done[s].result, top, until)));
  const { fair, one_line: one } = done;
  $("compare").textContent = fair && one
    ? `${fair.result.big_total > one.result.big_total ? "The price of the fair turn" : "No price this time"}: ` +
      `${fair.result.big_name}'s own families were all confirmed after ${fair.result.big_total} s with a fair turn, ` +
      `${one.result.big_total} s with one line. Every worker takes from every line, so an idle one helps the ` +
      "biggest district."
    : "";
  waysList((fair || one).result);
  await audit();
  $("below").hidden = false;
}

const STEPS = [
  ["go", "Press \"Open places in the biggest district\" and wait about 20 seconds for the answer."],
  ["setting", "Choose \"One line for everybody\" and press the button again. Compare the two answers."],
  ["ways", "Open \"8 ways in, 8 refused\" to see each try to reach another district's pupils."],
  ["save", "Read the audit and press \"Save the audit as a file\". That is the end of the tour."],
];
let step = -1;
function tour(next) {
  document.querySelector(".pointed")?.classList.remove("pointed");
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [id, words] = STEPS[step];
  const target = $(id);
  const hidden = target.closest("[hidden]");
  $("tour-text").textContent = `Step ${step + 1} of ${STEPS.length}. ${words}` +
    (hidden ? " It appears after the first run." : "");
  if (!hidden) {
    target.classList.add("pointed");
    target.scrollIntoView({ block: "center" });
  }
  $("tour-next").hidden = step === STEPS.length - 1;
}

async function reset() {
  const tokens = Object.values(saved());
  await call("/api/reset", { runs: tokens }).catch(() => {});
  sessionStorage.removeItem(STORE);
  location.reload();
}

$("go").addEventListener("click", () => go(document.querySelector("#setting input:checked").value));
$("reset").addEventListener("click", reset);
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-close").addEventListener("click", () => tour(-1));

call("/api/info").then((info) => { $("wait").textContent = info.text_service_seconds; });

// A reload keeps this visitor's own answers.
(async () => {
  for (const [setting, token] of Object.entries(saved())) await go(setting, token);
})();
