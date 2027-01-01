"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const HINTS = {
  2: "Step 1 of 3: choose “People are posting” and watch the cards and the count below it move.",
  3: "Step 2 of 3: on the first card, open “Test it with buyers”.",
  4: "Step 3 of 3: press “Copy the page for nine o’clock”, near the bottom.",
};
let checked = false, latest = null, step = 0, asked = 0;

function tour(next) {
  step = next;
  $("#tour").hidden = !HINTS[step];
  $("#tour span").textContent = HINTS[step] || "";
}

function curve(c) {
  const ns = "http://www.w3.org/2000/svg", w = 520, h = 110, pad = 8;
  const end = c.people.length - 1 + c.shelf_in_weeks + 1;
  const x = (i) => pad + (i / end) * (w - 2 * pad);
  // Both lines start at 1, their own first four weeks, so a flat line means nothing changed.
  const index = (values) => {
    const usual = values.slice(0, 4).reduce((a, b) => a + b, 0) / 4 || 1;
    return values.map((v) => v / usual);
  };
  const people = index(c.people), buying = index(c.buying);
  const top = Math.max(...people, ...buying, 2);
  const path = (values) => values
    .map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${(h - 18 - (v / top) * (h - 30)).toFixed(1)}`).join("");
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `People posting and store sales since ${c.first_week}, with the shelf day ${c.shelf_in_weeks} weeks after today`);
  const add = (tag, attrs, text) => {
    const n = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text) n.textContent = text;
    svg.append(n);
  };
  add("line", { x1: pad, x2: w - pad, y1: h - 18, y2: h - 18, stroke: "#ddd3c2" });
  add("path", { d: path(people), fill: "none", stroke: "#a8361b", "stroke-width": 2.5 });
  if (c.buying.length) add("path", { d: path(buying), fill: "none", stroke: "#1f5c99", "stroke-width": 2.5, "stroke-dasharray": "6 4" });
  const today = x(c.people.length), shelf = x(end);
  add("line", { x1: today, x2: today, y1: 10, y2: h - 18, stroke: "#5d564c", "stroke-dasharray": "2 3" });
  add("line", { x1: shelf, x2: shelf, y1: 10, y2: h - 18, stroke: "#1d1a16", "stroke-width": 2 });
  add("text", { x: today, y: h - 4, "font-size": 12, "text-anchor": "middle", fill: "#5d564c" }, "today");
  add("text", { x: shelf, y: h - 4, "font-size": 12, "text-anchor": "end", fill: "#1d1a16" }, "shelf day");
  return svg;
}

function line(label, text, when) {
  const li = el("li");
  li.append(el("b", label + ": "), document.createTextNode(text));
  if (when) li.append(el("span", when, "when"));
  return li;
}

function opener(title, ...children) {
  const d = el("details");
  d.append(el("summary", title), ...children);
  return d;
}

function card(c, n) {
  const box = el("article");
  box.append(el("h3", `${n}. ${c.name}`), el("p", c.does.text, "does"));
  const proof = el("ul", undefined, "lines");
  for (const e of c.evidence) proof.append(line(e.what, e.figure, e.when));
  const key = el("p", undefined, "key");
  key.append(el("i"), "people posting", el("i", undefined, "buy"), "people buying a related item in stores (each against its own first weeks)");
  const facts = el("ul", undefined, "lines");
  facts.append(
    line("Toy idea", c.toy.text, c.make),
    line("Cost to make and land", c.landed, "factory, tools, laboratory test, sea freight and import duty, for one piece"),
    line("Shop price", c.price),
    line("Stays with the maker", `${c.stays} a piece`),
    line("Earliest on the shelf", `${c.shelf}, ${c.weeks_to_shelf} weeks from today`, c.shelf_from),
    line("Still alive on that day", c.alive),
    line("Owner", `${c.owner}: ${c.step}`, `Aim: ${c.goal}.`));
  const table = el("table");
  for (const p of [...c.costs, { part: "cost to make and land", amount: c.landed },
    { part: "the shop pays the maker", amount: c.maker_gets }, { part: "stays with the maker", amount: c.stays }]) {
    const tr = el("tr");
    tr.append(el("td", p.part), el("td", p.amount));
    table.append(tr);
  }
  const scroll = el("div", undefined, "scroll");
  scroll.append(table);
  const posts = el("ul");
  for (const t of c.posts) posts.append(el("li", t));
  const buyers = opener("Test it with buyers",
    el("p", c.test), el("p", c.test_check),
    el("p", "Ask adults only. After Reserve the buyer reads at once that the toy does not exist yet and that nothing is charged."));
  buyers.addEventListener("toggle", () => { if (buyers.open && step === 3) tour(4); });
  box.append(proof, curve(c.curve), key, facts,
    opener("How the cost adds up", scroll, el("p", `First run: ${c.first_run} pieces. Every price is made up.`)),
    opener("Posts the two sentences rest on", posts),
    buyers);
  return box;
}

function show(p) {
  latest = p;
  $("#sentence").textContent = p.sentence;
  $("#date").textContent = `The page for ${p.date}`;
  for (const id of ["#sentence", "#date", "#result"]) $(id).hidden = false;
  $("#counted").replaceChildren(el("p", p.counted), el("p", p.late));
  $("#cards").replaceChildren(...p.cards.map((c, i) => card(c, i + 1)));
  for (const [id, text] of [["#empty", p.empty], ["#more", p.more]]) {
    $(id).textContent = text || "";
    $(id).hidden = !text;
  }
  $("#loud").replaceChildren(...p.loud.map((x) => {
    const box = el("div"), h = el("h3");
    h.append(el("s", x.name));
    box.append(h, el("p", `Only loud: ${x.reason}`));
    return box;
  }));
  $("#waiting summary").textContent = `${p.waiting.length} need more time: why`;
  $("#waiting ul").replaceChildren(...p.waiting.map((x) => line(x.name, x.reason)));
  $("#model").textContent = p.model_note;
  $("#text").value = p.text;
  $("#text").hidden = true;
  $("#copied").textContent = "";
}

async function run() {
  const mine = ++asked;
  const level = document.querySelector("input[name=level]:checked").value;
  $("#error").hidden = true;
  $("#check").disabled = true;
  try {
    const reply = await fetch(`/api/check?level=${level}`);
    if (!reply.ok) throw new Error(String(reply.status));
    const page = await reply.json();
    if (mine !== asked) return;
    show(page);
    if (!checked) { checked = true; tour(2); }
  } catch {
    $("#error").textContent = "The page could not be made just now. Press the button again.";
    $("#error").hidden = false;
  } finally {
    if (mine === asked) $("#check").disabled = false;
  }
}

$("#check").addEventListener("click", run);
$("#choice").addEventListener("change", (e) => {
  if (!checked) return;
  run();
  if (step === 2 && e.target.value === "1") tour(3);
});
$("#copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(latest.text);
    $("#copied").textContent = "Copied. Nothing was sent.";
  } catch {
    $("#text").hidden = false;
    $("#text").select();
    $("#copied").textContent = "Select the text below and copy it. Nothing was sent.";
  }
  if (step === 4) tour(0);
});
$("#skip").addEventListener("click", () => tour(0));
$("#reset").addEventListener("click", () => {
  asked++;
  checked = false;
  latest = null;
  tour(0);
  for (const id of ["#sentence", "#date", "#result", "#error"]) $(id).hidden = true;
  $("#check").disabled = false;
  $("input[name=level][value='3']").checked = true;
  $("#waiting").open = false;
  window.scrollTo(0, 0);
});
