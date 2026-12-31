"use strict";
const $ = (id) => document.getElementById(id);
const NOTE = $("problem").textContent;
const money = (n) => "$" + n.toLocaleString("en-US");
let mine = [];
let current = null;
let timer = null;
let tourAt = 0;

const TOUR = [
  ["Now switch the key off and place the same order again.", "Switch the key off",
    () => { $("key").checked = false; $("fault").value = "answer"; toForm(); }],
  ["Now break an earlier step. A step that fails and makes nothing is harmless to repeat.", "Break the disk step",
    () => { $("fault").value = "disk"; toForm(); }],
  ["One order proves little. See what 200 orders with random faults did.", "Show the 200 orders",
    () => $("recorded").scrollIntoView({ behavior: "smooth" })],
  ["That is the tour. Try any choice you like.", "Close tour", () => {}],
];

function element(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function toForm() {
  $("order").scrollIntoView({ behavior: "smooth" });
  $("place").focus({ preventScroll: true });
}

function showTour() {
  const step = TOUR[tourAt];
  $("tour").hidden = !step;
  if (!step) return;
  $("tourstep").textContent = `Tour ${tourAt + 1} of ${TOUR.length}.`;
  $("tourtext").textContent = step[0];
  $("tourgo").textContent = step[1];
}

function problem(text) {
  $("problem").textContent = text || NOTE;
  $("problem").classList.toggle("error", Boolean(text));
}

function busy(on) {
  $("place").disabled = on;
  $("place").textContent = on ? "Setting up, please wait" : "Place the order";
}

function meaning(v) {
  const n = v.node_count;
  if (v.status === "running") return "The order is still being set up.";
  const price = `${money(v.price)} a month each, a made-up price`;
  const time = `${v.seconds} seconds`;
  if (v.status === "ready" && n === 1) {
    return `One order, one node, ready in ${time}. You pay ${money(v.monthly_cost)} a month (made-up price).`;
  }
  if (v.status === "ready") {
    return `You ordered one node and ${n} are running (${price}): ${money(v.monthly_cost)} a month instead of ` +
      `${money(v.price)}. The system only knows about the last one, so nobody will switch off the other.`;
  }
  if (n === 0) return `Setup gave up after ${time}. Nothing is left running and you pay nothing.`;
  return `Setup gave up after ${time}, yet ${n} nodes are still running (${price}): ${money(v.monthly_cost)} a month ` +
    "for an order that failed. The system does not know they exist.";
}

function draw(v) {
  const done = v.status !== "running";
  const right = v.status === "ready" ? v.node_count === 1 : v.node_count === 0;
  $("verdict").className = "verdict" + (done ? (right ? " good" : " bad") : "");
  $("count").textContent = v.node_count;
  $("countword").textContent = (v.node_count === 1 ? "node" : "nodes") + (done ? "" : " so far");
  $("meaning").textContent = meaning(v);
  $("nodes").replaceChildren(...v.nodes.map((node, i) => {
    const unknown = !node.known && done;
    const li = element("li", undefined, unknown ? "unknown" : "");
    li.append(element("b", `Node ${i + 1}: ${v.size}, ${v.network}`),
      element("div", `Stand-in program on port ${node.port} inside this demo`),
      element("div", unknown ? "Not on your account. Still billed." : node.known ? "On your account" : "Being set up"));
    return li;
  }));
  $("steps").replaceChildren(...v.steps.map((step) => {
    const li = element("li", step.label, step.state);
    let state = { done: "Done", working: "Working", failed: "Failed", waiting: "Waiting" }[step.state];
    if (step.failures && step.state !== "failed") state += `, after ${step.failures} failed ${step.failures === 1 ? "try" : "tries"}`;
    li.append(element("small", state));
    return li;
  }));
  for (const [id, entries] of [["customer", v.customer], ["log", v.log]]) {
    $(id).replaceChildren(...entries.map((e) => {
      const li = element("li");
      li.append(element("time", `${e.t.toFixed(1)} s`), element("span", e.text));
      return li;
    }));
  }
  if (done) showTour();
  else $("tour").hidden = true;
}

async function poll(id) {
  if (id !== current) return;
  try {
    const response = await fetch(`/api/orders/${id}`);
    const body = await response.json();
    if (id !== current) return;
    if (!response.ok) throw new Error(body.detail);
    draw(body);
    if (body.status === "running") timer = setTimeout(poll, 250, id);
    else busy(false);
  } catch (error) {
    problem(`Could not read the order: ${error.message}`);
    busy(false);
  }
}

$("order").addEventListener("submit", async (event) => {
  event.preventDefault();
  clearTimeout(timer);
  problem("");
  busy(true);
  try {
    const response = await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ network: $("network").value, size: $("size").value, fault: $("fault").value, key: $("key").checked }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail);
    current = body.id;
    mine.push(body.id);
    $("result").hidden = false;
    await poll(body.id);
    $("result").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    problem(error.message);
    busy(false);
  }
});

$("tourgo").addEventListener("click", () => {
  const act = TOUR[tourAt][2];
  tourAt += 1;
  showTour();
  act();
});

$("reset").addEventListener("click", async () => {
  clearTimeout(timer);
  current = null;
  const gone = mine;
  mine = [];
  await Promise.all(gone.map((id) => fetch(`/api/orders/${id}`, { method: "DELETE" }).catch(() => {})));
  $("order").reset();
  $("result").hidden = true;
  tourAt = 0;
  problem("");
  busy(false);
  window.scrollTo(0, 0);
});

async function start() {
  const options = await (await fetch("/api/options")).json();
  const fill = (id, entries) => $(id).replaceChildren(...entries.map(([value, text]) => {
    const option = element("option", text);
    option.value = value;
    option.defaultSelected = value === "answer" || value === "amber" || value === "small";
    return option;
  }));
  fill("network", Object.entries(options.networks));
  fill("size", Object.entries(options.sizes).map(([k, v]) => [k, `${v.label}, ${money(v.price)}/month`]));
  fill("fault", Object.entries(options.faults));

  const r = await (await fetch("/api/recorded")).json();
  $("about").textContent = `${r.faulty} of the ${r.orders} orders had a fault; some faults kept coming back until the ` +
    `order gave up. Both columns are the same orders. Counted by the program in this repository on ${r.recorded_on}. ` +
    "Seconds are this demo's: step lengths are made up.";
  const rows = [
    ["Orders that ended ready", (s) => `${s.ready} of ${r.orders}`],
    ["Time until ready, middle order", (s) => `${s.median_seconds} s`],
    ["Time until ready, 19 in 20 within", (s) => `${s.slow_seconds} s`],
    ["Orders where a node was made twice", (s) => s.twice],
    ["Nodes running that nobody should have", (s) => s.extra_nodes],
    ["Their cost a month (made-up prices)", (s) => money(s.extra_cost)],
  ];
  $("rows").replaceChildren(...rows.map(([label, value]) => {
    const tr = element("tr");
    tr.append(element("td", label), element("td", String(value(r.with_key))), element("td", String(value(r.without_key))));
    return tr;
  }));
}

start().catch(() => problem("The page could not load its choices. Reload to try again."));
