"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const usd = (x) => "$" + Math.round(Math.abs(x)).toLocaleString("en-US");
const signed = (x) => (Math.round(x) > 0 ? "+" : Math.round(x) < 0 ? "−" : "") + usd(x);
const pct = (x) => Math.round(x * 100) + " percent";
const day = (iso, add = 0) => {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + add);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
};

let start = null;
let page = null;
let asked = 0;

async function get(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error("The server answered " + answer.status);
  return answer.json();
}

function table(head, rows, numeric = []) {
  const t = el("table");
  const tr = t.createTHead().insertRow();
  head.forEach((h, i) => tr.append(el("th", h, numeric.includes(i) ? "n" : "")));
  const body = t.createTBody();
  rows.forEach((row) => {
    const line = body.insertRow();
    row.forEach((cell, i) => line.append(el("td", String(cell), numeric.includes(i) ? "n" : "")));
  });
  const box = el("div", undefined, "scroll");
  box.append(t);
  return box;
}

function showRules(names, title) {
  const box = $("rule-box");
  box.replaceChildren(el("strong", "How " + title + " is counted"));
  names.forEach((name) => {
    const rule = start.rules[name];
    box.append(el("h3", rule.title), el("p", rule.says));
    const sql = el("details");
    sql.append(el("summary", "SQL that runs"), el("pre", rule.sql));
    box.append(sql);
  });
  const close = el("button", "Close", "quiet");
  close.type = "button";
  close.onclick = () => (box.hidden = true);
  box.append(close);
  box.hidden = false;
  box.scrollIntoView({ block: "nearest" });
}

function drawSteps() {
  const levels = [page.before];
  page.steps.forEach((s) => levels.push(levels[levels.length - 1] + s.usd));
  const lo = Math.min(...levels), hi = Math.max(...levels), pad = (hi - lo) * 0.08 || 1;
  const at = (x) => ((x - lo + pad) / (hi - lo + 2 * pad)) * 100;
  const line = (label, rules, amount, range, cls, from, to) => {
    const li = el("li", undefined, cls === "mark" ? "total" : "");
    const name = el("button", label, "name");
    name.type = "button";
    name.title = "Show the rule and its SQL";
    name.onclick = () => showRules(rules, '"' + label + '"');
    const track = el("span", undefined, "track");
    const bar = el("span", undefined, "bar " + cls);
    bar.style.left = at(Math.min(from, to)) + "%";
    if (cls !== "mark") bar.style.width = at(Math.max(from, to)) - at(Math.min(from, to)) + "%";
    track.append(bar);
    li.append(name, track, el("span", amount, "amount"), el("span", range, "range"));
    return li;
  };
  const items = [line("Earlier four weeks, as the reports add up", ["as_reports_add_up"], usd(page.before), "", "mark",
    page.before, page.before)];
  page.steps.forEach((s, i) => {
    // Steps that are empty in this month are left off; demand and the shelf always show.
    if (!s.usd && (s.key === "cannot")) return;
    const cls = s.key === "cannot" ? "open" : s.key === "rest" ? "rest" : s.usd < 0 ? "down" : "up";
    const range = s.low === null ? (s.key === "rest" ? "no cause found for this" : "see the note below")
      : "range " + signed(s.low) + " to " + signed(s.high);
    items.push(line(s.label[0].toUpperCase() + s.label.slice(1), s.rules, signed(s.usd), range, cls, levels[i], levels[i + 1]));
  });
  items.push(line("Last four weeks, as the reports add up", ["as_reports_add_up"], usd(page.after), "", "mark",
    page.after, page.after));
  $("steps").replaceChildren(...items);
}

function draw() {
  $("sentence").textContent = page.sentence;
  const t = page.totals;
  $("score").textContent = `On ${t.cases} cases with a known cause, this choice named the right one in ${t.right}, ` +
    `a wrong one in ${t.wrong}, and said it cannot tell in ${t.cannot} (${t.cannot_built_in} of those were built so that nobody could).`;
  drawSteps();
  $("cannot").replaceChildren(...page.cannot.map((c) => el("p",
    `Cannot be separated, ${signed(c.usd)}: ${c.why} (${c.products.join("; ")}). What would settle it: ${c.need}.`, "note")));
  $("actions").replaceChildren(...page.actions.map((a) => {
    const li = el("li");
    const step = page.steps.find((s) => s.key === a.step);
    li.append(el("b", usd(a.usd) + " "), el("span", step.label, "tag"), el("div", a.text));
    return li;
  }));
  $("csv").href = "/api/steps.csv?normal=" + page.normal;

  const caseRows = table(["Case", "What was done to the files", "Planted cause", "Named"],
    page.cases.map((c) => [c.id.slice(1), c.story, c.planted, c.said]));
  caseRows.querySelectorAll("tbody tr").forEach((tr, i) => {
    if (page.cases[i].outcome === "wrong") tr.cells[3].className = "wrong";
  });
  $("cases").replaceChildren(
    el("p", `Worst fault, an empty shelf called weak demand: ${t.shelf_called_demand} of ${t.shelf_cases} empty-shelf cases.`),
    table(["Normal week", "Right", "Wrong", "Cannot tell"],
      page.all_choices, [1, 2, 3]),
    el("p", `The list below is for the chosen one: ${page.normal_words}.`, "note"),
    el("p", `On the empty-shelf cases it answered, the planted lost sales lay inside the range in ${t.loss_inside} of ` +
      `${t.loss_tries}, and the amount was off by ${pct(t.loss_miss)} on average.`),
    caseRows);

  const e = page.errors;
  $("earned").replaceChildren(
    el("p", `Days that did have stock were hidden, estimated and compared with what really sold. ${e.block_tries} tries set ` +
      `the range and ${e.block_tries} others checked it. No bell curve is assumed.`),
    table(["Test", "Average error", "Truth inside the range (aim 90 percent)"], [
      ["2 to 6 days of a week hidden", pct(e.block_error), pct(e.block_inside)],
      ["A whole week hidden", pct(e.week_error), pct(e.week_inside)]], [1, 2]),
    el("p", "The range does not cover shoppers who took the other size or waited: that part is harder to measure. " +
      `This month is made up, so the truth is known: ${usd(page.planted_loss)} of sales were planted as lost in the last four weeks.`));

  $("orders").replaceChildren(el("p", "The steps are shown in a fixed order. Each is calculated by changing one thing at a " +
    "time: demand, then promotion, then price, then the shelf. Turning two of them gives:"),
    table(["Turned", "Step", "Fixed order", "Turned order", "Moves by"],
      page.orders.flatMap((o) => [
        [o.turn, o.first, signed(o.first_now), signed(o.first_usd), signed(o.first_usd - o.first_now)],
        [o.turn, o.second, signed(o.second_now), signed(o.second_usd), signed(o.second_usd - o.second_now)]]), [2, 3, 4]));

  $("counting").replaceChildren(
    table(["Store", "Change as the report shows it", "Change counted one way", "Difference"],
      page.stores.map((s) => {
        const shown = s.reported_after - s.reported_before, counted = s.counted_after - s.counted_before;
        return [s.store, signed(shown), signed(counted), signed(shown - counted)];
      }), [1, 2, 3]),
    el("p", `Video shop refunds still expected, taken off and marked not final: ${usd(page.to_come)}. The range of this step is a quarter of that, either way.`));

  $("products").replaceChildren(table(["Product", "Store", "Earlier", "Last", "Could not be bought", "Days short"],
    page.products.map((p) => [p.product, p.store, usd(p.before), usd(p.after),
      p.lost === null ? "cannot be separated" : usd(p.lost), p.empty_days]), [2, 3, 4, 5]));
}

async function choose(normal) {
  const mine = ++asked;
  const answer = await get("/api/explain?normal=" + encodeURIComponent(normal));
  if (mine !== asked) return; // a later choice or a reset has overtaken this one
  page = answer;
  document.querySelector(`input[name=normal][value="${page.normal}"]`).checked = true;
  $("rule-box").hidden = true;
  draw();
  $("result").hidden = false;
}

const TOUR = [
  ["Press “Explain the drop”. One sentence and the chart of causes appear.", "explain"],
  ["Change what counts as a normal week. The sentence, the steps and the actions move at once.", "normal"],
  ["Press the name of a step, such as “Could not be bought”, to read its rule and its SQL.", "steps"],
  ["Open “How often is it right?” to see all 60 cases, including the ones it gets wrong.", "cases-fold"],
];
let at = 0;

function tour(step) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  $("tour").hidden = step === null;
  if (step === null) return;
  at = step;
  const [text, target] = TOUR[step];
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  const node = $(target);
  node.classList.add("spot");
  if (!node.closest("[hidden]")) node.scrollIntoView({ block: "center" });
}

async function init() {
  start = await get("/api/start");
  $("choices").replaceChildren(...Object.entries(start.choices).map(([key, words]) => {
    const label = el("label");
    const input = el("input");
    input.type = "radio";
    input.name = "normal";
    input.value = key;
    input.checked = key === start.default;
    input.onchange = () => choose(key);
    label.append(input, " " + words);
    return label;
  }));
  $("periods").textContent = `${day(start.before_from)} to ${day(start.before_from, 27)}, then ${day(start.after_from)} to ` +
    `${day(start.after_from, 27)}. Sunday to Saturday in all three stores. Press a step's name for its rule.`;
  $("files").replaceChildren(...start.files.flatMap((f) => [
    el("p", `${f.store}: ${f.file}, ${f.rows.toLocaleString("en-US")} rows. First rows:`),
    table(f.columns, f.first)]));

  $("explain").onclick = async () => {
    await choose(document.querySelector("input[name=normal]:checked").value);
    $("sentence").scrollIntoView({ block: "start" });
  };
  $("reset").onclick = () => {
    asked++;
    page = null;
    tour(null);
    $("result").hidden = true;
    $("rule-box").hidden = true;
    document.querySelectorAll("details").forEach((d) => (d.open = false));
    document.querySelector(`input[name=normal][value="${start.default}"]`).checked = true;
    window.scrollTo(0, 0);
  };
  $("tour-start").onclick = () => tour(0);
  $("tour-close").onclick = () => tour(null);
  $("tour-next").onclick = async () => {
    if (at === TOUR.length - 1) return tour(null);
    if (!page) await choose(document.querySelector("input[name=normal]:checked").value);
    tour(at + 1);
  };
}

init().catch((error) => {
  $("result").hidden = false;
  $("sentence").textContent = "The page could not load its data: " + error.message + ". Reload to try again.";
});
