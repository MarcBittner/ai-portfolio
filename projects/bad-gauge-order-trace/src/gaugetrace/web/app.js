const $ = (id) => document.getElementById(id);
const FIRST = "last_good";
const ORDERS_SHOWN = 12;
const TOUR = {
  2: "Tour 1 of 3: choose another day under “Since when”. The sentence and the list change.",
  3: "Tour 2 of 3: open the first order in the list.",
  4: "Tour 3 of 3: click a serial number to see the way to it.",
};
let choice = FIRST, data = null, showAll = false, tourStep = 0, asked = 0;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const fmt = (n) => n.toLocaleString("en-US");

async function get(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "the server did not answer");
  return res.json();
}

function failed(err) {
  $("error").textContent = `That did not work: ${err.message}. Press the button again.`;
  $("error").hidden = false;
  $("error").scrollIntoView({ block: "nearest" });
}

/* On a phone each row is shown as a small card, so every cell needs its column's name. */
function label(table) {
  const [head, ...rows] = table.querySelectorAll("tr");
  for (const row of rows) {
    if (row.cells.length !== head.cells.length) continue;
    [...row.cells].forEach((cell, i) => { cell.dataset.label = head.cells[i].textContent; });
  }
}

function tour(step) {
  tourStep = step;
  $("tour").hidden = !TOUR[step];
  $("tour-text").textContent = TOUR[step] || "";
  $("tour-close").textContent = step === 4 ? "Close" : "Skip the tour";
}

async function load() {
  const mine = ++asked;
  $("error").hidden = true;
  $("find").disabled = true;
  try {
    const answer = await get(`api/run?choice=${choice}`);
    if (mine !== asked) return;
    data = answer;
    showAll = false;
    render();
  } catch (err) {
    failed(err);
  } finally {
    $("find").disabled = false;
  }
}

function render() {
  const { gauge, apart, whole } = data;
  $("results").hidden = false;
  $("sentence").textContent = data.sentence;
  $("apart").textContent =
    `Apart from these: ${fmt(apart.shelf)} on the shelf, made for stock, so they block no customer. ` +
    `${fmt(apart.no_order)} with a serial number for which no order is found. ` +
    `${fmt(apart.distributor_orders)} of the orders went to distributors: who has those instruments now is not known.`;
  $("paper").textContent =
    `Gauge ${gauge.name}. Calibration paper ${gauge.certificate} of ${gauge.found_on}: reads low by ` +
    `${gauge.low} % of reading, give or take ${gauge.uncertainty}. Last good calibration ${gauge.last_good}.`;
  $("day").textContent = data.day;
  renderChoices();
  renderCompare();
  renderOrders();
  renderApartList();
  const s = data.by_stand;
  $("by-stand").textContent =
    `This list follows the gauge, which was lent to another test stand (test bench) for eight days. ` +
    `Joined by stand name instead, over the whole period, ${s.wrong} instruments would be tested for nothing ` +
    `and ${s.missed} that need it would be missed.`;
  $("whole").textContent =
    `${fmt(whole.measured)} instruments measured with this gauge = ${fmt(whole.outside_doubt)} outside the doubt + ` +
    `${fmt(whole.cleared_on_paper)} cleared on paper + ${fmt(whole.cleared_by_later_test)} cleared by a later test + ` +
    `${fmt(whole.second_test)} needing a second test. "Cleared on paper" means: even with the whole error found, ` +
    `the instrument stays within its limit. This assumes the gauge was never further off than on the day it was found.`;
  renderReports();
  $("note").value = data.note;
  $("copied").textContent = "Nothing is sent to a customer. That decision belongs to others.";
}

function renderChoices() {
  const box = $("choices");
  box.querySelectorAll("label").forEach((n) => n.remove());
  for (const line of data.compare) {
    const input = el("input", { type: "radio", name: "since", value: line.choice, checked: line.choice === choice });
    input.addEventListener("change", async () => {
      choice = line.choice;
      await load();
      if (tourStep === 2) tour(3);
    });
    const name = line.name[0].toUpperCase() + line.name.slice(1);
    box.append(el("label", {}, input, ` ${name} (${line.since})`));
  }
}

function renderCompare() {
  const head = el("tr", {}, el("th", { textContent: "Counted from" }), el("th", { className: "n", textContent: "To test again, also those on no order" }),
    el("th", { className: "n", textContent: "Orders" }), el("th", { textContent: "Bad ones let go, sudden jump" }),
    el("th", { textContent: "Bad ones let go, slow creep" }));
  const rows = data.compare.map((l) => el("tr", { className: l.choice === choice ? "chosen" : "" },
    el("td", { textContent: l.since }), el("td", { className: "n", textContent: fmt(l.instruments) }),
    el("td", { className: "n", textContent: fmt(l.orders) }),
    el("td", { textContent: `${l.missed.jump[0]} of ${l.missed.jump[1]}` }),
    el("td", { textContent: `${l.missed.creep[0]} of ${l.missed.creep[1]}` })));
  $("compare").replaceChildren(head, ...rows);
  label($("compare"));
}

function renderOrders() {
  const head = el("tr", {}, ...["Order", "Instruments", "Customer", "Shipment", "Where"].map((t, i) =>
    el("th", { textContent: t, className: i === 1 ? "n" : "" })));
  const shown = showAll ? data.orders : data.orders.slice(0, ORDERS_SHOWN);
  const rows = shown.map((o) => {
    const open = el("button", { className: "link", textContent: o.order_no });
    open.setAttribute("aria-expanded", "false");
    const row = el("tr", {}, el("td", {}, open), el("td", { className: "n", textContent: o.count }),
      el("td", { textContent: o.buyer_kind === "distributor" ? `${o.customer} (distributor)` : o.customer }),
      el("td", { textContent: o.shipped }),
      el("td", { className: o.delivered ? "state delivered" : "state", textContent: o.state }));
    open.addEventListener("click", () => openOrder(o, row, open));
    return row;
  });
  $("orders").replaceChildren(head, ...(rows.length ? rows : [el("tr", {}, el("td", { colSpan: 5, textContent: "No order is touched." }))]));
  label($("orders"));
  $("more").hidden = data.orders.length <= ORDERS_SHOWN;
  $("more").textContent = showAll ? "Show fewer orders" : `Show all ${data.orders.length} orders`;
}

async function openOrder(order, row, button) {
  if (row.nextSibling?.classList.contains("detail")) {
    row.nextSibling.remove();
    button.setAttribute("aria-expanded", "false");
    return;
  }
  try {
    const got = await get(`api/order?choice=${choice}&order_no=${order.order_no}`);
    if (row.nextSibling?.classList.contains("detail")) return;
    const cell = el("td", { colSpan: 5 });
    serialButtons(cell, got.serials);
    row.after(el("tr", { className: "detail" }, cell));
    button.setAttribute("aria-expanded", "true");
    if (tourStep === 2 || tourStep === 3) tour(4);
  } catch (err) {
    failed(err);
  }
}

function serialButtons(holder, serials) {
  const list = el("div", { className: "serials" });
  const way = el("div");
  for (const s of serials) {
    const b = el("button", { textContent: s.life > 1 ? `${s.serial} (after repair)` : s.serial });
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", async () => {
      try {
        const got = await get(`api/way?choice=${choice}&serial=${s.serial}&life=${s.life}`);
        list.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        way.replaceChildren(renderWay(got));
        way.scrollIntoView({ behavior: "smooth", block: "nearest" });
      } catch (err) {
        failed(err);
      }
    });
    list.append(b);
  }
  holder.append(list, way);
}

function block(title, ...lines) {
  return el("div", {}, el("h3", { textContent: title }), ...lines.filter(Boolean).map((t) => el("p", { textContent: t })));
}

function renderWay(w) {
  const r = w.reading, g = w.gauge, p = w.paper, o = w.order;
  return el("div", { className: "way" },
    block("1. Reading", `${w.serial}, model ${w.model}, tested ${r.tested} on test stand ${r.stand}. Limit ${r.limit}.`,
      ...r.points.map((x) => `At ${x.point} % of range: gauge ${x.gauge} ${r.unit}, instrument ${x.instrument} ${r.unit}, ` +
        `off by ${x.error} % of range; worst case ${x.worst} %.`), ...r.notes),
    block("2. Gauge", `${g.name} was on stand ${g.stand} from ${g.from} until ${g.to}.`),
    block("3. Calibration paper", `${p.certificate}, ${p.found_on}: reads low by ${p.low} % of reading, ±${p.uncertainty}.`,
      "A gauge that reads low makes an instrument look higher than it is."),
    block("4. Order line", o === null ? "On the shelf, made for stock."
      : !o.found ? `Shipment ${o.shipment} carries order number ${o.order_no}, which is not in the order book.`
      : `${o.order_no}, line ${o.line}: ${o.line_text}, ${o.customer}.`,
      o && `Shipment ${o.shipment}: ${o.shipped ? `shipped ${o.shipped}` : "not shipped yet"}` +
        `${o.delivered ? `, delivered ${o.delivered}` : ""}.`));
}

function renderApartList() {
  const box = $("apart-list").querySelector("div");
  box.replaceChildren();
  for (const [title, serials] of [["On the shelf", data.shelf_serials], ["No order found", data.no_order_serials]]) {
    const group = el("div", {}, el("p", { textContent: `${title}: ${serials.length}` }));
    serialButtons(group, serials);
    box.append(group);
  }
}

function renderReports() {
  const { as_sent: a, now: n } = data.reports;
  const pct = (x, y) => `${(100 * x / y).toFixed(1)} % (${fmt(x)} of ${fmt(y)})`;
  const row = (name, x, y, from) => el("tr", {}, el("td", { textContent: name }), el("td", { textContent: x }),
    el("td", { textContent: y }), el("td", { textContent: from }));
  $("report-table").replaceChildren(
    el("tr", {}, ...["Report", "As sent", "As it is now", "Where it comes from"].map((t) => el("th", { textContent: t }))),
    row("Instruments passed at the first test", pct(a.passed_first, a.instruments), pct(n.passed_first, n.instruments),
      "First test of each instrument. Now, a pass that needs a second test no longer counts."),
    row("Deliveries on time", pct(a.on_time, a.deliveries), pct(n.on_time, n.deliveries),
      "Delivered shipments against the promised day. Now, one holding an instrument that needs a second test no longer counts."));
  label($("report-table"));
}

async function renderPractice() {
  const box = $("practice").querySelector("div");
  if (box.childElementCount) return;
  const p = await get("api/practice");
  const kinds = { jump: "Gauge jumps", creep: "Gauge creeps slowly", check_piece_changed: "Check piece changed, gauge fine" };
  const names = { last_good: "Last good calibration", earliest: "Earliest day", likely: "Most likely day" };
  const table = el("table", {}, el("tr", {}, ...["Kind of case", "Counted from", "Really bad missed", "Good ones tested for nothing",
    "Gauge accused wrongly"].map((t) => el("th", { textContent: t }))));
  for (const [kind, title] of Object.entries(kinds)) {
    for (const [c, name] of Object.entries(names)) {
      const x = p.table[c][kind];
      table.append(el("tr", {}, el("td", { textContent: `${title} (${x.cases} cases)` }), el("td", { textContent: name }),
        el("td", { textContent: `${x.missed_bad} of ${x.bad_total}` }), el("td", { textContent: fmt(x.good_tested) }),
        el("td", { textContent: kind === "check_piece_changed" ? `${x.accused} of ${x.cases}` : "does not apply" })));
    }
  }
  box.replaceChildren(
    el("p", { className: "small", textContent: `Made-up cases with a known true start. The search's limit was set on ${p.set_on} ` +
      `of them; these are the other ${p.shown}, counted when this page was built. The slow creep goes worst: its first weeks ` +
      "are too small to see. Counting from the last good calibration never looks at the check piece, so it always blames the gauge." }),
    el("div", { className: "box" }, table));
  label(table);
}

async function showCode() {
  const code = await get("api/code");
  $("sql").querySelector("pre").textContent = code.sql;
  $("spark").querySelector("pre").textContent = code.spark;
}

$("find").addEventListener("click", async () => {
  const first = $("results").hidden;
  await load();
  if (data && first) tour(2);
  if (data) $("sentence").scrollIntoView({ behavior: "smooth", block: "center" });
});
$("more").addEventListener("click", () => { showAll = !showAll; renderOrders(); });
$("tour-close").addEventListener("click", () => tour(0));
$("practice").addEventListener("toggle", () => renderPractice().catch(failed));
for (const id of ["sql", "spark"]) $(id).addEventListener("toggle", () => showCode().catch(failed));
$("copy").addEventListener("click", async () => {
  $("note").hidden = false;
  try {
    await navigator.clipboard.writeText(data.note);
    $("copied").textContent = "Copied. The note is also shown below. Nothing is sent to a customer.";
  } catch {
    $("note").select();
    $("copied").textContent = "The browser did not allow copying. The note is selected below: copy it by hand.";
  }
});
$("reset").addEventListener("click", () => location.replace(location.pathname));
