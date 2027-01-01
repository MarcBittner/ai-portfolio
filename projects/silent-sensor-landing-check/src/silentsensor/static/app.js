const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const KIND = {
  silent: "sensor silent for good", returns: "sensor silent, then back", frozen: "the same number over and over",
  late: "messages that arrive late", good: "nothing wrong",
};
const LOST = [2, 3, 4];
const TOUR = [
  "Step 1 of 3: leave the choice at 500 ms and press Run the landing. Watch where the height sensor goes silent.",
  "Step 2 of 3: choose Waits 200 ms and press Run the landing. The same landing moves.",
  "Step 3 of 3: choose the build changed after signing and press Run the landing.",
  "That is the tour. The changed file was refused before it could fly.",
];
const TOUR_BUILD = ["500", "200", "changed"];

let worker = null;
let runs = 0;
let previous = null; // counts of the run before, for "before"
let view = null; // what the drawing shows: result, time reached
let frame = 0;
let tourStep = -1;

const seconds = (ms) => (ms / 1000).toFixed(2);
const speed = (mms) => (mms / 1000).toFixed(2);
const metres = (mm) => (mm / 1000).toFixed(1);

function sentence([time, event, , height], value) {
  const words = {
    0: `Coming down at ${(value / 1000).toFixed(1)} m/s.`,
    1: `${metres(height)} m above the pad. Slowing down for the landing.`,
    2: `No height message for ${value} ms. Stopped the descent.`,
    3: `Height messages arrive ${value} ms old. Stopped the descent.`,
    4: "The height number stands still, but the motion sensor says the aircraft moves. Stopped the descent.",
    5: "Half a second of good messages. The height sensor is trusted again. Coming down.",
    6: "The sensor did not come back. Landing slowly on air pressure instead.",
    7: "The legs touch the ground.",
  };
  return `${seconds(time)} s: ${words[event]}`;
}

function el(name, attributes, text) {
  const node = document.createElementNS(NS, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

function aircraft(x, y) {
  const g = el("g", { class: "aircraft", transform: `translate(${x},${y})` });
  g.append(
    el("path", { d: "M-18,-12H-6 M6,-12H18 M-12,-12V-8 M12,-12V-8" }),
    el("rect", { x: -13, y: -8, width: 26, height: 7, rx: 3 }),
    el("rect", { x: -5, y: -1, width: 10, height: 8 }),
  );
  return g;
}

// Moments of one landing: when the sensor fails, when the software notices, and the touchdown.
function moments(result) {
  const list = [];
  if (result.fault_ms >= 0) list.push({ kind: "fault", time: result.fault_ms, label: "sensor goes silent" });
  const noticed = result.log.find((e) => LOST.includes(e[1]) && e[0] >= result.fault_ms);
  if (noticed) list.push({ kind: "safe", time: noticed[0], label: "software notices" });
  const hard = result.touchdown_mm_s > view.hard;
  list.push({
    kind: hard ? "fault" : "down",
    time: result.touchdown_ms,
    label: `${hard ? "hard" : "soft"} landing, ${speed(result.touchdown_mm_s)} m/s`,
  });
  return list;
}

function draw() {
  const svg = $("drawing");
  const width = svg.clientWidth;
  const height = svg.clientHeight;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.replaceChildren();
  const left = 40;
  const right = 22;
  const top = 58;
  const bottom = height - 36;
  const ground = el("line", { class: "grid", x1: left, x2: width - right, y1: bottom, y2: bottom });
  svg.append(ground);
  if (!view) {
    const middle = width / 2;
    if (!$("answer").hidden) {
      svg.append(el("text", { x: middle, y: height / 2, "text-anchor": "middle" }, "Nothing was flown."));
    } else {
      svg.append(aircraft(middle, top));
    }
    svg.append(el("rect", { class: "pad", x: middle - 34, y: bottom, width: 68, height: 6 }));
    return;
  }
  const { result, now } = view;
  const end = Math.ceil((result.touchdown_ms + 400) / 1000) * 1000;
  const x = (ms) => left + (ms / end) * (width - left - right);
  const y = (mm) => bottom - (mm / 19000) * (bottom - top);
  for (let m = 0; m <= 18; m += 3) {
    svg.append(el("line", { class: "grid", x1: left, x2: width - right, y1: y(m * 1000), y2: y(m * 1000) }));
    svg.append(el("text", { x: left - 6, y: y(m * 1000) + 4, "text-anchor": "end" }, `${m} m`));
  }
  const step = end > 8000 ? 2000 : 1000;
  for (let t = 0; t <= end; t += step) {
    svg.append(el("text", { x: x(t), y: bottom + 20, "text-anchor": "middle" }, `${t / 1000} s`));
  }
  svg.append(el("line", { class: "grid", x1: left, x2: width - right, y1: y(view.slowAt), y2: y(view.slowAt), "stroke-dasharray": "2 3" }));
  svg.append(el("text", { x: left + 6, y: y(view.slowAt) - 5 }, `slows from ${metres(view.slowAt)} m`));
  if (result.touchdown_ms <= now) {
    svg.append(el("rect", { class: "pad", x: x(result.touchdown_ms) - 20, y: bottom, width: 40, height: 6 }));
  }

  const seen = result.track.filter(([t]) => t <= now);
  const noticed = moments(result).find((m) => m.kind === "safe");
  const part = (points, extra) =>
    el("polyline", { class: `path ${extra}`, points: points.map(([t, h]) => `${x(t)},${y(h)}`).join(" ") });
  const split = noticed ? noticed.time : Infinity;
  svg.append(part(seen.filter(([t]) => t <= split), ""), part(seen.filter(([t]) => t >= split - 50), "safe"));

  moments(result).forEach((m, i) => {
    if (m.time > now) return;
    const at = x(m.time);
    const line = el("line", { class: `moment ${m.kind}`, x1: at, x2: at, y1: 14 + i * 15, y2: bottom, "data-time": m.time });
    const hit = el("line", { class: "hit", x1: at, x2: at, y1: top - 20, y2: bottom });
    for (const type of ["pointerenter", "click"]) hit.addEventListener(type, () => light(m.time));
    const start = at > width / 2;
    svg.append(line, hit, el("text", { class: m.kind, x: start ? at - 5 : at + 5, y: 12 + i * 15, "text-anchor": start ? "end" : "start" }, m.label));
  });
  const last = seen[seen.length - 1];
  svg.append(aircraft(x(last[0]), y(last[1]) - 7));
}

// Light the log line and the line in the drawing that belong to one moment.
function light(time) {
  const entries = [...document.querySelectorAll("#log button")];
  const at = entries.filter((b) => Number(b.dataset.time) <= time + 5).at(-1);
  entries.forEach((b) => b.classList.toggle("lit", b === at));
  document.querySelectorAll("#drawing .moment").forEach((line) => {
    line.classList.toggle("lit", Math.abs(Number(line.dataset.time) - time) <= 5);
  });
}

function showLog() {
  const { result, now } = view;
  const list = $("log");
  result.log.forEach((entry, i) => {
    if (entry[0] > now || list.children.length > i) return;
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = sentence(entry, result.values[i]);
    button.dataset.time = entry[0];
    if (entry[2] === 2 || entry[2] === 3) button.className = "safe";
    for (const type of ["pointerenter", "focus", "click"]) button.addEventListener(type, () => light(entry[0]));
    item.append(button);
    list.append(item);
  });
}

function reasonFor(result) {
  const { counts, rule } = result;
  const hard = counts.hardFaulted + counts.hardGood;
  if (hard > rule.hard_allowed.value) {
    const first = result.firstHard;
    const where = first.kind === "good" ? "" : ` at ${metres(first.fault_height_mm)} m`;
    return `${hard} of ${counts.total} landings were hard and the rule allows none. The first: ${KIND[first.kind]}${where}, touchdown at ${speed(first.result.touchdown_mm_s)} m/s.`;
  }
  if (counts.broken > rule.broken_allowed.value) {
    const stop = result.firstBroken.result.log.find((e) => e[2] === 2);
    return `The software broke off ${counts.broken} of ${counts.good} good landings and the rule allows ${rule.broken_allowed.value}. The first: nothing was wrong, yet it stopped the descent at ${seconds(stop[0])} s.`;
  }
  return `No hard landing in ${counts.total}, and ${counts.broken} of ${counts.good} good landings broken off.`;
}

function countsLine(counts) {
  const before = (key) => (previous ? ` (run before: ${previous[key]})` : "");
  return `In ${counts.total} simulated landings: hard landings ${counts.hardFaulted} of ${counts.faulted} with a fault${before("hardFaulted")}, and ${counts.hardGood} of ${counts.good} good ones${before("hardGood")}. Good landings broken off: ${counts.broken} of ${counts.good}${before("broken")}.`;
}

function fingerprintLine(result) {
  const short = (text) => `${text.slice(0, 16)}…`;
  const where = result.onServer ? " The signature was checked by the server, because this browser cannot." : "";
  return result.refused
    ? `Fingerprint of this file: ${short(result.fingerprint)} Signed: ${short(result.signed || "none")}${where}`
    : `Fingerprint of the file just run: ${short(result.fingerprint)} It matches the signed list. The build compiles it twice, in two folders, to the same bytes.${where}`;
}

function showAnswer(result) {
  const verdict = $("verdict");
  $("answer").hidden = false;
  $("diff").hidden = !result.changedLine;
  for (const id of ["this-landing", "counts", "rule", "missed"]) $(id).hidden = Boolean(result.refused);
  $("fingerprint").textContent = fingerprintLine(result);
  if (result.refused) {
    verdict.textContent = "Refused: this file is not the one that was signed";
    verdict.className = "not";
    $("reason").textContent = "It did not start and nothing was flown. One line was changed after the list was signed:";
    if (result.changedLine) {
      $("diff").textContent = `${result.changedLine.file}\n- ${result.changedLine.before}\n+ ${result.changedLine.after}`;
    }
    return;
  }
  const { counts, shown, shownCase } = result;
  verdict.textContent = counts.ready ? "Ready for the ground test" : "Not ready";
  verdict.className = counts.ready ? "ready" : "not";
  $("reason").textContent = reasonFor(result);
  const hard = shown.touchdown_mm_s > result.rule.hard_mm_s.value;
  $("this-landing").textContent = `The landing above (${KIND[shownCase.kind]} at ${metres(shownCase.fault_height_mm)} m) touched down at ${speed(shown.touchdown_mm_s)} m/s: ${hard ? "a hard landing" : "a soft landing"}. Faster than ${speed(result.rule.hard_mm_s.value)} m/s is hard.`;
  $("counts").textContent = countsLine(counts);
  $("rule").textContent = `Rule for ready, written down before the first run: no hard landing in ${counts.total}, and at most ${result.rule.broken_allowed.value} of ${counts.good} good landings broken off. Broken off: the descent was stopped although nothing was wrong with the sensor.`;
  $("kinds").replaceChildren(
    ...Object.entries(counts.kinds).map(([kind, row]) => {
      const tr = document.createElement("tr");
      const cells = [KIND[kind], row.total, row.hard, kind === "good" ? "no fault" : row.unnoticed];
      tr.append(...cells.map((text) => Object.assign(document.createElement("td"), { textContent: text })));
      return tr;
    }),
  );
  previous = counts;
}

function clear() {
  cancelAnimationFrame(frame);
  view = null;
  $("log").replaceChildren();
  $("log-empty").hidden = false;
  $("answer").hidden = true;
  $("problem").hidden = true;
  $("missed").open = false;
  $("caption").textContent = "Not flown yet.";
}

function busy(on) {
  $("run").disabled = on;
  $("build").disabled = on;
  $("run").textContent = on ? "Landing…" : "Run the landing";
}

function finish(result) {
  showAnswer(result);
  busy(false);
  if (tourStep >= 0 && tourStep < 3 && result.build === TOUR_BUILD[tourStep]) showTour(tourStep + 1);
}

function play(result) {
  clear();
  if (result.refused) {
    $("log-empty").textContent = "No log: the file did not start.";
    $("caption").textContent = "Refused before the start. The picture stays empty.";
    finish(result);
    draw();
    return;
  }
  $("log-empty").hidden = true;
  view = { result: result.shown, now: 0, hard: result.rule.hard_mm_s.value, slowAt: result.slowAt };
  $("caption").textContent = "Height above the pad at the left, time underneath. Touch a dashed line or a log line.";
  const end = Math.max(result.shown.touchdown_ms, result.shown.log.at(-1)[0]); // the ground flag arrives a moment later
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const started = performance.now();
  $("drawing").scrollIntoView({ block: "nearest", behavior: still ? "auto" : "smooth" });
  const tick = (time) => {
    view.now = still ? end : Math.max(0, Math.min(end, time - started)); // a frame can be stamped before the start
    draw();
    showLog();
    if (view.now < end) frame = requestAnimationFrame(tick);
    else finish(result);
  };
  frame = requestAnimationFrame(tick);
}

function start(event) {
  event.preventDefault();
  clear();
  draw();
  busy(true);
  const id = ++runs;
  const fail = (message) => {
    busy(false);
    $("problem").hidden = false;
    $("problem").textContent = `The landing did not run: ${message}. Press Run the landing to try again.`;
    worker = null;
  };
  if (!worker) {
    worker = new Worker("/static/worker.js", { type: "module" });
  }
  worker.onerror = () => fail("the background part of the page did not start");
  worker.onmessage = ({ data }) => {
    if (data.id !== runs) return; // reset while it ran
    if (data.ok) play(data.result);
    else fail(data.message);
  };
  worker.postMessage({ build: $("build").value, id });
}

function showTour(step) {
  tourStep = step;
  $("tour").hidden = step < 0;
  $("tour-text").textContent = TOUR[step] || "";
}

function reset() {
  runs += 1;
  previous = null;
  clear();
  busy(false);
  $("build").value = "500";
  $("log-empty").textContent = "It appears as the aircraft comes down.";
  showTour(-1);
  draw();
  scrollTo(0, 0);
}

$("controls").addEventListener("submit", start);
$("reset").addEventListener("click", reset);
$("tour-start").addEventListener("click", () => {
  reset();
  showTour(0);
});
$("tour-close").addEventListener("click", () => showTour(-1));
addEventListener("resize", draw);
reset();
