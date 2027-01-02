"use strict";

// The whole state of the page is in the address, so that a link opens the same view.
let state = readAddress();
let data = null;
const openNow = new Map();

const $ = (id) => document.getElementById(id);

function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (key === "text") node.textContent = value;
    else if (value !== false) node.setAttribute(key, value);
  }
  node.append(...children.filter(Boolean));
  return node;
}

function readAddress() {
  const query = new URLSearchParams(location.search);
  const choices = {};
  for (const [key, value] of query) if (/^c\d{1,2}$/.test(key)) choices[key] = value;
  return { fund: query.get("fund") || "", run: query.get("run") === "1", choices };
}

function queryText() {
  const query = new URLSearchParams();
  if (state.fund) query.set("fund", state.fund);
  if (state.run) query.set("run", "1");
  for (const [key, value] of Object.entries(state.choices)) query.set(key, value);
  return query.toString();
}

let latest = 0;

async function load() {
  const mine = ++latest;
  const query = queryText();
  try {
    const response = await fetch("/api/view?" + query);
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    if (mine !== latest) return;
    data = body;
    $("problem").hidden = true;
  } catch (error) {
    if (mine !== latest) return;
    $("problem").textContent = "The page could not load this view (" + error.message + "). Press Reset sample data.";
    $("problem").hidden = false;
    return;
  }
  state.fund = data.fund.key;
  history.replaceState(null, "", state.run ? "?" + queryText() : location.pathname);
  render();
}

function render() {
  const select = $("fund");
  select.replaceChildren(...data.funds.map((f) => el("option", { value: f.key, text: f.name })));
  select.value = data.fund.key;
  const marks = {};
  for (const d of data.result ? data.result.differences : []) {
    for (const id of d.cited) (marks[id] = marks[id] || []).push(d.number);
  }
  table($("bank"), data.bank, marks);
  table($("books"), data.books, marks);
  $("result").hidden = !data.result;
  if (data.result) result(data.result);
}

const COLUMNS = [["line", "Line"], ["date", "Date"], ["what", "What"], ["security", "Security"], ["shares", "Shares"],
  ["price", "Price"], ["amount", "Amount"], ["text", "Text"], ["ref", "Reference"], ["due", "Due / price day"]];
const NUMBERS = new Set(["shares", "price", "amount"]);

// The roles are spelled out because the narrow layout changes how the cells are displayed.
function table(node, rows, marks) {
  node.setAttribute("role", "table");
  const head = el("tr", { role: "row" },
    ...COLUMNS.map(([, name]) => el("th", { scope: "col", role: "columnheader", text: name })));
  const body = rows.map((row) => {
    const numbers = marks[row.id] || [];
    const tr = el("tr", { role: "row", id: "row-" + row.id.replace(" ", "-"), class: numbers.length ? "marked" : false },
      ...COLUMNS.map(([key, name]) => el("td", { role: "cell", "data-key": key, "data-label": name,
        class: NUMBERS.has(key) ? "num" : false, text: String(row[key]) })));
    for (const n of numbers) {
      tr.firstChild.append(el("span", { class: "badge", text: "D" + n, title: "Used by difference " + n }));
    }
    return tr;
  });
  node.replaceChildren(el("thead", { role: "rowgroup" }, head), el("tbody", { role: "rowgroup" }, ...body));
}

const STATUS = { explained: "Explained", asked: "Needs your choice", open: "Open: for the accountant" };

function result(r) {
  $("verdict").textContent = r.sentence;
  $("verdict-box").classList.toggle("hold", r.hold);
  $("verdict-price").textContent = "Price of one fund share with every settled correction: " + r.price +
    " (the books as they stand: " + r.books_price + ").";
  $("rule").textContent = data.rule;
  $("differences").replaceChildren(...r.differences.map(difference));
  $("returned").replaceChildren(...r.returned.map((text) => el("p", { class: "small", text })));
  test(r.test);
}

function statusText(d) {
  if (d.chosen === "neither") return "With the accountant";
  if (d.chosen) return "Cause " + d.chosen + " accepted";
  return STATUS[d.status];
}

function citedLines(d, side) {
  const rows = data[side].filter((row) => d.cited.includes(row.id));
  const items = rows.map((row) => el("li", { text: "Line " + row.line + ": " +
    [row.date, row.what, row.security, row.shares && row.shares + " shares", row.price && "at " + row.price,
      row.amount, "“" + row.text + "”"].filter(Boolean).join(" · ") }));
  if (!items.length) items.push(el("li", { text: "No line on this side." }));
  return el("div", {}, el("h3", { text: side === "bank" ? "Bank" : "Books" }), el("ul", {}, ...items));
}

function entryTable(entry) {
  if (!entry.length) return el("p", { class: "small", text: "The books need no correction." });
  const rows = entry.map((p) => el("tr", {}, el("td", { text: p.account }), el("td", { text: p.debit }),
    el("td", { text: p.credit })));
  return el("table", { class: "entry" },
    el("caption", { class: "small", text: "Correction the books would need" }),
    el("tr", {}, ...["Account", "Debit", "Credit"].map((t) => el("th", { scope: "col", text: t }))), ...rows);
}

function assistantNote(d) {
  const a = d.assistant;
  if (a.verdict === "rejected") return "The assistant’s answer was rejected. " + a.note;
  if (a.verdict === "unexplained") return "The assistant also named no cause.";
  if (a.verdict === "silent") return a.note + " The check found it.";
  if (d.status === "asked") return "The assistant named one cause. The check tried all seven and also shows the other.";
  return "The assistant proposed this cause, and it adds up from the lines.";
}

function choice(d, value, ...content) {
  const input = el("input", { type: "radio", name: "c" + d.number, id: "c" + d.number + "-" + value, value,
    checked: d.chosen === value });
  input.addEventListener("change", async () => {
    state.choices["c" + d.number] = value;
    await load();
    $("c" + d.number + "-" + value).focus();
  });
  return el("label", { class: "option" }, input, " ", ...content);
}

function asked(d) {
  const options = d.options.map((o) => choice(d, o.choice,
    el("b", { text: "Cause " + o.choice + ": " + o.name }),
    el("span", { class: "price", text: o.price }),
    el("span", { class: "small", text: "price per fund share · " + o.effect + (o.proposed ? " · the assistant’s pick" : "") }),
    el("p", { text: o.text }),
    entryTable(o.entry)));
  options.push(choice(d, "neither", el("b", { text: "Neither, give it to the accountant" }),
    el("p", { text: "The difference stays unsettled. Nothing is corrected, and it counts at its full amount." })));
  return el("fieldset", {}, el("legend", { text: "Both add up to the cent. Which is true?" }),
    el("p", { class: "paper" }, el("b", { text: "The paper that settles it: " }), d.paper),
    el("div", { class: "options" }, ...options));
}

function difference(d) {
  const key = data.fund.key + ":" + d.number;
  const isOpen = openNow.has(key) ? openNow.get(key) : d.number === 1;
  const short = d.status === "explained" ? d.options[0].effect
    : d.status === "open" ? "could move up to " + d.could_move : "";
  let inside;
  if (d.status === "asked") inside = asked(d);
  else if (d.status === "explained") {
    const o = d.options[0];
    inside = el("div", {}, el("p", {}, el("b", { text: o.name + ". " }), o.text),
      el("p", { text: "Price of one fund share: " + o.effect + "." }), entryTable(o.entry));
  } else inside = el("p", { text: d.note });
  const node = el("details", { class: "difference", id: "difference-" + d.number, open: isOpen },
    el("summary", {}, el("b", { text: "Difference " + d.number + ": " + d.title }),
      el("span", { class: "tag " + d.status, text: statusText(d) }), short && el("span", { class: "small", text: short })),
    el("div", {}, el("div", { class: "cited" }, citedLines(d, "bank"), citedLines(d, "books")), inside,
      el("p", { class: "small", text: assistantNote(d) })));
  node.addEventListener("toggle", () => openNow.set(key, node.open));
  return node;
}

function test(t) {
  const c = t.counts;
  $("test-line").textContent = t.line;
  $("test-source").textContent = "Counted on " + t.months + " made-up month ends written by a helper that never saw " +
    "the checking code; first run. Asked: " + (c.asked - c.asked_without) + " showed the true cause, " +
    c.asked_without + " did not. Left open: " + c.open_rightly + " had none of the seven causes, " +
    (c.open - c.open_rightly) + " had one the check missed. Lines it listed on their own that the test did not " +
    "count separately: " + c.extra + ".";
  $("test-wrong").textContent = "Explained and wrong: " + c.wrong + " of " + c.explained + ".";
  const cases = t.wrong_cases.map((w) => el("div", { class: "case" },
    el("p", {}, el("b", { text: w.month })),
    el("p", { text: "The check said: " + w.said.join(" and ") + " (" + w.cents + " cents a share)." }),
    el("p", { text: "True: " + w.truth.join(" and ") + ". " + w.happened }),
    el("ul", {}, ...w.lines.map((line) => el("li", { text: line })))));
  $("test-cases").querySelector("div").replaceChildren(...cases);
  $("test-cases").hidden = !cases.length;
}

$("fund").addEventListener("change", (event) => {
  state = { fund: event.target.value, run: false, choices: {} };
  load();
});

$("compare").addEventListener("click", async () => {
  state.run = true;
  await load();
  $("verdict-box").scrollIntoView({ behavior: "smooth", block: "start" });
});

$("reset").addEventListener("click", () => {
  state = { fund: "", run: false, choices: {} };
  openNow.clear();
  endTour();
  $("test-cases").open = false;
  document.querySelector(".notes").open = false;
  history.replaceState(null, "", location.pathname);
  load();
  scrollTo(0, 0);
});

// The tour: four steps, each does what it says when it is shown.
const TOUR = [
  { text: "Two records of one fund’s December: the bank’s and the fund’s own. Press Next to compare them.",
    spot: () => $("compare") },
  { text: "The price is held. The bank paid $42,500.00 on December 31, and two different causes add up to the cent.",
    spot: () => $("difference-1"),
    enter: async () => { state = { fund: "heronsgate", run: true, choices: {} }; openNow.clear(); await load(); } },
  { text: "Cause 2, a bill nobody had set aside, is now chosen. The price and the sentence above changed. Try the " +
      "other choices yourself.",
    spot: () => $("verdict-box"),
    enter: async () => { state.choices = { c1: "2" }; await load(); } },
  { text: "Last: how often the check was wrong on test differences it had never seen.", spot: () => $("test") },
];
let step = -1;

async function showStep(next) {
  step = next;
  const item = TOUR[step];
  if (item.enter) await item.enter();
  document.querySelectorAll(".spot").forEach((node) => node.classList.remove("spot"));
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-step").textContent = "Step " + (step + 1) + " of " + TOUR.length;
  $("tour-text").textContent = item.text;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
  $("tour-close").hidden = step === TOUR.length - 1;
  const target = item.spot();
  target.classList.add("spot");
  target.scrollIntoView({ block: "start" });
  $("tour-next").focus({ preventScroll: true });
}

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  document.querySelectorAll(".spot").forEach((node) => node.classList.remove("spot"));
}

$("tour-start").addEventListener("click", async () => {
  state = { fund: "heronsgate", run: false, choices: {} };
  await load();
  showStep(0);
});
$("tour-next").addEventListener("click", () => (step === TOUR.length - 1 ? endTour() : showStep(step + 1)));
$("tour-close").addEventListener("click", endTour);

load();
