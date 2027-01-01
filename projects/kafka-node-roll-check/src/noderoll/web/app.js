const $ = (id) => document.getElementById(id);
const LEVERS = {
  add_pdb: ["Add a disruption budget", "maxUnavailable: 1 over all broker pods."],
  no_force: ["Remove the force flag", "EKS then stops the update at its limit and does not kill the broker."],
  wait_isr: ["Wait for in-sync replicas", "A script keeps the disruption budget closed. It lets one broker go each time Kafka reports no lagging copy."],
  serial: ["Roll one node group at a time", "One apply per group. The EKS limit of 15 minutes then starts after the wait, not during it."],
  one_node: ["Take one node at a time in each group", "Sets max_unavailable to 1."],
  fix_topics: ["Repair fragile topics first", "Adds a copy, or lowers min.insync.replicas, until each partition can lose a broker."],
};
const OWN = ["plan", "cluster", "topics", "rates"];
const SOURCE = {plan: "Terraform plan", cluster: "Kubernetes objects", topics: "Topics", rates: "Write rates",
  stop_s: "Seconds to stop", start_s: "Seconds to Ready", catchup_mbps: "MB/s one broker can store", load_pct: "Load",
  delivery_timeout_s: "delivery.timeout.ms", slo_pct: "Write availability goal", budget_used_pct: "Error budget spent"};
const DEFAULTS = {load_pct: 100, stop_s: 45, start_s: 105, catchup_mbps: 125, delivery_timeout_s: 120, slo_pct: 99.9, budget_used_pct: 0};
const fresh = () => ({sample: "ami", levers: [], params: {...DEFAULTS}, own: null});

let state = fresh();
let result = null;
let event = 0;
let turn = 0;

function el(tag, attrs = {}, ...children) {
  const svg = ["svg", "rect", "line", "text", "path", "g", "defs", "pattern"].includes(tag);
  const e = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...children.filter((c) => c != null));
  return e;
}

const num = (n) => n.toLocaleString("en-US");
function span(s) {
  if (s == null) return "no end";
  s = Math.round(s);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  if (h) return m ? `${h} h ${m} min` : `${h} h`;
  return m ? (r ? `${m} min ${r} s` : `${m} min`) : `${r} s`;
}

async function post(path, extra = {}) {
  const source = state.sample === "own" ? {own: state.own} : {sample: state.sample};
  let r;
  try {
    r = await fetch(path, {method: "POST", headers: {"content-type": "application/json"},
      body: JSON.stringify({...source, levers: state.levers, params: state.params, ...extra})});
  } catch {
    throw [{source: "server", message: "No answer from the server. Check your connection and try again."}];
  }
  let body = null;
  try { body = await r.json(); } catch { /* handled below */ }
  if (!r.ok) throw body?.errors ?? [{source: "server", message: `The server could not answer (${r.status}). Try again.`}];
  return body;
}

function save() {
  try { sessionStorage.setItem("roll", JSON.stringify(state)); } catch { sessionStorage.removeItem("roll"); }
}
function restore() {
  try {
    const s = JSON.parse(sessionStorage.getItem("roll"));
    if (s?.params && Array.isArray(s.levers) && (s.sample !== "own" || s.own)) state = {...fresh(), ...s};
  } catch { /* a broken entry means a fresh start */ }
}

function errorList(errors) {
  return errors.map((e) => {
    const field = $("params").elements[e.source];
    return el("p", {class: "error"}, el("b", {}, `${SOURCE[e.source] ?? "This request"}: `),
      field ? `Enter a number from ${field.min} to ${num(Number(field.max))}.` : e.message);
  });
}

async function run() {
  const mine = ++turn;
  save();
  syncForm();
  $("verdict").classList.add("busy");
  $("files").replaceChildren();
  $("getfiles").disabled = true;
  try {
    const r = await post("/api/check");
    if (mine !== turn) return true;
    result = r;
    event = r.focus;
    draw();
    return true;
  } catch (errors) {
    if (mine !== turn) return true;
    if (!Array.isArray(errors)) throw errors;
    $("verdict").className = "card verdict hold";
    $("verdict").replaceChildren(el("h2", {}, "This cannot be checked yet"), ...errorList(errors),
      el("button", {type: "button", onclick: run}, "Try again"));
    $("rollcard").hidden = true;
    return errors;
  }
}

function syncForm() {
  $("sample").querySelector("[value=own]").hidden = !state.own;
  $("sample").value = state.sample;
  for (const i of $("params").elements) if (document.activeElement !== i && i.name) i.value = state.params[i.name];
  $("loadout").textContent = `${state.params.load_pct}%`;
}

function setLever(name, on) {
  state.levers = state.levers.filter((l) => l !== name).concat(on ? [name] : []);
  $("fixnote").textContent = "";
  return run();
}

function draw() {
  drawVerdict();
  drawLevers();
  drawTopics();
  $("rollcard").hidden = !result.events.length;
  if (result.events.length) {
    const o = result.orders;
    $("ordernote").textContent = `EKS picks the next node at random. ${o.all ? `All ${num(o.tried)}` : `${num(o.tried)} random`} orders were played` +
      (o.tried > 1 ? `: ${o.go} go, ${o.cost} go at a cost, ${o.hold} hold. This is the worst.` : ".");
    drawChart();
    drawEvent();
  }
  const ready = result.verdict !== "hold" && result.events.length > 0;
  $("getfiles").disabled = !ready;
  $("getfiles").classList.toggle("main", ready);
  $("filesnote").textContent = ready
    ? "A GitHub Actions workflow for this roll, with the scripts it needs for the safeguards you chose."
    : result.events.length ? "You get them once the roll is cleared. Until then the check says HOLD." : "No broker moves, so no files are needed.";
}

const WORD = {go: "GO", cost: "GO, AT A COST", hold: "HOLD"};
function drawVerdict() {
  const r = result, box = $("verdict");
  box.className = `card verdict ${r.verdict}`;
  const groups = r.groups.length
    ? `${r.groups.length} node ${r.groups.length === 1 ? "group" : "groups"}, ${r.brokers.filter((b) => r.groups.some((g) => g.name === b.group)).length} brokers. ` +
      `${r.groups[0].name}${r.groups.length > 1 ? " and the others" : ""}: ${r.groups[0].change}.`
    : "";
  const list = r.reasons.map((x) => el("li", {}, el("span", {}, x.text), x.fix
    ? el("button", {type: "button", onclick: () => setLever(x.fix, true)}, LEVERS[x.fix][0]) : null));
  box.replaceChildren(
    el("div", {}, el("span", {class: "badge"}, WORD[r.verdict]), el("span", {class: "change"}, groups)),
    el("h2", {}, r.headline),
    r.events.length ? el("button", {type: "button", class: "main", onclick: showFocus},
      r.verdict === "go" ? "Step through the roll" : "Show the moment it goes wrong") : "",
    el("ul", {class: "reasons"}, ...list),
    ...[...r.warnings, ...r.notes].map((n) => el("p", {class: "quiet"}, `Note: ${n}`)),
  );
}

function showFocus() {
  event = result.focus;
  drawChart();
  drawEvent();
  const smooth = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("rollcard").scrollIntoView({behavior: smooth ? "smooth" : "auto", block: "start"});
  $("next").focus({preventScroll: true});
}

function drawLevers() {
  const names = result.levers.concat(state.levers.filter((l) => !result.levers.includes(l)));
  const focused = document.activeElement?.dataset?.lever;
  $("levers").replaceChildren(...names.map((n) => el("label", {class: "lever"},
    el("input", {type: "checkbox", "data-lever": n, checked: state.levers.includes(n), onchange: (e) => setLever(n, e.target.checked)}),
    el("span", {}, el("b", {}, LEVERS[n][0]), el("small", {}, LEVERS[n][1])))));
  if (focused) $("levers").querySelector(`[data-lever=${focused}]`)?.focus();
  $("fix").disabled = !names.length;
}

function drawTopics() {
  const head = el("tr", {}, ...["Topic", "Partitions", "Copies", "Min in sync", "MB/s", "Refusing", "Longest refusal"]
    .map((h, i) => el("th", {class: i ? "n" : null}, h)));
  const rows = result.topics.map((t) => el("tr", {class: t.hit ? "hit" : null}, el("td", {}, t.topic),
    ...[num(t.partitions), t.copies, t.min_isr, num(t.mbps), t.hit ? num(t.hit) : "0", t.hit ? span(t.longest_s) : "none"]
      .map((v) => el("td", {class: "n"}, String(v)))));
  $("topics").replaceChildren(el("thead", {}, head), el("tbody", {}, ...rows));
}

function ticks(end, room) {
  const step = [10, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 43200, 86400].find((s) => end / s <= room) ?? end / room;
  const out = [];
  for (let t = 0; t <= end; t += step) out.push(t);
  return out;
}
const tickLabel = (t) => (t < 60 && t > 0 ? `${t} s` : t >= 7200 && t % 3600 === 0 ? `${t / 3600} h` : `${Math.round(t / 6) / 10} min`);

function drawChart() {
  const r = result, box = $("chart");
  const W = Math.max(280, box.clientWidth), phone = W < 620;
  const L = phone ? 78 : 200, R = 12, row = phone ? 24 : 27, top = 22;
  const end = r.end_s, x = (t) => L + (Math.min(t, end) / end) * (W - L - R);
  const zones = r.brokers.length > 1 && r.brokers.length <= 15;
  const strip = top + r.brokers.length * row + 14;
  const H = strip + 92;
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Each broker over time: in sync, behind or down. The events below say the same in words."});
  svg.append(el("defs", {}, (() => {
    const p = el("pattern", {id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"});
    p.append(el("rect", {width: 8, height: 8, fill: "#f9d792"}), el("rect", {width: 5, height: 8, fill: "#f0a81c"}));
    return p;
  })()));
  for (const t of ticks(end, phone ? 4 : 10)) {
    svg.append(el("line", {x1: x(t), x2: x(t), y1: top, y2: H - 4, stroke: "#e6e9ea"}),
      el("text", {x: x(t), y: 13, class: "soft", "text-anchor": t === 0 ? "start" : x(t) > W - 40 ? "end" : "middle"}, tickLabel(t)));
  }
  const hint = (e, text) => {
    e.addEventListener("pointermove", (p) => tip(p, text));
    e.addEventListener("pointerleave", () => { $("tip").hidden = true; });
    return e;
  };
  r.brokers.forEach((b, i) => {
    const y = top + i * row;
    if (zones && i && r.brokers[i - 1].zone !== b.zone) svg.append(el("line", {x1: 0, x2: W, y1: y, y2: y, stroke: "#dfe3e5"}));
    svg.append(el("text", {x: 0, y: y + row / 2 + 4}, phone ? `Broker ${b.id}` : `Broker ${b.id}  ${b.zone}`));
    for (const s of b.segments) {
      const w = Math.max(1, x(s.to) - x(s.from) - 1.5), thin = s.state === "sync";
      const name = {sync: "in sync", behind: "Ready, copies behind", down: "down"}[s.state];
      svg.append(hint(el("rect", {x: x(s.from), y: thin ? y + row / 2 - 2.5 : y + 4, width: w, height: thin ? 5 : row - 8, rx: thin ? 2 : 3,
        fill: {sync: "#9fb8bf", behind: "url(#hatch)", down: "#c9302f"}[s.state]}), `Broker ${b.id} ${name} for ${span(s.to - s.from)}`));
      const label = {behind: "behind", down: "down"}[s.state];
      if (label && w > label.length * 7 + 12) svg.append(el("text", {x: x(s.from) + 6, y: y + row / 2 + 4, class: s.state === "down" ? "on" : "onb", "pointer-events": "none"}, label));
    }
  });
  const total = r.brokers.length, most = Math.max(...r.spans.map((s) => s.refused), 1);
  strips(svg, x, strip, phone ? ["Pods Ready"] : ["Kubernetes: pods Ready"], r.spans, (s) => s.ready / total, "#5b7f8a", `${total}`, hint,
    (s) => `${s.ready} of ${total} pods Ready`);
  strips(svg, x, strip + 44, phone ? ["Refusing"] : ["Kafka: partitions refusing"], r.spans, (s) => s.refused / most, "#c9302f",
    `${most === 1 && !r.refused_partitions ? 0 : num(most)}`, hint, (s) => `${num(s.refused)} of ${num(r.partitions)} partitions refuse writes`);
  const at = r.events[event]?.t ?? 0;
  svg.append(el("line", {x1: x(at), x2: x(at), y1: top - 4, y2: H - 4, stroke: "#191919", "stroke-width": 2, id: "playhead"}));
  box.replaceChildren(svg);
}

function strips(svg, x, y, [name], spans, share, color, max, hint, text) {
  const h = 30, runs = [];
  for (const s of spans) {
    const last = runs.at(-1);
    if (last && share(last) === share(s)) last.to = s.to;
    else runs.push({...s});
  }
  svg.append(el("text", {x: 0, y: y + h - 9}, name),
    name.length > 12 ? el("text", {x: x(0) - 5, y: y + 10, class: "soft", "text-anchor": "end"}, max) : "",
    el("line", {x1: x(0), x2: x(Infinity), y1: y + h, y2: y + h, stroke: "#b9c2c5"}));
  for (const s of runs) {
    const v = share(s) * h;
    if (!v) continue;
    svg.append(hint(el("rect", {x: x(s.from), y: y + h - v, width: Math.max(0.5, x(s.to) - x(s.from)), height: v, fill: color, opacity: 0.85}), text(s)));
  }
}

function tip(p, text) {
  const t = $("tip");
  t.textContent = text;
  t.hidden = false;
  t.style.left = `${Math.min(p.clientX + 12, innerWidth - t.offsetWidth - 8)}px`;
  t.style.top = `${p.clientY + 16}px`;
}

function drawEvent() {
  const e = result.events[event];
  $("prev").disabled = event === 0;
  $("next").disabled = event === result.events.length - 1;
  $("count").textContent = `Event ${event + 1} of ${result.events.length}`;
  $("eventtext").replaceChildren(el("time", {}, e.clock), e.text);
  $("k8sview").replaceChildren(el("small", {}, "What Kubernetes sees"), el("b", {}, `${e.ready} of ${e.total} pods Ready`),
    el("small", {}, e.total - e.ready <= 1 ? "Within a budget of one missing pod" : "More than one pod missing"));
  const bad = e.refused > 0;
  $("kafkaview").className = `view ${bad ? "bad" : ""}`;
  $("kafkaview").replaceChildren(el("small", {}, "What Kafka does"),
    el("b", {}, bad ? `${num(e.refused)} of ${num(result.partitions)} partitions refuse writes` : "All partitions take writes"),
    el("small", {}, e.offline ? `${num(e.offline)} of them have no leader, so reads fail too` : bad ? "Producers with acks=all get NOT_ENOUGH_REPLICAS" : "Enough in-sync replicas everywhere"));
}

function step(by) {
  event = Math.max(0, Math.min(result.events.length - 1, event + by));
  drawChart();
  drawEvent();
}

async function findFix() {
  const note = $("fixnote"), mine = turn;
  $("fix").disabled = true;
  note.textContent = "Trying the combinations, shortest first…";
  try {
    const r = await post("/api/fix", {levers: []});
    if (mine !== turn) { note.textContent = ""; return; }
    if (!r.levers) note.textContent = "No combination of these safeguards clears the roll. Change the plan or your numbers.";
    else {
      state.levers = r.levers;
      await run();
      note.textContent = r.levers.length
        ? `${r.levers.length} ${r.levers.length === 1 ? "safeguard is" : "safeguards are"} enough${r.verdict === "cost" ? ", at a cost" : ""}: ${r.levers.map((l) => LEVERS[l][0].toLowerCase()).join(", ")}.`
        : "No safeguard is needed.";
    }
  } catch (errors) {
    if (!Array.isArray(errors)) throw errors;
    note.textContent = errors[0].message;
  } finally {
    $("fix").disabled = false;
  }
}

function download(name, text) {
  const url = URL.createObjectURL(new Blob([text], {type: "text/plain"}));
  const a = el("a", {href: url, download: name.split("/").pop()});
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copy(text, button) {
  try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Select and copy by hand"; }
  setTimeout(() => { button.textContent = "Copy"; }, 1800);
}

async function getFiles() {
  const mine = turn;
  $("getfiles").disabled = true;
  try {
    const {files} = await post("/api/files");
    if (mine !== turn) return;
    $("files").replaceChildren(...Object.entries(files).map(([name, text]) => el("div", {class: "file"},
      el("header", {}, el("code", {}, name), el("button", {type: "button", onclick: (e) => copy(text, e.currentTarget)}, "Copy"),
        el("button", {type: "button", onclick: () => download(name, text)}, "Save")),
      el("pre", {tabindex: 0}, text))));
  } catch (errors) {
    if (!Array.isArray(errors)) throw errors;
    $("files").replaceChildren(...errorList(errors));
  } finally {
    if (mine === turn) $("getfiles").disabled = false;
  }
}

async function runOwn() {
  state.own = Object.fromEntries(OWN.map((n) => [n, $(`own-${n}`).value]));
  state.sample = "own";
  state.levers = [];
  $("fixnote").textContent = "";
  $("ownrun").disabled = true;
  const done = await run();
  $("ownrun").disabled = false;
  $("ownerrors").replaceChildren(...(done === true ? [] : errorList(done)));
  if (done === true) $("verdict").scrollIntoView({block: "start"});
}

async function fillOwn() {
  const name = state.sample === "own" ? "ami" : state.sample;
  try {
    const r = await fetch(`/api/sample/${name}`);
    if (!r.ok) throw new Error(String(r.status));
    const texts = await r.json();
    for (const n of OWN) $(`own-${n}`).value = texts[n];
    $("ownerrors").replaceChildren();
  } catch {
    $("ownerrors").replaceChildren(...errorList([{source: "server", message: "The sample could not be loaded. Try again."}]));
  }
}

let wait;
$("params").addEventListener("input", (e) => {
  const v = e.target.value.trim();
  state.params[e.target.name] = v === "" ? null : Number(v);
  $("loadout").textContent = `${state.params.load_pct}%`;
  $("fixnote").textContent = "";
  clearTimeout(wait);
  wait = setTimeout(run, 350);
});
$("params").addEventListener("submit", (e) => e.preventDefault());
$("sample").addEventListener("change", (e) => { state.sample = e.target.value; state.levers = []; $("fixnote").textContent = ""; run(); });
$("reset").addEventListener("click", () => {
  clearTimeout(wait);
  state = fresh();
  for (const n of OWN) $(`own-${n}`).value = "";
  for (const f of document.querySelectorAll("input[type=file]")) f.value = "";
  $("ownerrors").replaceChildren();
  $("fixnote").textContent = "";
  run();
});
$("fix").addEventListener("click", findFix);
$("prev").addEventListener("click", () => step(-1));
$("next").addEventListener("click", () => step(1));
$("getfiles").addEventListener("click", getFiles);
$("ownrun").addEventListener("click", runOwn);
$("ownfill").addEventListener("click", fillOwn);
for (const f of document.querySelectorAll("input[type=file]")) {
  f.addEventListener("change", async () => { if (f.files[0]) $(f.dataset.for).value = await f.files[0].text(); });
}
let width = innerWidth;
addEventListener("resize", () => { if (innerWidth !== width && result?.events.length) { width = innerWidth; drawChart(); } });

restore();
if (state.own) for (const n of OWN) $(`own-${n}`).value = state.own[n];
run();
