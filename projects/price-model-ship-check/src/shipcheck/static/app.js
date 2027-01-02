"use strict";
const $ = (id) => document.getElementById(id);
const percent = (value) => `${value.toFixed(1)}%`;
const signed = (value) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(1)}%`;
const dollars = (value) => `$${Math.round(value).toLocaleString("en-US")}`;
const number = (value) => value.toLocaleString("en-US");
const day = (iso) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-US",
  { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
let checked = null; // the choice whose table is on screen

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function ask(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`answer ${response.status}`);
  return response.json();
}

function problem(text) {
  $("problem").textContent = text;
  $("problem").hidden = !text;
}

async function check() {
  const choice = $("choice").value;
  $("go").disabled = true;
  problem("");
  try {
    show(await ask(`/api/check?choice=${choice}`), choice);
  } catch {
    problem("The check did not answer. Press the button again.");
  } finally {
    $("go").disabled = false;
  }
}

function show(result, choice) {
  checked = choice;
  $("decision").textContent = result.decision;
  $("decision").className = result.ship ? "decision ship" : "decision";
  const all = result.overall;
  const trial = result.trial;
  $("trial").textContent = `In trials (sales of Nov 2 to 29, before the test weeks) the usual miss was `
    + `${trial.old.toFixed(2)}% for the old version and ${trial.new.toFixed(2)}% for the new one.`;
  $("average").textContent = `On all ${number(all.cars)} test cars it was ${all.old.toFixed(2)}% and `
    + `${all.new.toFixed(2)}%.`;
  const body = $("table").tBodies[0];
  body.replaceChildren(...result.rows.map(row));
  $("sql").textContent = result.sql; // :version is the choice in the menu
  const p = result.practice;
  $("count").textContent = `${p.releases} practice releases: going by the average alone ships `
    + `${p.average_ships_bad} of ${p.bad} bad ones. This check ships ${p.ships_bad}, and holds back `
    + `${p.holds_good} of ${p.good} good ones.`;
  $("result").hidden = false;
}

function row(data) {
  const tr = element("tr", undefined, "kind");
  tr.dataset.kind = data.kind;
  const name = element("td");
  const button = element("button", data.kind);
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  name.append(button, element("span", `${number(data.cars)} sold`, "sold"));
  const word = element("td");
  const look = { "no worse": "ok", worse: "bad", "too few to tell": "unsure" }[data.word];
  word.append(element("span", data.word, `word ${look}`));
  if (data.more) word.append(element("span", `about ${number(data.more)} more sales would settle it`, "more"));
  tr.append(name, element("td", percent(data.old), "num"), element("td", percent(data.new), "num"), word);
  tr.addEventListener("click", () => toggle(tr));
  return tr;
}

async function toggle(tr, keepOpen) {
  const open = tr.classList.contains("open");
  if (open && keepOpen) return;
  document.querySelectorAll("tr.opened").forEach((node) => node.remove());
  document.querySelectorAll("tr.kind").forEach((node) => {
    node.classList.remove("open");
    node.querySelector("button").setAttribute("aria-expanded", "false");
  });
  if (open) return;
  tr.classList.add("open");
  tr.querySelector("button").setAttribute("aria-expanded", "true");
  const detail = element("tr", undefined, "opened");
  const cell = element("td", "Opening one sold car…", "detail");
  cell.colSpan = 4;
  detail.append(cell);
  tr.after(detail);
  try {
    const data = await ask(`/api/car?choice=${checked}&kind=${encodeURIComponent(tr.dataset.kind)}`);
    cell.textContent = "";
    cell.append(...carDetail(data));
  } catch {
    cell.textContent = "This car did not load. Press the row again.";
  }
}

function carDetail(data) {
  const car = data.car;
  const notes = [["body_damage", "body"], ["mechanical_damage", "mechanical"], ["frame_damage", "frame"]]
    .filter(([key]) => car[key]).map(([, label]) => label);
  const title = element("p");
  title.append(element("strong", `One sold ${car.kind}, line ${car.model_line}`));
  const about = element("p", `${car.age_years} ${car.age_years === 1 ? "year" : "years"} old, ${number(car.miles)} miles, condition ${car.grade} of 5, `
    + `${car.drive} drive, ${car.region}, ${car.seller_type}, warning lights ${car.warning_lights ? "on" : "off"}, `
    + `${notes.length ? `damage notes: ${notes.join(", ")}` : "no damage notes"}. Sold ${day(car.sold_on)}.`,
    "small");
  const prices = element("div", undefined, "prices");
  for (const [label, value] of [["Old version says", data.old_price], ["New version says", data.new_price],
    ["Paid", data.paid]]) {
    const box = element("div");
    box.append(element("span", label), element("b", dollars(value)));
    prices.append(box);
  }
  const table = element("table");
  const head = element("tr");
  head.append(element("th", "What moved the price"), element("th", "Old", "num"), element("th", "New", "num"));
  const start = element("tr");
  start.append(element("td", "Starting price"), element("td", dollars(data.old_start), "num"),
    element("td", dollars(data.new_start), "num"));
  table.append(head, start, ...data.moved.map((moved) => {
    const tr = element("tr");
    tr.append(element("td", moved.input), element("td", signed(moved.old), "num"),
      element("td", signed(moved.new), "num"));
    return tr;
  }));
  const parts = [title, about, prices];
  if (data.sentence) parts.push(element("p", data.sentence, "says"));
  parts.push(table, element("p", "Each starting price, changed by each line in turn, gives that version's price. "
    + `This car was chosen by rule: of all ${car.kind}s sold, its gap between the two versions is the middle one.`,
    "small"));
  return parts;
}

// The tour: four steps that press the real controls. The last one closes it.
const STEPS = [
  ["Check the new version.", "Do it", async () => { $("choice").value = "1"; await check(); $("decision").scrollIntoView(); }],
  ["Open the electric car row.", "Do it", async () => {
    if (checked === null) await check();
    const tr = document.querySelector('tr[data-kind="electric car"]');
    await toggle(tr, true);
    tr.scrollIntoView();
  }],
  ["Choose the third way and check again.", "Do it", async () => {
    $("choice").value = "3"; await check(); $("decision").scrollIntoView();
  }],
  ["Read the 60 practice releases under the table.", "Show them and close", async () => $("practice").scrollIntoView()],
];
let step = 0;

function tour(at) {
  step = at;
  const open = at >= 0 && at < STEPS.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  $("tourstep").textContent = `Step ${at + 1} of ${STEPS.length}.`;
  $("tourtext").textContent = STEPS[at][0];
  $("tournext").textContent = STEPS[at][1];
}

async function next() {
  $("tournext").disabled = true;
  await STEPS[step][2]();
  $("tournext").disabled = false;
  tour(step + 1);
}

function reset() {
  checked = null;
  tour(-1);
  $("choice").value = "1";
  $("result").hidden = true;
  $("table").tBodies[0].replaceChildren();
  document.querySelector("details").open = false;
  problem("");
  window.scrollTo(0, 0);
}

$("form").addEventListener("submit", (event) => { event.preventDefault(); check(); });
$("reset").addEventListener("click", reset);
$("choice").addEventListener("change", () => problem(checked && $("choice").value !== checked
  ? "The answer below is still for your earlier choice. Press Check the new version." : ""));
$("tourstart").addEventListener("click", () => tour(0));
$("tournext").addEventListener("click", next);
$("tourclose").addEventListener("click", () => tour(-1));
window.addEventListener("pageshow", () => { $("choice").value = checked || "1"; });
ask("/api/facts").then((facts) => {
  $("facts").textContent = `${number(facts.cars)} cars sold after both were trained `
    + `(${day(facts.first).replace(", 2026", "")} to ${day(facts.last)})`;
}).catch(() => {});
