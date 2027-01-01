"use strict";
const $ = (id) => document.getElementById(id);
const make = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const names = ["alarms", "seen", "ms"];
let info = null;
let asked = false;
let latest = 0;
let step = 0;

const words = {
  alarms: (v) => `${v} a week`,
  seen: (v) => `${v} of 10`,
  ms: (v) => `${Number(v)} ms`,
};

function show() {
  for (const n of names) $(`${n}-out`).textContent = words[n]($(n).value);
}

function set(limits) {
  for (const n of names) if (n in limits) $(n).value = limits[n];
  show();
}

function reset() {
  asked = false;
  latest += 1;
  set(info.first);
  $("result").hidden = true;
  $("error").hidden = true;
  $("empty").hidden = false;
}

async function ask() {
  asked = true;
  const mine = ++latest;
  const query = new URLSearchParams(names.map((n) => [n, $(n).value]));
  let out;
  try {
    const res = await fetch(`/api/answer?${query}`);
    if (!res.ok) throw new Error();
    out = await res.json();
  } catch {
    if (mine !== latest) return;
    $("error").textContent =
      "The server did not answer. Your limits are kept. Press Pick a model to try again.";
    $("error").hidden = false;
    $("result").hidden = true;
    $("empty").hidden = true;
    return;
  }
  if (mine !== latest) return;
  draw(out);
}

function draw(out) {
  $("empty").hidden = true;
  $("error").hidden = true;
  $("result").hidden = false;
  const picked = out.models.find((m) => m.key === out.pick);
  $("verdict").textContent = picked
    ? `Take the ${picked.name.toLowerCase()} model`
    : "No model meets all three limits";
  $("verdict").className = picked ? "ok" : "no";
  $("why").replaceChildren(...out.reason.map((s) => make("p", s)));
  if (out.caution) $("why").append(make("p", out.caution, "caution"));
  drawGives(out);
  drawTable(out);
  drawCard(out);
}

function drawGives(out) {
  $("gives").replaceChildren();
  if (out.pick) return;
  if (!out.gives.length) {
    $("gives").append(make("p",
      "Changing one limit is not enough. At least two of them would have to give."));
    return;
  }
  const now = out.limits;
  const round = (v) => Math.round(v * 100) / 100;
  const text = {
    alarms: (to) => `Allow ${to} false alarms a week instead of ${now.alarms} ` +
      `(${to - now.alarms} more).`,
    seen: (to) => `Accept ${to} of 10 failures warned instead of ${now.seen} ` +
      `(${now.seen - to} fewer).`,
    ms: (to) => `Allow ${to} ms to answer instead of ${now.ms} (${round(to - now.ms)} ms more).`,
  };
  const list = make("ul");
  for (const give of out.gives) {
    const item = make("li", text[give.limit](give.to));
    const button = make("button", "Use this");
    button.type = "button";
    if (give.to > Number($(give.limit).max)) {
      button.disabled = true;
      item.append(" (beyond the slider)");
    }
    button.onclick = () => { set({ [give.limit]: give.to }); ask(); };
    item.append(button);
    list.append(item);
  }
  $("gives").append(make("p", "Any one of these changes is enough:"), list);
}

function drawTable(out) {
  const head = make("tr");
  head.append(make("th", ""));
  for (const m of out.models) {
    const th = make("th", m.name, m.key === out.pick ? "pick" : "");
    th.append(make("small", m.plain));
    head.append(th);
  }
  const rows = [
    ["Failures warned ahead, of 10", "seen",
      (m) => [m.seen.toFixed(1), `${m.seen_lo.toFixed(1)} to ${m.seen_hi.toFixed(1)}`]],
    ["False alarms a week", "alarms",
      (m) => [m.alarms.toFixed(1), `${m.alarms_lo.toFixed(1)} to ${m.alarms_hi.toFixed(1)}`]],
    ["Time to answer, ms", "ms",
      (m) => [m.ms.toFixed(2), `slowest 1 in 20; typical ${m.ms_median.toFixed(2)}`]],
    ["File size", null, (m) => [`${Math.ceil(m.kb)} KB`, ""]],
  ];
  const body = make("tbody");
  for (const [label, limit, cell] of rows) {
    const tr = make("tr");
    tr.append(make("th", label));
    for (const m of out.models) {
      const [value, range] = cell(m);
      const td = make("td", undefined, m.key === out.pick ? "pick" : "");
      td.append(make("b", value), make("small", range));
      if (limit) {
        const miss = m.misses.includes(limit);
        td.append(make("small", miss ? "✗ misses" : "✓ meets", miss ? "no" : "ok"));
      }
      tr.append(td);
    }
    body.append(tr);
  }
  const thead = make("thead");
  thead.append(head);
  $("table").replaceChildren(thead, body);
}

function drawCard(out) {
  const p = info.parts;
  const part = (x) => `${x.pumps} pumps, ${x.days} pump-days, ${x.failures} failures`;
  const lines = [
    "Use: a daily warning for this made-up firm's pumps. Not for any real pump.",
    `Learned from year one: ${part(p.train)}.`,
    `Warning level set on the next 18 weeks, other pumps: ${part(p.threshold)}.`,
    `Tested on the last 34 weeks, pumps never seen before: ${part(p.test)}.`,
    `Each model reads ${info.inputs} figures: today's sensors against the same pump's usual.`,
    "Left out: the repair code. It is written after a failure, so no warning could use it.",
    "The warning level is set to keep your false-alarm limit on the middle part, so the " +
      "test part can come out above it.",
    ...out.models.map((m) =>
      `${m.name}: warns when its score reaches ${m.threshold.toFixed(3)} (scores run 0 to 1).`),
  ];
  $("card").replaceChildren(...lines.map((l) => make("li", l)));
}

const steps = [
  () => { set(info.first); ask().then(() => reveal($("result")));
    return "1 of 4. The firm's first limits. Two models meet them and the gap could be " +
      "luck, so the simpler one is taken."; },
  () => { set(info.tour.changed); ask().then(() => reveal($("result")));
    return "2 of 4. The firm now asks for 9 of 10 failures. The answer changes."; },
  () => { set(info.tour.nobody); ask().then(() => reveal($("result")));
    return "3 of 4. It also wants fewer false alarms. No model can do all of it, and the " +
      "page says what would have to give."; },
  () => { reset(); window.scrollTo(0, 0);
    return "4 of 4. Back to the start. Move any limit and press Pick a model."; },
];

// On a narrow screen the answer is below the sliders, under the tour text.
function reveal(el) {
  if (window.innerWidth >= 900) return;
  el.style.scrollMarginTop = `${$("tour").hidden ? 0 : $("tour").offsetHeight + 8}px`;
  el.scrollIntoView();
}

function tour(to) {
  step = to;
  if (step >= steps.length) { $("tour").hidden = true; return; }
  $("tour").hidden = false;
  $("tour-text").textContent = steps[step]();
  $("tour-next").textContent = step === steps.length - 1 ? "Close the tour" : "Next";
}

async function start() {
  try {
    const res = await fetch("/api/case");
    if (!res.ok) throw new Error();
    info = await res.json();
  } catch {
    $("error").textContent = "The server did not answer. Reload the page to try again.";
    $("error").hidden = false;
    for (const el of document.querySelectorAll("button, input")) el.disabled = true;
    return;
  }
  $("failures").textContent = info.parts.test.failures;
  reset();
  for (const n of names) {
    $(n).oninput = show;
    $(n).onchange = () => { if (asked) ask(); };
  }
  $("form").onsubmit = async (e) => {
    e.preventDefault();
    await ask();
    reveal($("result"));
  };
  $("reset").onclick = () => { $("tour").hidden = true; reset(); window.scrollTo(0, 0); };
  $("tour-start").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(step + 1);
}

start();
