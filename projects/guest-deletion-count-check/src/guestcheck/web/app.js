"use strict";
const $ = (id) => document.getElementById(id);
const HINTS = {
  delete: "Her rows go everywhere. Tickets already reported for her show will fall.",
  code: "Her name and email become a code made from the email. The count holds. The code still ties her two orders together, and anyone with her email can make it again. California's privacy law lists a “unique pseudonym” as an identifier.",
  cut: "The sale stays with no name, order, seat or minute. The count holds. Price: she drops out of December's returning guests, and that cannot be rebuilt for her.",
};
let shown = null;
let turn = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function table(target, heads, rows) {
  const head = el("tr");
  heads.forEach((h) => head.append(el("th", h)));
  target.replaceChildren(head, ...rows.map((cells) => {
    const tr = el("tr");
    cells.forEach((c) => tr.append(el("td", String(c))));
    return tr;
  }));
}

async function ask(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) throw new Error("The check did not run. Press the button again.");
  return response.json();
}

function fail(error) {
  $("error").textContent = error.message;
  $("error").hidden = false;
}

async function start() {
  const data = await ask("/api/start");
  const r = data.request;
  $("who").textContent = `On Monday, ${r.received}, ${r.name} (${r.email}) asks: delete me. She bought 4 tickets in two orders for the show of Saturday, ${r.show}, and once had a free ticket. Her rows today:`;
  table($("rows"), ["Order", "Show", "Tickets", "Price", "Bought"],
    data.rows.map((x) => [x.order, x.show.replace(/, \d{4}$/, ""), x.tickets, x.price, x.bought]));
}

function answer(target, title, big, good, lines) {
  target.replaceChildren(el("h2", title), el("p", big, "big " + (good ? "good" : "bad")), ...lines.map((t) => el("p", t)));
}

function render(d) {
  const places = (n) => `${n} place${n === 1 ? "" : "s"}`;
  answer($("gone"), "Is she gone?", d.found ? `No. Still found in ${places(d.found)}.` : "Yes. Found in 0 places.", !d.found,
    [d.found ? "Anyone with her email can make her code again and find these rows."
      : "Checked after the next night's load, in every table."]);
  const moved = d.before.tickets - d.after.tickets;
  const lines = [`Returning guests in December (they had been to an earlier show): ${d.before.returning} before, ${d.after.returning} after.`,
    "Tickets sold means paid tickets, without refunded and free ones, counted on the day of the show."];
  answer($("number"), "Did a number move?",
    moved ? `Yes. Tickets sold fell by ${moved}.` : "No. Tickets sold held.", !moved,
    [`Show of December 12: ${d.before.tickets} before, ${d.after.tickets} after.`, ...lines]);

  const a = d.all;
  $("all").textContent = `All ${a.requests} requests: guests still found: ${a.found}. Show totals that moved: ${a.moved} of ${a.shows}. `
    + `Wrong person touched: ${a.wrong}. Left to a person: ${a.person}. Not verified, nothing deleted: ${a.unverified}. `
    + (a.misses.length ? `Missed against the outcomes written by hand: ${a.misses.join(", ")}.` : "Every outcome matches the one written by hand.");

  $("missing").replaceChildren();
  if (d.missing.length) {
    const box = el("div", undefined, "missing");
    box.append(el("h2", "Missing in the catalog"),
      el("p", "The catalog is the list of what each column holds. A search through every text column found her in columns it does not mark as personal data."));
    d.missing.forEach((m) => box.append(el("p", `${m.place}, column ${m.column}. Line to add in ${m.file}, table ${m.table}:`), el("pre", m.line)));
    $("missing").append(box);
  }

  $("places").replaceChildren(...d.places.map((p) => {
    const li = el("li");
    li.append(el("strong", p.label + (p.missing ? " (not in the catalog)" : "")),
      el("span", "Done: " + p.done), el("span", "Second look: " + p.second + ".", p.found ? "bad" : "good"));
    return li;
  }));

  const kept = [`A list of finished requests: keyed hashes (scrambled values made with a secret), no name. It stopped ${d.stopped} line with her email at the door the next night.`];
  if (d.kept.length) {
    const word = { day: (p) => `the day ${p}`, week: (p) => p, month: (p) => `only the month ${p}`, any: () => "no date" };
    kept.push("Sales with no tie to a guest, with show, price type, number of tickets and: "
      + d.kept.map((k) => `${k.tickets} tickets keep ${word[k.level](k.period)}`).join("; ")
      + ". Where fewer than five orders shared a day, the day was made coarser.");
  }
  $("kept").replaceChildren(...kept.map((t) => el("li", t)));

  table($("record-table"), ["Date", "Step", "What"], d.record.map((r) => [r.date, r.step, r.what]));
  $("csv").href = "/api/record.csv?choice=" + d.choice;
  $("sql-list").replaceChildren(...d.sql.map((s) => el("pre", s)));
}

async function go() {
  const mine = ++turn;
  const choice = $("choice").value;
  $("go").disabled = true;
  $("go").textContent = "Deleting and checking…";
  $("error").hidden = true;
  try {
    const data = await ask("/api/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ choice }) });
    if (mine !== turn) return;
    render(data);
    shown = data.choice;
    $("result").hidden = false;
    $("stale").hidden = shown === $("choice").value;
    $("answers").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    fail(error);
  } finally {
    if (mine === turn) {
      $("go").disabled = false;
      $("go").textContent = "Delete her and check";
    }
  }
}

function reset() {
  turn += 1;
  shown = null;
  $("choice").value = "delete";
  $("hint").textContent = HINTS.delete;
  $("result").hidden = true;
  $("error").hidden = true;
  $("go").disabled = false;
  $("go").textContent = "Delete her and check";
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  endTour();
  window.scrollTo(0, 0);
}

const STEPS = [
  ["request", "1 of 4. The request: a made-up guest wants to be deleted. These are her rows."],
  ["choice", "2 of 4. Pick what happens to her sales rows, then press “Delete her and check”."],
  ["answers", "3 of 4. Two answers, kept apart: is she gone, and did a number move? Change the choice and press again."],
  ["places-block", "4 of 4. Every place she stood. Below are the record for Legal and the SQL."],
];
let step = -1;

function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
}

async function showStep(n) {
  if (n >= STEPS.length) { endTour(); return; }
  if (n >= 2 && $("result").hidden) await go();
  endTour();
  step = n;
  const [id, text] = STEPS[n];
  $(id).classList.add("spot");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
  $("tour-text").textContent = text;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Close the tour" : "Next";
  $("tour").hidden = false;
}

$("go").addEventListener("click", go);
$("reset").addEventListener("click", reset);
$("choice").addEventListener("change", () => {
  $("hint").textContent = HINTS[$("choice").value];
  $("stale").hidden = !shown || shown === $("choice").value;
});
$("tour-start").addEventListener("click", () => showStep(0));
$("tour-next").addEventListener("click", () => showStep(step + 1));
$("choice").value = "delete";
$("hint").textContent = HINTS.delete;
start().catch(fail);
