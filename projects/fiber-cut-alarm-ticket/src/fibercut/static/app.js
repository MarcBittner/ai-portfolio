"use strict";
const $ = (id) => document.getElementById(id);
const first = document.body.dataset.first;
const NS = "http://www.w3.org/2000/svg";
let net = null, data = null, latest = 0;

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function svg(tag, attrs, parent) {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  parent.appendChild(n);
  return n;
}
async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function run(cut, drop) {
  const mine = ++latest;
  $("go").disabled = true;
  $("status").textContent = "Reading the alarms…";
  try {
    if (!net) net = await get("/api/map");
    const got = await get(`/api/run?cut=${encodeURIComponent(cut)}&drop=${encodeURIComponent(drop)}`);
    if (mine !== latest) return true;
    data = got;
    render(drop);
    $("status").textContent = "";
    return true;
  } catch (e) {
    $("status").textContent = "The server did not answer. Press the button to try again.";
    return false;
  } finally {
    if (mine === latest) $("go").disabled = false;
  }
}

function people(title, list) {
  const box = el("details");
  box.appendChild(el("summary", `${title} (${list.length})`));
  const ul = el("ul");
  for (const c of list) ul.appendChild(el("li", `${c.customer}, line ${c.line}`));
  if (!list.length) ul.appendChild(el("li", "Nobody."));
  box.appendChild(ul);
  return box;
}

function headline(t) {
  if (t.things.length === 1) return `Broken: ${t.things[0]}`;
  return `One of these broke (the alarms cannot tell them apart): ${t.things.join("; or ")}`;
}

function renderTicket() {
  const t = data.ticket, box = $("ticket");
  box.replaceChildren();
  if (!t) {
    box.appendChild(el("p", "No cable or connection explains these alarms."));
    return;
  }
  box.appendChild(el("h2", "The one repair ticket"));
  box.appendChild(el("p", headline(t), "broke"));
  const nums = el("div", undefined, "nums");
  for (const [n, what] of [[t.alarms, `of ${data.alarms} alarms explained`], [t.down.length, "customers cut off"], [t.spare.length, "customers with no spare route left"]]) {
    const d = el("div");
    d.append(el("b", String(n)), what);
    nums.appendChild(d);
  }
  box.appendChild(nums);
  box.appendChild(el("p", `It takes ${plural(t.connections, "router connection")} with it.`));
  box.appendChild(people("Customers cut off", t.down));
  box.appendChild(people("Customers still working, but with no spare route", t.spare));
}

function renderSecond() {
  const box = $("second");
  box.replaceChildren(el("h2", `Kept apart: ${plural(data.alarms - (data.ticket ? data.ticket.alarms : 0), "alarm")} the ticket does not explain`));
  for (const s of data.second) {
    const wrong = s.false ? " This one only appears because a record is missing." : "";
    box.appendChild(el("h3", `Second problem (${plural(s.alarms, "alarm")}): ${s.things.length > 1 ? "one of " : ""}${s.things.join("; or ")}`));
    box.appendChild(el("p", `${plural(s.down.length, "customer")} cut off, ${s.spare.length} with no spare route left.${wrong}`));
  }
  const why = new Map();
  for (const u of data.unexplained) {
    if (!why.has(u.why)) why.set(u.why, []);
    why.get(u.why).push(u.line);
  }
  for (const [reason, lines] of why) {
    const d = el("details");
    d.appendChild(el("summary", `${plural(lines.length, "alarm")}: ${reason}`));
    d.appendChild(el("pre", lines.join("\n")));
    box.appendChild(d);
  }
}

function renderWarn() {
  const r = data.removed, box = $("warn");
  box.hidden = !r;
  box.replaceChildren();
  if (!r) return;
  const t = data.ticket;
  box.appendChild(el("h2", `The records are now wrong: the ${r.name} connection is missing`));
  const ul = el("ul");
  ul.appendChild(el("li", `The ticket explained ${r.explained_before} alarms. Now it explains ${t ? t.alarms : 0}.`));
  ul.appendChild(el("li", r.no_longer_fit ? `${plural(r.no_longer_fit, "alarm")} no longer fit the records (listed under “Kept apart”).` : "Every alarm still fits the records."));
  ul.appendChild(el("li", `Customers cut off on the ticket: ${r.down_before} before, ${t ? t.down.length : 0} now.`));
  if (r.missed.length) ul.appendChild(el("li", `Cut off but no longer on the ticket: ${r.missed.join(", ")}.`));
  const fake = data.second.filter((s) => s.false);
  if (fake.length) ul.appendChild(el("li", `It now also blames something that is not broken: ${fake.map((s) => s.things.join("; or ")).join("; ")}.`));
  box.appendChild(ul);
  box.appendChild(el("p", "This is why the inventory has to be right."));
}

function renderMap() {
  const map = $("map");
  map.replaceChildren();
  const at = Object.fromEntries(net.sites.map((s) => [s.name, s]));
  const t = data.ticket;
  const broken = new Set(t ? t.cables : []);
  const ends = new Set();
  for (const c of net.cables) if (broken.has(c.id)) { ends.add(c.a); ends.add(c.b); }
  if (t && !broken.size) for (const e of t.ends.flat()) ends.add(e);
  const line = (a, b, cls) => svg("line", { x1: at[a].x, y1: at[a].y, x2: at[b].x, y2: at[b].y, class: cls }, map);
  for (const c of net.cables) line(c.a, c.b, broken.has(c.id) ? "cable broken" : "cable");
  for (const s of data.second) for (const [a, b] of s.ends) line(a, b, "two");
  for (const c of net.cables) {
    const hit = line(c.a, c.b, "hit");
    svg("title", {}, hit).textContent = `Cut ${c.name}`;
    hit.addEventListener("click", () => run(c.id, ""));
  }
  for (const s of net.sites) {
    const end = ends.has(s.name);
    svg("circle", { cx: s.x, cy: s.y, r: end ? 11 : 7, class: `site${s.hut ? " hut" : ""}${end ? " end" : ""}` }, map);
  }
  for (const s of net.sites) {
    const end = ends.has(s.name);
    const label = svg("text", { x: s.x, y: s.y + (end ? 38 : 26), class: end ? "end" : "" }, map);
    label.textContent = s.name;
  }
}

function options(select, list, value) {
  select.replaceChildren(...list.map(([v, text]) => {
    const o = el("option", text);
    o.value = v;
    return o;
  }));
  select.value = value;
}

function render(drop) {
  $("result").hidden = false;
  renderWarn();
  renderTicket();
  renderSecond();
  renderMap();
  const cables = [...net.cables].sort((a, b) => a.name.localeCompare(b.name));
  options($("cut"), cables.map((c) => [c.id, `${c.name} (carries ${plural(c.connections, "connection")})`]), data.cut.id);
  options($("drop"), [["", "Nothing deleted: the records are complete"], ...data.records.map((r) => [r.id, `${r.name}${r.carries_cut ? " (runs through the cut cable)" : ""}`])], drop);
  const s = data.score, sc = $("score");
  sc.replaceChildren(el("h2", "How often is it right?"));
  sc.appendChild(el("p", `Each of the ${s.cuts} cable sections was cut once, with complete records, and the answer compared with the cut: right and named alone ${s.alone} times, right but tied with something the alarms cannot tell apart ${s.tied} times, wrong ${s.wrong} times. One cable cut at a time; two cuts at once were not counted.`));
  $("rawsum").textContent = `The ${data.alarms} alarm messages as they arrived`;
  $("raw").textContent = data.lines.join("\n");
}

const steps = [
  ["ticket", "One ticket, not a flood", "The ticket names the broken cable, how many alarms it explains, and who is affected."],
  ["change", "Cut something else", "Pick another cable here, or tap one on the map. The answer is worked out again."],
  ["drop", "Now spoil the records", "Delete a connection that runs through the cut cable. Customers go missing from the ticket."],
  ["score", "How far to trust it", "Every cable was cut once and the answers counted. Ties are reported as ties."],
];
let step = -1;
function show(i) {
  step = i;
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  $("tour").hidden = i < 0;
  document.body.classList.toggle("touring", i >= 0);
  if (i < 0) return;
  const [target, title, text] = steps[i];
  $(target).classList.add("lit");
  $(target).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tourstep").textContent = `Step ${i + 1} of ${steps.length}`;
  $("tourtitle").textContent = title;
  $("tourtext").textContent = text;
  $("tournext").textContent = i === steps.length - 1 ? "Finish" : "Next";
}

$("go").addEventListener("click", async () => {
  if (await run(data ? data.cut.id : first, data ? $("drop").value : "")) $("result").scrollIntoView({ behavior: "smooth" });
});
$("cut").addEventListener("change", () => run($("cut").value, ""));
$("drop").addEventListener("change", () => run(data.cut.id, $("drop").value));
$("reset").addEventListener("click", () => {
  latest++;
  data = null;
  show(-1);
  $("result").hidden = true;
  $("status").textContent = "";
  $("go").disabled = false;
  window.scrollTo(0, 0);
});
$("tourbtn").addEventListener("click", async () => {
  if (data || (await run(first, ""))) show(0);
});
$("tournext").addEventListener("click", () => show(step === steps.length - 1 ? -1 : step + 1));
$("tourclose").addEventListener("click", () => show(-1));
