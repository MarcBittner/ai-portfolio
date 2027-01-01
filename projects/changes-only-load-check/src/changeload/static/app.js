const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("en-US");
const money = (cents) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 })
    .format(cents / 100);
const month = (value) =>
  new Date(value + "-15T00:00:00Z").toLocaleString("en-US",
    { month: "short", year: "numeric", timeZone: "UTC" });
const OPS = { insert: "new order", update: "changed", delete: "deleted" };

let start = null;
let reader = "firm";
let asked = 0;
let step = -1;

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

function showNight() {
  $("night-what").textContent = start.nights.find((n) => n.key === $("night").value).what;
}

function showReader() {
  for (const input of document.querySelectorAll("[name=reader]")) input.checked = input.value === reader;
  $("sees").textContent = "This reader sees " + start.readers.find((r) => r.key === reader).sees + ".";
}

async function run() {
  const mine = ++asked;
  $("error").hidden = true;
  $("run").disabled = true;
  $("run").textContent = "Running both ways…";
  try {
    const response = await fetch("api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ night: $("night").value, reader }),
    });
    if (!response.ok) throw new Error("refused");
    const result = await response.json();
    if (mine !== asked) return false;
    show(result);
    return true;
  } catch {
    if (mine !== asked) return false;
    $("result").hidden = true;
    $("error").textContent = "The run did not finish. Press Run both ways to try again.";
    $("error").hidden = false;
    return false;
  } finally {
    if (mine === asked) {
      $("run").disabled = false;
      $("run").textContent = "Run both ways";
    }
  }
}

function way(title, how, facts, note) {
  const list = el("dl");
  for (const [name, value] of facts) list.append(el("dt", {}, name), el("dd", {}, number.format(value)));
  return el("article", {}, el("h2", {}, title), el("p", { class: "hint" }, how), list,
    el("p", { class: "hint" }, note));
}

function showLoad(load) {
  if (!load) {
    $("load").replaceChildren(el("p", { class: "hint" },
      "Rows read and written count every order, including ones this reader may not see. " +
      "Choose Whole firm to see them."));
    return;
  }
  const history = load.history.map((op) => (op === "WRITE" ? "copy written" : "changes merged"));
  $("load").replaceChildren(
    way("Old way", "Read everything again",
      [["Rows read", load.old.read], ["Rows written", load.old.written]],
      "The whole table is replaced."),
    way("New way", "Only the changes",
      [["Changes read", load.new.read], ["Rows written", load.new.written]],
      `${number.format(load.new.changed)} new or changed, ${number.format(load.new.copied)} copied ` +
      "unchanged, because Delta Lake rewrites a whole file when one row in it changes. " +
      `Table history: ${history.join(", then ")}. Second run of the same night: ` +
      `${number.format(load.again_changed)} rows changed.`));
}

function total(side) {
  return el("td", { class: "num" }, money(side.amount_cents),
    el("small", {}, `${number.format(side.orders)} orders`));
}

function showLines(lines) {
  const body = el("tbody");
  for (const line of lines) {
    const name = el("th", { scope: "row" }, line.plant, el("small", {}, month(line.month)));
    if (line.changed_tonight) name.append(el("small", { class: "tag" }, "changed tonight"));
    body.append(el("tr", line.same ? {} : { class: "differs" }, name, total(line.old), total(line.new),
      el("td", {}, line.same ? "equal" : "differs")));
    for (const order of line.orders) {
      const text = (side) => (side ? `${side.pieces} pieces, ${money(side.amount_cents)}` : "not there");
      body.append(el("tr", { class: "differs" }, el("td", {}, `Order ${order.order_id}`),
        el("td", {}, text(order.old)), el("td", {}, text(order.new)), el("td")));
    }
  }
  $("lines").replaceChildren(
    el("thead", {}, el("tr", {}, ...["Plant and month", "Old way", "New way", "Same?"]
      .map((h) => el("th", { scope: "col" }, h)))), body);
}

function show(result) {
  const wrong = result.lines.filter((l) => !l.same).length;
  const good = result.equal && result.rows_equal;
  $("verdict").className = "verdict " + (good ? "good" : "bad");
  const head = !result.equal
    ? `Different: ${wrong} of ${result.lines.length} lines of totals.`
    : result.rows_equal
      ? `Equal: all ${result.lines.length} lines of totals match.`
      : "Totals match, but some orders differ.";
  const detail = (result.rows_equal
    ? `All ${number.format(result.rows_compared)} orders you may see hold the same values both ways. `
    : "") + (result.again_identical
    ? "Running the night a second time left them unchanged."
    : "Running the night a second time changed them.");
  $("verdict").replaceChildren(el("strong", {}, head), el("span", {}, detail));
  $("why").textContent = result.why;
  showLoad(result.load);
  showLines(result.lines);
  $("changes-title").textContent = `Changes that arrived, in arrival order (${result.changes.length})`;
  $("changes").replaceChildren(
    el("thead", {}, el("tr", {}, ...["Arrived", "Change number", "What", "Order", "Pieces"]
      .map((h) => el("th", { scope: "col" }, h)))),
    el("tbody", {}, ...result.changes.map((c) => el("tr", {},
      ...[c.arrived, c.change_seq, OPS[c.op], c.order_id, c.pieces].map((v) => el("td", {}, String(v)))))));
  $("result").hidden = false;
}

const TOUR = [
  ["The hard night: a correction arrives before the change it replaces.", "Pick that night",
    () => { $("night").value = "late"; showNight(); $("result").hidden = true; return true; }],
  ["Load that night both ways.", "Run both ways", run],
  ["Now read the same night as the manager of one plant.", "Read as plant manager",
    () => { reader = "plant"; showReader(); return run(); }],
  ["Only River Plant's lines are left, and they still match.", "Close the tour", () => true],
];

function showStep(index) {
  step = index;
  $("tour").hidden = step < 0;
  document.body.classList.toggle("touring", step >= 0);
  if (step < 0) return;
  $("tour-text").textContent = `Step ${step + 1} of ${TOUR.length}. ${TOUR[step][0]}`;
  $("tour-next").textContent = TOUR[step][1];
  $("tour-next").disabled = false;
  $("tour-close").hidden = step === TOUR.length - 1;
}

function reset() {
  asked += 1;
  reader = "firm";
  $("night").value = start.nights[0].key;
  $("run").disabled = false;
  $("run").textContent = "Run both ways";
  $("result").hidden = true;
  $("error").hidden = true;
  document.querySelector("details").open = false;
  showNight();
  showReader();
  showStep(-1);
  window.scrollTo(0, 0);
}

async function init() {
  try {
    const response = await fetch("api/start");
    if (!response.ok) throw new Error("refused");
    start = await response.json();
  } catch {
    $("error").textContent = "The page could not load its nights. Reload the page.";
    $("error").hidden = false;
    return;
  }
  $("night").replaceChildren(...start.nights.map((n) => el("option", { value: n.key }, n.label)));
  $("readers").replaceChildren(...start.readers.map((r) => {
    const input = el("input", { type: "radio", name: "reader", value: r.key });
    input.addEventListener("change", () => { reader = r.key; showReader(); showStep(-1); run(); });
    return el("label", {}, input, el("span", {}, r.label));
  }));
  if (start.random_nights) {
    const { nights, equal } = start.random_nights;
    $("random").textContent = `When this app was built, ${nights} made-up random nights were also ` +
      `loaded both ways: ${equal} came out equal.`;
    $("random").hidden = false;
  }
  $("night").addEventListener("change", () => {
    asked += 1;
    $("run").disabled = false;
    $("run").textContent = "Run both ways";
    $("result").hidden = true;
    showNight();
    showStep(-1);
  });
  $("run").addEventListener("click", async () => {
    showStep(-1);
    if (await run()) $("result").scrollIntoView({ block: "start" });
  });
  $("reset").addEventListener("click", reset);
  $("tour-start").addEventListener("click", () => showStep(0));
  $("tour-close").addEventListener("click", () => showStep(-1));
  $("tour-next").addEventListener("click", async () => {
    const at = step;
    $("tour-next").disabled = true;
    const done = await TOUR[at][2]();
    if (step !== at) return;
    if (!done) { $("tour-next").disabled = false; return; }
    if (at === 1) $("result").scrollIntoView({ block: "start" });
    if (at === 2) $("verdict").scrollIntoView({ block: "start" });
    showStep(at === TOUR.length - 1 ? -1 : at + 1);
  });
  $("run").disabled = false;
  reset();
}

init();
