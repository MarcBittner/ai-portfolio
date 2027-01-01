"use strict";
const $ = (id) => document.getElementById(id);
const dollars = (cents) => "$" + Math.round(cents / 100).toLocaleString("en-US");
const exact = (cents) => "$" + (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = (n) => Math.round(n).toLocaleString("en-US");
const many = (n, one, more) => `${num(n)} ${n === 1 ? one : more}`;

let answers = [];      // [key, answer] in the order given; kept in the address, nowhere else
let data = null;
let titles = {};       // what each answered question was about
let openRow = null;
let showAll = false;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "onclick") node.onclick = v;
    else if (v !== false && v !== null && v !== undefined) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

function remember() {
  history.replaceState(null, "", data ? "#" + encodeURIComponent(JSON.stringify(answers)) : location.pathname);
}

async function run(next) {
  $("status").textContent = "Working through the three lists…";
  document.querySelectorAll("#result button, #go").forEach((b) => (b.disabled = true));
  try {
    const response = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers: Object.fromEntries(next) }) });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    data = body;
    answers = next;
    $("status").textContent = "";
    remember();
    draw();
  } catch (error) {
    $("status").textContent = (error.message || "The server did not answer.") + " Nothing was changed. Press again.";
    if (data) draw();
  } finally {
    $("go").disabled = false;
  }
}

function lineCard(x) {
  const unit = x.unit.split("/")[0];
  return el("div", { class: "line" },
    el("div", {}, el("span", { class: "firm" }, x.firm), `, part number ${x.part_number}`),
    el("code", {}, x.description),
    el("p", { class: "facts" },
      `${exact(x.price_cents)} per ${x.unit}` + (x.pack_size ? `, pack size ${x.pack_size}` : "") +
      ` · ${num(x.on_shelf)} ${unit} on the shelf · ${num(x.used)} ${unit} used in 13 weeks` +
      ` · barcode ${x.barcode || "none"}`));
}

function drawQuestion() {
  const open = data.questions.filter((q) => !q.answer || q.answer === "cannot");
  const q = open.find((x) => x.answer !== "cannot");
  const box = $("question");
  if (!q) {
    box.replaceChildren(el("p", {}, open.length
      ? `You could not tell on the ${many(open.length, "question", "questions")} left. Take one back below to look again.`
      : "No open question has money on it."));
    return;
  }
  const words = [];
  if (q.both.length) words.push(el("p", {}, el("b", {}, "Both: "), q.both.join(", ") + "."));
  if (q.differs.length) words.push(el("p", { class: "differs" }, "Differ: " + q.differs.join("; ") + "."));
  if (q.unsaid.length) words.push(el("p", { class: "differs" }, q.unsaid.join(" ")));
  box.replaceChildren(
    el("p", { class: "money" }, `${dollars(q.money)} hangs on this. ${q.title}`),
    el("div", { class: "row" }, ...q.options.map((o) => el("button", {
      class: o.id === "cannot" ? "" : "primary", disabled: !o.allowed, "data-answer": o.id,
      onclick: () => { titles[q.key] = { title: q.title, lines: q.lines, options: q.options };
        run([...answers, [q.key, o.id]]); } }, o.label))),
    ...q.options.filter((o) => !o.allowed).map((o) => el("p", { class: "why" }, `${o.label}: ${o.why}`)),
    el("div", { class: "pair" }, ...q.lines.map(lineCard)),
    ...words,
    el("p", { class: "small" }, q.proof + " Fixed rules, no AI."),
    el("p", { class: "small" }, "In the lists EA means one piece, CS a case and BX a box."),
    ...nextUp(open.filter((x) => x !== q && x.answer !== "cannot").slice(0, 4)));
}

function nextUp(rest) {
  if (!rest.length) return [];
  return [el("p", {}, el("b", {}, "Next in line")),
    el("ol", { class: "small" }, ...rest.map((x) => el("li", {},
      `${dollars(x.money)}: ${x.lines.map((l) => `${l.firm} ${l.part_number}`).join(" and ")}`)))];
}

function drawSaid() {
  if (!answers.length) { $("said").replaceChildren(); return; }
  const items = [...answers].reverse().map(([key, answer]) => {
    const q = data.questions.find((x) => x.key === key) || titles[key];
    const about = q ? q.lines.map((l) => `${l.firm} ${l.part_number}`).join(" and ") : "an earlier question";
    const label = q && q.options.find((o) => o.id === answer);
    return el("li", {}, el("span", {}, `${about}: ${label ? label.label : "answered"}`),
      el("button", { "data-back": "", onclick: () => run(answers.filter(([k]) => k !== key)) }, "Take back"));
  });
  $("said").replaceChildren(el("h2", {}, "Your answers"), el("ul", {}, ...items));
}

function detail(p) {
  const head = ["Firm and part number", "As typed", "On shelf", "Used, 13 weeks", "Sold last month", "Planned purchase",
    "Can wait"];
  const rows = p.members.map((m) => el("tr", {},
    el("td", {}, `${m.firm} ${m.part_number}`), el("td", {}, m.description),
    ...(m.size === null
      ? [el("td", { colspan: "5", class: "wide" }, "No sure case size, so this line stays out of the dollars.")]
      : [el("td", { class: "num" }, num(m.shelf)), el("td", { class: "num" }, num(m.used_pieces)),
        el("td", { class: "num" }, num(m.sold_pieces)),
        el("td", { class: "num" }, `${num(m.missing)} · ${dollars(m.bought)}`),
        el("td", { class: "num" }, `${num(m.covered)} · ${dollars(m.saved)}`)])));
  rows.forEach((row) => [...row.children].forEach((cell, i) => {
    if (!cell.classList.contains("wide")) cell.setAttribute("data-label", head[i]);
  }));
  return el("tr", { class: "detail" }, el("td", { colspan: "3" },
    el("div", { class: "inner" },
      el("ul", {}, ...p.reasons.map((r) => el("li", {}, r))),
      el("div", { class: "scroll" }, el("table", {},
        el("thead", {}, el("tr", {}, ...head.map((h) => el("th", {}, h)))), el("tbody", {}, ...rows))),
      el("p", { class: "small" }, "All counts are single pieces. Fixed rules, no AI."))));
}

function drawProducts() {
  const shown = showAll ? data.products : data.products.slice(0, 10);
  const rows = [];
  for (const p of shown) {
    rows.push(el("tr", {},
      el("td", {}, el("button", { "aria-expanded": String(openRow === p.id), onclick: () => {
        openRow = openRow === p.id ? null : p.id; drawProducts(); } }, p.name)),
      el("td", { class: "num" }, num(p.pieces)), el("td", { class: "num" }, dollars(p.saved))));
    if (openRow === p.id) rows.push(detail(p));
  }
  $("products").replaceChildren(...rows);
  $("more").hidden = data.products.length <= 10;
  $("more").textContent = showAll ? "Show the first 10" : `Show all ${data.products.length}`;
}

function listText() {
  const rows = [["Product", "Old numbers", "Pieces that can wait", "Dollars that can wait"]];
  for (const p of data.products)
    rows.push([p.name, p.id, p.pieces, Math.round(p.saved / 100)]);
  return rows.map((r) => r.join("\t")).join("\n");
}

function drawCount() {
  const c = data.count, s = data.settle;
  const kinds = (k) => Object.entries(k).map(([name, n]) => `${n} ${name}`).join(", ") || "none";
  const figure = (n, text) => el("tr", {}, el("td", { class: "num" }, num(n)), el("td", {}, text));
  $("count").replaceChildren(
    el("p", {}, `The lists are made up, so the right answers are known. The rules' words and limits were set on half of ` +
      `the products. These figures are from the other half: ${num(c.products)} products, ${num(c.lines)} lines, ` +
      `${num(c.same_pairs)} pairs of lines that are the same. One fix to the price check was made after looking at all ` +
      `lines, without the right answers. These figures do not change with your answers.`),
    el("div", { class: "scroll" }, el("table", {}, el("tbody", {},
      figure(c.joined, "pairs joined by the rules alone"),
      figure(c.asked, "pairs asked about"),
      figure(c.missed.total, `pairs missed, so we buy too much: ${kinds(c.missed.kinds)}`),
      figure(c.wrong.total, `pairs joined WRONGLY, so something a hospital needs may not be ordered: ${kinds(c.wrong.kinds)}`)))),
    el("p", {}, s.by_money
      ? `Four fifths of the money that hangs on open questions is settled by ${num(s.by_money)} questions asked in this ` +
        `order, and by ${num(s.by_list)} asked in the order of the lists (${num(s.total)} questions in all).`
      : "No money hangs on a question."));
}

function draw() {
  $("start").hidden = true;
  $("result").hidden = false;
  document.querySelectorAll("#result button").forEach((b) => (b.disabled = false));
  const open = data.questions.filter((q) => !q.answer || q.answer === "cannot").length;
  $("sentence").replaceChildren(el("b", {}, dollars(data.can_wait)),
    " of this month's purchase can wait: the goods lie on the shelf of another of our firms.");
  $("upto").replaceChildren("It may be up to ", el("b", {}, dollars(data.up_to)), `. ${many(open, "question is", "questions are")} open.` +
    (data.without_money ? ` ${num(data.without_money)} more have no money on them this month.` : ""));
  drawQuestion();
  drawSaid();
  const e = data.example;
  $("example").textContent = e
    ? `${e.name}: ${e.short_firm} (${e.short_number}) would buy ${num(e.missing)} pieces; ${e.spare_firm} ` +
      `(${e.spare_number}) has ${num(e.spare)} more than it needs. ${num(e.pieces)} pieces × ` +
      `$${(e.price_cents / e.size / 100).toFixed(2)} = ${dollars(e.saved)} can wait.`
    : "No product has one firm short and one firm with pieces to spare.";
  drawProducts();
  drawCount();
  const c = data.check;
  $("check").className = "check" + (c.ok ? "" : " bad");
  $("check").textContent = (c.ok ? "Check: " : "Check FAILED: ") +
    `${num(c.pieces_before)} pieces and ${exact(c.cents_before)} on the shelf before, ` +
    `${num(c.pieces_after)} and ${exact(c.cents_after)} after. ${num(c.numbers)} old numbers, each in one product.`;
  $("left").textContent = `${many(data.left_out, "line has", "lines have")} no sure case size and stay out of the dollars ` +
    `and out of the piece count (their shelf dollars are in the check). This month's purchase as listed: ${dollars(data.purchase)}.`;
  $("took").textContent = `Worked out just now from the lists in ${(data.ms / 1000).toFixed(1)} seconds.`;
}

async function showWorkings() {
  if (!$("workings").open || $("how").childElementCount) return;
  try {
    const w = await (await fetch("/api/workings")).json();
    $("how").replaceChildren(
      el("p", {}, `Fixed rules, no AI. Each description is read for the kind of product and for: ${w.properties.join(", ")}.`),
      el("p", {}, "A difference in one of these keeps two lines apart. The same valid barcode, or a firm's relabel " +
        "record, joins them. Without either, both lines must say the same things. Where one is silent, you are asked, " +
        `only about each line's ${w.limits.nearest} nearest per firm with at most ${w.limits.unsaid} silent points. ` +
        `A price per piece ${w.limits.price} times another raises a question about the case size.`),
      el("p", { class: "small" }, "Reading, grouping and the range are Python. Pieces, joining, the purchase sum and the " +
        "check are these SQL files, run on every press:"),
      ...w.sql.flatMap((f) => [el("h2", {}, f.name), el("pre", {}, f.text)]),
      el("p", { class: "small" }, "Kinds of product the rules can read: " + w.kinds.join(", ") + "."));
  } catch {
    $("how").replaceChildren(el("p", {}, "The files could not be loaded. Close and open this again."));
    $("workings").open = false;
  }
}

const TOUR = [
  ["answer", "This is what to tell purchasing today: the first figure counts only what the rules and your answers have joined, the second is the most it could be."],
  ["ask", "Answer the top question. Both figures move at once and the next question comes up."],
  ["copylist", "This is the list to send. Press a product to see each firm's number and why they were joined."],
  ["closed", "This line checks that joining lost no piece and no dollar."],
];
let step = -1;
function tour(next) {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  step = next < TOUR.length ? next : -1;
  $("tour").hidden = step < 0;
  document.body.classList.toggle("touring", step >= 0);
  if (step < 0) return;
  const [id, text] = TOUR[step];
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close the tour" : "Next";
}

$("go").onclick = () => run([]);
$("reset").onclick = () => {
  tour(TOUR.length);
  answers = []; data = null; titles = {}; openRow = null; showAll = false;
  $("result").hidden = true;
  $("start").hidden = false;
  $("status").textContent = "";
  $("copied").textContent = "";
  $("workings").open = false;
  remember();
  scrollTo(0, 0);
};
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
$("more").onclick = () => { showAll = !showAll; drawProducts(); };
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(listText());
    $("copied").textContent = `${data.products.length} products copied. Paste them into a sheet.`;
  } catch {
    $("copied").textContent = "This browser does not allow copying. Select the table instead.";
  }
};
$("workings").addEventListener("toggle", showWorkings);

if (location.hash.length > 1) {
  try {
    const kept = JSON.parse(decodeURIComponent(location.hash.slice(1)));
    if (Array.isArray(kept) && kept.every((e) => Array.isArray(e) && e.length === 2)) run(kept);
  } catch {
    history.replaceState(null, "", location.pathname);
  }
}
