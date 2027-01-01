"use strict";
const $ = (id) => document.getElementById(id);
const PIXELS_PER_DAY = 70;
let story = null, result = null, counted = null, allowed = 3, open = null, tourStop = -1, asked = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function get(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("The server did not answer. Press the button again.");
  return response.json();
}

function fail(error) {
  $("error").textContent = error.message || "Something failed. Press the button again.";
  $("error").hidden = false;
}

async function check(next, before) {
  const mine = ++asked;
  const url = `/api/check?allowed=${next}` + (before ? `&before=${before}` : "");
  const [answer, table] = await Promise.all([get(url), counted || get("/api/count")]);
  if (mine !== asked) return;
  result = answer;
  counted = table;
  allowed = next;
  $("error").hidden = true;
  draw();
}

function draw() {
  $("result").hidden = false;
  $("reset").hidden = false;
  $("headline").textContent = result.headline;
  $("moved").textContent = result.moved;
  $("moved").hidden = !result.moved;
  document.querySelector(`input[value="${allowed}"]`).checked = true;
  $("hours").textContent = result.hours.toFixed(1);
  $("days").textContent = result.wait_days.toFixed(1);
  drawLanes();
  drawCount();
  light();
}

function drawLanes() {
  const lanes = $("lanes");
  lanes.replaceChildren();
  const people = [...new Set(result.steps.map((s) => s.person))];
  people.forEach((name, i) => {
    const head = el("div", name, "lane-name");
    head.style.gridColumn = i + 1;
    lanes.append(head);
  });
  for (const step of result.steps) {
    const gap = el("div", undefined, "gap");
    gap.style.height = `${Math.max(22, Math.round(step.wait_days * PIXELS_PER_DAY))}px`;
    gap.append(el("span", `waits ${step.wait_days.toFixed(1)} days`));
    const cell = el("div", undefined, "cell");
    cell.style.gridColumn = people.indexOf(step.person) + 1;
    const box = el("button", undefined, `step ${step.answer}`);
    box.type = "button";
    box.dataset.step = step.id;
    box.setAttribute("aria-expanded", String(open === step.id));
    box.append(el("span", step.person, "who"), el("span", step.name), el("span", step.word, "word"),
      el("span", `${step.minutes} min hands-on`, "hands"));
    box.addEventListener("click", () => { open = open === step.id ? null : step.id; drawLanes(); light(); });
    cell.append(box);
    lanes.append(gap, cell);
    if (open === step.id) lanes.append(detail(step));
  }
}

function ruleBox(lines) {
  const box = el("div", undefined, "rulebox");
  lines.forEach((line) => box.append(el("p", line)));
  return box;
}

const ofText = (pair) => `${pair[0]} of ${pair[1]}`;

function proof(step) {
  const out = [];
  const add = (title, node) => out.push(el("h4", title), node);
  const scores = (rows) => {
    const list = el("ul");
    rows.forEach((row) => list.append(el("li", row)));
    return list;
  };
  if (step.answer === "rule" || step.answer === "rule_part") {
    add("The rule", ruleBox(step.lines));
    const rows = step.changed
      ? [`Newer items it did not learn from: repeats ${ofText(step.score)}.`,
         `All ${step.common[1]} newer items: repeats ${step.score_all} of ${step.common[1]}.`]
      : [`Older items it learned from: repeats ${ofText(step.score_older)}.`,
         `Newer items it never saw: repeats ${ofText(step.score)}.`];
    rows.push(`Always answering “${step.common_answer}” on the newer items: ${ofText(step.common)}.`);
    add("Its score", scores(rows));
  }
  if (step.changed) {
    add(`The rule before ${step.changed.date}`, ruleBox(step.changed.older_lines));
    if (step.answer === "redesign") add("The rule since then", ruleBox(step.lines));
  }
  if (step.pair) {
    const pair = el("div", undefined, "items");
    for (const item of step.pair) {
      const card = el("div");
      card.append(el("p", `${item.category}, ${item.value_usd.toLocaleString("en-US")} dollars, quantity ${item.quantity}, ` +
        `${item.age_years} years old, powers on: ${item.powers_on}`),
        el("p", `Seller's note: “${item.note}”`), el("p", `Decided: ${item.decision}`, "word"));
      pair.append(card);
    }
    add("Same form, different note, different decision", pair);
  }
  if (step.answer !== "rule" && step.answer !== "rule_part" && step.answer !== "leave") {
    const rows = [`Best short rule from the older items, on the newer ones: ${ofText(step.score)}.`,
      `Always answering “${step.common_answer}”: ${ofText(step.common)}.`,
      `Double-checked by a second person: ${step.doubles[0]} of ${step.doubles[1]} differ.`];
    add("What was measured", scores(rows));
  }
  if (step.reason_words) {
    out.push(el("p", `People wrote about ${step.reason_words} words of reasons each time here. ` +
      "Long reasons do not make it agent work."));
    out.push(el("p", "Sealed bid: each buyer bids once, unseen by the others. Pallet sale: goods sold stacked on a pallet.", "small"));
  }
  return out;
}

function detail(step) {
  const box = el("div", undefined, "detail");
  box.id = "detail";
  box.append(el("h3", `${step.name}: ${step.word}`));
  step.why.forEach((line) => box.append(el("p", line)));
  box.append(...proof(step));
  if (step.answer === "rule") {
    const link = el("a", "Download for the developer (rule, 200 test cases, build notes)", "download");
    link.href = `/api/step/${step.id}/package.zip?allowed=${allowed}`;
    box.append(link, el("p", "Power Platform does not run here; this is the definition for the developer, " +
      "not a package that can be imported with one click.", "small"));
  } else {
    box.append(el("p", "No download: only a step answered “A rule” has one.", "small"));
  }
  return box;
}

function drawCount() {
  const table = $("count");
  const head = ["", `Sorted right (of ${counted.steps})`, "Agent advised where a rule does it",
    "Rule advised where text must be read", "“Cannot tell yet”"];
  const line = (cells, tag) => {
    const tr = el("tr");
    cells.forEach((c, i) => tr.append(el(i === 0 && tag === "td" ? "th" : tag, String(c))));
    return tr;
  };
  table.replaceChildren(line(head, "th"), ...counted.rows.map((r) =>
    line([r.name, r.right, r.agent_where_rule, r.rule_where_text, r.cannot], "td")));
  const [usual, ours] = counted.rows;
  const kind = { rule: "a rule", agent: "an AI agent", redesign: "a redesign", leave: "leave it", cannot: "cannot tell yet" };
  const miss = counted.misses.find((m) => m.truth === "rule" && m.answer === "agent") || counted.misses[0];
  const notes = $("count-notes");
  notes.replaceChildren(
    el("p", "The usual checklist: free text in the input and judgment words in the description means an agent, otherwise a rule. " +
      "It was also given the pay-back sum. It has no way to answer “redesign”.", "small"),
    el("p", `On the 20 steps that truly are a rule or an agent: checklist ${usual.right_rule_or_agent} right, ` +
      `this check ${ours.right_rule_or_agent}.`),
    el("p", `This check missed ${counted.misses.length} of ${counted.steps}. One of them: “${miss.step}” was made as ` +
      `${kind[miss.truth]} and got “${kind[miss.answer]}”, with ${miss.slips} in 100 plain slips mixed in.`));
}

function drawReading() {
  $("read-by").textContent = `Recorded answers of a Claude model (${story.reading.model}, ${story.reading.date}), ` +
    "made once while building. Code checks each against the text and the record. No model runs while you use this page.";
  $("reading").replaceChildren(...story.reading.steps.map((s) => {
    const li = el("li", `${s.who}: ${s.what}. `);
    li.append(el("span", `“${s.sentence}”`, "small"));
    return li;
  }));
}

const STOPS = [
  { text: "1 of 4. One button tests all seven steps on the past items.", action: "Press it",
    lit: () => $("go"), run: () => check(allowed) },
  { text: "2 of 4. Many would want an AI agent to pick the sales channel. Open that step.", action: "Open it",
    lit: () => document.querySelector('[data-step="channel"]'), run: () => { open = "channel"; drawLanes(); } },
  { text: "3 of 4. A few plain lines repeat the decisions people made, on items the rule never saw.", action: "Next",
    lit: () => document.querySelector("#detail .rulebox"), run: () => {} },
  { text: "4 of 4. Allow only 1 wrong in 100 and watch the answer move. The sentence on top says what changed.",
    action: "Choose 1 and close", lit: () => $("allowed"), run: () => check(1, allowed) },
];

function light() {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  if (tourStop < 0) return;
  const target = STOPS[tourStop].lit();
  if (target) target.classList.add("lit");
}

function showStop(n) {
  tourStop = n;
  $("tour").hidden = n < 0;
  document.body.classList.toggle("touring", n >= 0);
  if (n >= 0) {
    $("tour-text").textContent = STOPS[n].text;
    $("tour-next").textContent = STOPS[n].action;
  }
  light();
  const target = n >= 0 && STOPS[n].lit();
  if (target) target.scrollIntoView({ block: "center", behavior: "smooth" });
}

$("tour-start").addEventListener("click", () => { reset(); showStop(0); });
$("tour-close").addEventListener("click", () => showStop(-1));
$("tour-next").addEventListener("click", async () => {
  const button = $("tour-next");
  button.disabled = true;
  try {
    await STOPS[tourStop].run();
    const last = tourStop === STOPS.length - 1;
    showStop(last ? -1 : tourStop + 1);
    if (last) $("headline").scrollIntoView({ behavior: "smooth" });
  } catch (error) { fail(error); } finally { button.disabled = false; }
});

function reset() {
  asked += 1;
  result = null;
  open = null;
  allowed = 3;
  $("reset").hidden = true;
  $("result").hidden = true;
  $("error").hidden = true;
  document.querySelector('input[value="3"]').checked = true;
  $("story").classList.add("clamp");
  fit();
  showStop(-1);
  window.scrollTo(0, 0);
}

function fit() {
  const box = $("story");
  const clamped = box.classList.contains("clamp");
  $("more").textContent = clamped ? "show all" : "show less";
  $("more").hidden = clamped && box.scrollHeight <= box.clientHeight + 2;
}

$("reset").addEventListener("click", reset);
$("go").addEventListener("click", async () => {
  try {
    await check(allowed);
    if (tourStop === 0) showStop(1);
    else $("headline").scrollIntoView({ behavior: "smooth" });
  } catch (error) { fail(error); }
});
$("more").addEventListener("click", () => { $("story").classList.toggle("clamp"); fit(); });
$("allowed").addEventListener("change", (event) => {
  check(Number(event.target.value), allowed).catch(fail);
});
window.addEventListener("resize", fit);

get("/api/story").then((data) => {
  story = data;
  $("story").textContent = data.text;
  drawReading();
  fit();
}).catch(fail);
