"use strict";

const $ = (id) => document.getElementById(id);
let current = null;
let asked = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function load(done) {
  const mine = ++asked;
  $("error").hidden = true;
  $("check").disabled = true;
  $("check").textContent = "Checking…";
  try {
    const response = await fetch("/api/check?done=" + encodeURIComponent(done));
    if (!response.ok) throw new Error(String(response.status));
    const result = await response.json();
    // A later choice or a reset wins over an answer that arrives late.
    if (mine !== asked) return false;
    render(result);
    return true;
  } catch (e) {
    if (mine === asked) {
      $("error").textContent = "The check did not answer. Press Check the pilot again.";
      $("error").hidden = false;
      $("result").hidden = true;
    }
    return false;
  } finally {
    if (mine === asked) {
      $("check").disabled = false;
      $("check").textContent = "Check the pilot";
    }
  }
}

const COLUMNS = [
  ["shipped", "Shipped within 14 days"],
  ["median", "Middle days to first shipment"],
  ["open", "Still open"],
  ["cost", "Cost per case"],
  ["back", "Sent back by day 14"],
];

function tableRow(row) {
  const tr = el("tr", undefined, row.kind || "overall");
  const name = el("th");
  name.scope = "row";
  name.append(el("span", row.group));
  if (row.meaning) name.append(el("small", row.meaning));
  const answer = el("td", undefined, "answer");
  if (row.answer) answer.append(el("span", row.sign + " " + row.answer, "badge " + row.kind));
  tr.append(name, answer);
  for (const [key, label] of COLUMNS) {
    const td = el("td");
    td.dataset.label = label;
    const pair = el("span");
    pair.append(el("span", row.today[key], "before"), el("span", " → "), el("b", row.pilot[key]));
    td.append(pair);
    tr.append(td);
  }
  return tr;
}

function render(result) {
  current = result;
  $("done").value = result.done;
  $("sentence").textContent = result.sentence;
  $("team").textContent = result.team;
  $("money").textContent = result.money;
  $("more").textContent = result.more;
  $("more").hidden = !result.more;
  $("csv").href = "/api/groups.csv?done=" + result.done;

  $("groups").tBodies[0].replaceChildren(...result.rows.map(tableRow), tableRow(result.overall));
  $("count").replaceChildren(...result.count.map((line) => el("p", line)));

  $("steps").hidden = !result.steps;
  if (result.steps) {
    $("steps-title").textContent = result.steps.title;
    $("steps-text").textContent = result.steps.text;
    $("steps-note").textContent = result.steps.note;
    $("steps-rows").replaceChildren(...["today", "pilot"].map((arm) => {
      const box = el("div", undefined, "steprow");
      box.append(el("h3", arm === "today" ? "Today" : "Pilot"));
      const list = el("ol");
      for (const step of result.steps.steps) {
        const grown = arm === "pilot" && step.grown;
        const item = el("li", undefined, grown ? "grown" : "");
        item.append(el("span", step.name), el("b", step[arm]));
        if (grown) item.append(el("em", "▲ grew"));
        list.append(item);
      }
      box.append(list);
      return box;
    }));
  }

  $("points").querySelector("ul").replaceChildren(...result.points.map((point) => {
    const li = el("li", point.text + " ");
    li.append(el("span", point.owner + " · " + point.date, "owner"));
    return li;
  }));

  $("summary-title").textContent = result.summary.title;
  const parts = [];
  for (const section of result.summary.sections) {
    const list = el("ul");
    list.append(...section.lines.map((line) => el("li", line)));
    parts.push(el("h3", section.head), list);
  }
  parts.push(el("p", result.summary.foot, "small"));
  $("summary-body").replaceChildren(...parts);
  $("copied").textContent = "";
  $("result").hidden = false;
}

function summaryText() {
  const s = current.summary;
  const blocks = s.sections.map((x) => x.head + "\n" + x.lines.map((l) => "- " + l).join("\n"));
  return [s.title, ...blocks, s.foot].join("\n\n");
}

function show(id) {
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
}

async function choose(done, target) {
  if (await load(done)) show(target);
}

$("check").addEventListener("click", () => choose("nothing", "answer"));
$("done").addEventListener("change", () => load($("done").value));
$("print").addEventListener("click", () => window.print());
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(summaryText());
    $("copied").textContent = "Copied.";
  } catch (e) {
    window.getSelection().selectAllChildren($("summary-body"));
    $("copied").textContent = "Copying is blocked here. The text is selected: copy it from the menu.";
  }
});
$("reset").addEventListener("click", () => {
  asked++;
  current = null;
  $("check").disabled = false;
  $("check").textContent = "Check the pilot";
  $("done").value = "nothing";
  $("result").hidden = true;
  $("error").hidden = true;
  endTour();
  window.scrollTo(0, 0);
});

const TOUR = [
  ["Check the pilot and read the answer at the top.", "Check the pilot", () => choose("nothing", "answer")],
  ["One group waits. See which step grew for its patients.", "Show the steps", async () => {
    if (!current || current.done !== "nothing") await load("nothing");
    if (current) show("steps");
  }],
  ["Suppose the evening team finishes its training. The money changes, the held group does not.",
    "Choose the training", () => choose("training", "answer")],
  ["Suppose a person checks the income papers. Read how many cases are still missing.",
    "Choose the check", () => choose("income", "answer")],
];
let step = 0;
let tourDone = false;

function drawTour() {
  $("tour-count").textContent = "Step " + (step + 1) + " of " + TOUR.length + ".";
  $("tour-text").textContent = tourDone ? "That is the whole tour." : TOUR[step][0];
  $("tour-next").textContent = tourDone ? "Close" : TOUR[step][1];
  $("tour").hidden = false;
  document.body.classList.add("touring");
}

function endTour() {
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  step = 0;
  tourDone = false;
}

$("tour-start").addEventListener("click", () => {
  step = 0;
  tourDone = false;
  drawTour();
});
$("tour-close").addEventListener("click", endTour);
$("tour-next").addEventListener("click", async () => {
  if (tourDone) return endTour();
  $("tour-next").disabled = true;
  await TOUR[step][2]();
  $("tour-next").disabled = false;
  if ($("tour").hidden) return;
  // The last step stays on screen to be read; its button then closes the tour.
  if (step === TOUR.length - 1) tourDone = true;
  else step++;
  drawTour();
});
