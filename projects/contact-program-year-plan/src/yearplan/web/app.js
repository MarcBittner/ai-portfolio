"use strict";
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const usd = (n) => "$" + n.toLocaleString("en-US");
const chosen = () => document.querySelector('input[name="choice"]:checked');

function choiceRow(value, title, facts) {
  return `<label class="choice"><input type="radio" name="choice" value="${value}"><span><b>${esc(title)}</b>` +
    facts.map((f) => `<span>${esc(f)}</span>`).join("") + "</span></label>";
}

async function start() {
  try {
    const { programs } = await (await fetch("api/start")).json();
    const rows = programs.map((p) => choiceRow(p.kind, `Keep the ${p.kind} program`, [
      `${usd(p.price)} a year, ${p.people} people. Last day to say no: ${p.say_no}.`,
    ]));
    rows.push(choiceRow("both", "Keep both", [`${usd(programs.reduce((a, p) => a + p.price, 0))} a year. Both renew.`]));
    $("choices").innerHTML = rows.join("");
  } catch {
    $("choices").innerHTML = "<p>The records could not be read. Reload the page to try again.</p>";
  }
}

$("ask").addEventListener("change", () => {
  $("go").disabled = false;
  $("why").hidden = true;
});

function records(list) {
  return list.map((t) => `<p><b>${esc(t.title)}</b></p><div class="box"><table><thead><tr>` +
    t.columns.map((c) => `<th>${esc(c)}</th>`).join("") + "</tr></thead><tbody>" +
    t.rows.map((r) => "<tr>" + r.map((v) => `<td>${esc(v)}</td>`).join("") + "</tr>").join("") +
    "</tbody></table></div>" + (t.more ? `<p class="small">and ${t.more} earlier rows</p>` : "")).join("");
}

const SURE = {
  sure: "The records are clear",
  "fairly sure": "The records are thin",
  "not sure": "The records do not settle it",
};

function pieceBlock(p, extra) {
  return `<details><summary><b>${esc(p.work)}</b>, ${esc(p.department)}, ${esc(p.when)}` +
    `<br><span class="small">${esc(extra || p.evidence)}</span></summary><div class="inner">` +
    (extra ? `<p>${esc(p.evidence)}</p>` : "") +
    `<p>${SURE[p.sure]}. To be confirmed by: ${esc(p.ask || p.confirm)}.</p>${records(p.records)}</div></details>`;
}

function render(d) {
  const money = d.money.map((m) => `<tr><td>${esc(m.label)}${m.note ? `<small>${esc(m.note)}</small>` : ""}</td>` +
    `<td class="num" data-label="Budget">${usd(m.budget)}</td><td class="num" data-label="This plan">${usd(m.plan)}</td></tr>`).join("");
  const after = d.year_after === null ? "" :
    `<p><b>The full saving of the year after, July 2028 to June 2029: ${usd(d.year_after)}.</b> It is not part of the total above.</p>`;
  const losing = d.losing.length ? d.losing.map((p) => pieceBlock(p)).join("") : "<p>None. Nothing loses its place.</p>";
  const steps = d.steps.map((s) => `<li>${esc(s.what)}<span>By ${esc(s.by)}. Does it: ${esc(s.who)}. Decides: ${esc(s.decides)}.</span></li>`).join("");
  const c = d.count;
  const row = (label, k) => `<tr><td>${label}</td><td class="num" data-label="All two years">${c.full[k]}</td>` +
    `<td class="num" data-label="Last six months only">${c.six[k]}</td></tr>`;
  $("result").innerHTML = `
    <p class="sentence" tabindex="-1">${esc(d.sentence)}</p>
    <p>${esc(d.closing)}</p>
    ${d.extra_year ? `<p><b>${esc(d.extra_year)}</b></p>` : ""}
    <p class="small">${esc(d.both_line)}</p>
    <p class="small">Plan made as of January 11, 2027. Next year is July 1, 2027 to June 30, 2028.</p>
    <p class="no-print"><button type="button" class="link" id="print">Print for the finance chief</button></p>

    <h2 id="money">Money</h2>
    <div class="box"><table class="blocks">
      <thead><tr><th>Contract or cost</th><th class="num">Budget</th><th class="num">This plan</th></tr></thead>
      <tbody>${money}</tbody>
      <tfoot><tr><td>Total</td><td class="num" data-label="Budget">${usd(d.total_budget)}</td><td class="num" data-label="This plan">${usd(d.total_plan)}</td></tr></tfoot>
    </table></div>
    ${after}

    <h2 id="work">Work that would lose its place</h2>
    <p class="small">${d.found_total} pieces of work were found in ${d.programs_total} programs.<span class="no-print"> Open a piece to see the records that show it.</span></p>
    <div id="losing">${losing}</div>

    <h2 id="steps" class="second-sheet">Steps</h2>
    <p class="small">Who decides: the head of the department confirms that its work has a new place. The finance chief decides every contract. Above $25,000 a year, the president's group decides. No work moves in the 14 days before a term, from November 20 to December 31, or from June 15 to July 15.</p>
    <ol class="steps">${steps}</ol>
    <p>${esc(d.provider_line)}</p>

    <h2>Questions the records cannot answer</h2>
    <p class="small">Nothing here is called unused. A named role is asked.</p>
    ${d.questions.map((q) => pieceBlock(q, `${q.ask}: ${q.question}`)).join("")}
    ${d.ended.map((e) => `<p class="small">${esc(e)}</p>`).join("")}

    <div class="no-print"><h2>How far to trust the finding</h2>
    <p>The same finder ran on ${c.colleges} made-up practice colleges, where the true list of work is known. Their two contact programs hold ${c.real} true pieces.</p>
    <div class="box"><table class="blocks">
      <thead><tr><th>Counted over ${c.colleges} colleges</th><th class="num">All two years</th><th class="num">Last six months only</th></tr></thead>
      <tbody>${row("Pieces that would lose their place and were found", "found")}
      ${row("Pieces missed", "missed")}
      ${row("Questions and listed pieces that turned out to be no work", "nothing")}</tbody>
    </table></div>
    <p class="small">Last six months is about what the use reports built into the two common software suites give. A college that keeps its own copies sees further.</p>
    <p>A piece of work that leaves no record at all is missed every time, which is why the department heads are asked all the same.</p>
    <p class="small">${c.plans} practice plans were made, each college with all three choices. The second part, which adds the money again and checks each step, refused ${c.refused} first drafts, and they were repaired. In ${c.late} plans the old contract cannot be ended in time and runs one more year.</p></div>`;
  $("result").hidden = false;
  $("losing").querySelectorAll("details").forEach((d2) => d2.addEventListener("toggle", () => {
    if (tourStep === 1 && d2.open) showTour(2);
  }));
  $("print").onclick = () => window.print();
}

let asked = 0;
$("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!chosen()) return;
  const mine = ++asked;
  $("go").disabled = true;
  try {
    const answer = await fetch("api/plan", {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ choice: chosen().value }),
    });
    if (!answer.ok) throw new Error();
    const data = await answer.json();
    if (mine !== asked) return;
    render(data);
    document.querySelector(".sentence").scrollIntoView({ block: "start" });
    if (tourStep === 0) showTour(1);
  } catch {
    $("result").innerHTML = "<p class=\"sentence\">The plan could not be made. Press the button again.</p>";
    $("result").hidden = false;
  } finally {
    if (mine === asked && chosen()) $("go").disabled = false;
  }
});

function reset() {
  asked++;
  $("ask").reset();
  $("go").disabled = true;
  $("why").hidden = false;
  $("result").hidden = true;
  $("result").innerHTML = "";
  endTour();
  window.scrollTo(0, 0);
}

const TOUR = [
  "1 of 3. Choose “Keep the admissions program”, then press “Make next year's plan”.",
  "2 of 3. Open one piece of work that would lose its place and read the record that shows it.",
  "3 of 3. Choose “Keep the fundraising program” and press the button again: the money and the steps move.",
];
let tourStep = -1;

function mark(element) {
  document.querySelectorAll(".marked").forEach((e) => e.classList.remove("marked"));
  if (element) element.classList.add("marked");
}

function showTour(step) {
  tourStep = step;
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[step];
  $("tour-next").textContent = step === 2 ? "Done" : "Next";
  const target = [$("choices"), $("losing"), $("choices")][step];
  mark(target);
  if (target) target.scrollIntoView({ block: "nearest" });
}

function endTour() {
  tourStep = -1;
  $("tour").hidden = true;
  mark(null);
}

$("tour-start").onclick = () => showTour(0);
$("tour-end").onclick = endTour;
$("tour-next").onclick = () => {
  if (tourStep === 2) return endTour();
  const pick = (value) => {
    const radio = document.querySelector(`input[value="${value}"]`);
    if (radio && !radio.checked) radio.click();
  };
  if (tourStep === 0) {
    pick("admissions");
    $("ask").requestSubmit();
  } else {
    const first = document.querySelector("#losing details");
    if (first) first.open = true;
    showTour(2);
  }
};
$("start-over").onclick = reset;
start();
