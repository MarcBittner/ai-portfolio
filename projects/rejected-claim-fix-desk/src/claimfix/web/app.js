"use strict";
const $ = (id) => document.getElementById(id);
const ANSWER = { alone: "Without a person", each: "A person checks each one", too_few: "Too few cases to tell" };
const MODE = { each: "A person checks each one", tenth: "A person checks one in ten", none: "Nobody" };
const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six"];
const state = { choices: {}, report: null, open: null, refusal: "", step: 0, busy: false };

function el(tag, props, ...children) {
  const node = Object.assign(document.createElement(tag), props || {});
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const hours = (h) => (Math.round(h * 10) / 10).toFixed(1);
const money = (d) => `$${d.toFixed(2)}`;
const day = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

async function press(choices) {
  if (state.busy) return;
  state.busy = true;
  $("check").disabled = true;
  $("problem").hidden = true;
  try {
    const response = await fetch("/api/check", { method: "POST", body: JSON.stringify({ choices }) });
    const body = await response.json();
    if (response.status === 409) {
      state.refusal = body.error;
    } else if (!response.ok) {
      throw new Error(body.error);
    } else {
      state.choices = choices;
      state.report = body;
      state.refusal = "";
      if (state.open === null) state.open = body.open;
    }
    draw();
  } catch (error) {
    $("problem").textContent = "The check did not run. Press the button again.";
    $("problem").hidden = false;
  } finally {
    state.busy = false;
    $("check").disabled = false;
  }
}

function headline(r) {
  const n = r.alone_count;
  if (!n) return "No kind goes out without a person, so no hours are saved that way.";
  const verb = r.against_proof.length ? "would go out" : "can go out";
  return `${WORDS[n]} of six kinds ${verb} without a person. That saves ${Math.round(r.hours_alone)} hours a week.`;
}

function otherside(r) {
  if (!r.alone_count) return "No bill goes out unchecked.";
  const about = r.wrong_per_week < 0.5 ? "Fewer than 1 wrong bill" : `About ${plural(Math.round(r.wrong_per_week), "wrong bill")}`;
  let text = `${about} a week would go out, perhaps as many as ${Math.ceil(r.wrong_upper_per_week)}.`;
  if (r.sampled_count) text += ` ${plural(r.sampled_count, "kind")} of these: a person still checks one repair in ten.`;
  if (r.against_proof.length) text += ` ${plural(r.against_proof.length, "kind")} without the trial's proof, by your choice.`;
  return text;
}

function noticed(row) {
  if (row.mode === "each") return "A kind that turned bad would be noticed the same week.";
  if (row.mode === "none") return "Nobody looks. A kind that turned bad shows only when an insurer or a patient complains.";
  return `One in ten does not stop the wrong ones, it only finds out sooner: a kind that turned bad (1 wrong in 20) `
    + `would be noticed within ${plural(row.weeks_to_notice, "week")}, 95 times in 100.`;
}

function proof(row) {
  const limit = `${row.wrong} wrong of ${row.drafted}: the true share could still be as high as ${(row.upper * 100).toFixed(1)} in 100. The line is 2 in 100.`;
  if (row.never_alone) return `${limit} This kind stays with a person whatever the trial says.`;
  if (row.more) {
    return `${limit} It needs ${row.more.cases} more cases without a mistake, there in the week of ${day(row.more.week_of)} at this rate.`;
  }
  return limit;
}

function billView(bill) {
  const draft = el("div", null, el("p", null, bill.draft || "Nothing drafted: the assistant found no support in the records."));
  if (bill.draft) {
    const copy = el("button", { type: "button", className: "plain", textContent: "Copy the repair" });
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(bill.draft);
        copy.textContent = "Copied";
      } catch (error) {
        copy.textContent = "Copying is blocked here. Select the text.";
      }
    };
    draft.append(copy);
  }
  return el("div", { className: "bill" },
    el("h3", { textContent: "One bill" }),
    el("p", null, bill.bill),
    el("p", { className: "small", textContent: bill.lines.join(" · ") }),
    el("p", { className: "verdict" + (bill.passed ? " passed" : ""), textContent: bill.verdict }),
    el("h3", { textContent: "What came back" }), el("p", null, bill.came_back),
    el("h3", { textContent: "The repair the assistant drafted" }), draft,
    bill.why && el("p", { className: "small", textContent: `The assistant's reason: ${bill.why}` }),
    el("h3", { textContent: bill.records.some((r) => r.parts.some((p) => p.mark)) ? "The records, with the words that matter marked" : "The records" }),
    ...bill.records.map((r) => el("div", { className: "record" },
      el("p", { className: "title", textContent: r.title }),
      el("p", null, ...r.parts.map((p) => (p.mark ? el("mark", null, p.text) : p.text))),
      r.tag && el("p", { className: "tag", textContent: r.tag }))),
    el("h3", { textContent: "The rule" }), el("p", null, bill.rule),
    bill.rule.startsWith("Medicare") && el("p", null, el("a", {
      href: "https://www.cms.gov/files/document/mln1783722-proper-use-modifiers-59-xe-xp-xs-xu.pdf",
      textContent: "Medicare's booklet", target: "_blank", rel: "noopener",
    })));
}

function openView(row) {
  const select = el("select", { id: "who" },
    ...Object.entries(MODE).map(([value, text]) => el("option", { value, textContent: text })));
  select.value = row.mode;
  select.onchange = () => press({ ...state.choices, [row.kind]: select.value });
  const figure = (label, value, note) => el("div", null, label, el("b", { textContent: value }), el("span", { className: "small", textContent: note }));
  return el("div", { className: "open" },
    el("p", null, el("label", { htmlFor: "who", textContent: "Who checks these repairs? " }), select),
    state.refusal && el("p", { className: "refusal", role: "alert", textContent: state.refusal }),
    el("div", { className: "sum" },
      figure("Time by hand", `${hours(row.hours_by_hand)} h a week`, `${Math.round(row.bills_per_week)} bills a week`),
      figure("Hours really saved", `${hours(row.hours_saved)} h a week`,
        `less ${hours(row.hours_checking)} h checking, ${hours(row.hours_again)} h working wrong ones again, ${hours(row.hours_passed_on)} h passed to a person`),
      figure("Cost for each bill", money(row.cost_per_bill), `by hand ${money(row.cost_by_hand)}`)),
    el("p", null, row.mode === "each" ? "No repair of this kind goes out unchecked."
      : `This kind alone: ${row.wrong_per_week.toFixed(1)} wrong bills a week would go out, perhaps as many as ${row.wrong_upper_per_week.toFixed(1)}.`),
    el("p", null, noticed(row)),
    el("p", { className: "small", textContent: proof(row) }),
    billView(row.bill));
}

function rowView(row) {
  const open = state.open === row.kind;
  const head = el("button", { type: "button", id: `row${row.kind}` },
    el("span", { className: "name", textContent: row.name }),
    el("span", { className: `pill ${row.answer}`, textContent: ANSWER[row.answer] }),
    el("span", { className: "figures", textContent:
      `Trial: ${row.wrong} wrong of ${row.drafted} · ${hours(row.hours_saved)} hours saved a week · ${money(row.cost_per_bill)} a bill` }));
  head.setAttribute("aria-expanded", String(open));
  head.onclick = () => { state.open = open ? 0 : row.kind; state.refusal = ""; draw(); };
  return el("div", { className: "row" }, head, open && openView(row));
}

function often(r) {
  const b = r.bill_check;
  const c = r.rule_check;
  const proposed = b.stopped_proposed
    ? `Of the stopped ones, the model itself had proposed ${b.stopped_proposed}.`
    : "The model itself proposed none of the stopped ones, so these bills do not show the checks catching it. Tests with hand-made wrong repairs do.";
  $("right").replaceChildren(
    el("h3", { textContent: `The checks, on the ${r.bills} bills with their right answers written down first` }),
    el("p", null, `Unsupported repairs that got past the checks: ${b.got_past} of ${b.traps}`
      + (b.got_past_read_by_person ? ` (${b.got_past_read_by_person} in the kind a person always reads).` : ".")),
    el("p", null, `Good repairs held back: ${b.held_back} of ${b.good}. Passed with a wrong value: ${b.wrong_value}.`),
    el("p", null, proposed),
    el("h3", { textContent: `The decision rule, on ${c.simulated} simulated kinds of ${c.cases} cases each` }),
    el("p", null, `Bad kinds (1 wrong in 25) let go: ${c.bad_let_go} of ${c.bad}.`),
    el("p", null, `Good kinds (1 wrong in 200) held back: ${c.good_held} of ${c.good}. That is the miss: `
      + `with ${c.cases} cases only ${plural(c.most_wrong, "mistake")} or fewer passes.`),
    el("p", null, el("a", { href: "https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm", target: "_blank", rel: "noopener", textContent: "Limits for a share of defects (NIST handbook)" })));
}

function assumed(a, rows) {
  const table = el("table", null, el("tr", null, el("th", null, "Kind"), el("th", null, "Minutes by hand"), el("th", null, "Minutes to check")),
    ...rows.map((r) => el("tr", null, el("td", null, r.name), el("td", null, String(a.hand_minutes[r.kind])), el("td", null, String(a.check_minutes[r.kind])))));
  $("assumed").replaceChildren(table,
    el("p", null, `Wage $${a.wage_per_hour} an hour. Model call $${a.model_price_per_bill} a bill. A wrong bill that comes back takes ${a.rework_minutes} minutes. `
      + `A bad kind means ${a.turned_bad * 100} wrong in 100. Bills a week are the ${a.trial_weeks}-week trial, evenly.`));
}

const STEPS = [
  "The top line is the answer. It names what is saved and, right under it, what goes wrong.",
  "This bill did not get through. Read the marked words and the typed instruction.",
  "Now choose who checks this kind: try \"A person checks each one\" and watch the top line change.",
  "Here choose Nobody. It is refused, and the page says why.",
];

function tour() {
  $("tour").hidden = state.step >= STEPS.length;
  if ($("tour").hidden) return;
  $("tourtext").textContent = `Step ${state.step + 1} of ${STEPS.length}: ${STEPS[state.step]}`;
  $("tournext").textContent = state.step === STEPS.length - 1 ? "Close the tour" : "Next";
}

$("tournext").onclick = () => {
  state.step += 1;
  const target = { 1: 6, 2: 1, 3: 6 }[state.step];
  if (target) {
    state.open = target;
    state.refusal = "";
    draw();
    const spot = { 1: document.querySelector(".open .record"), 2: $("headline") }[state.step] || $(`row${target}`);
    spot.scrollIntoView();
  }
  else tour();
};

function draw() {
  const r = state.report;
  if (!r) return;
  $("result").hidden = false;
  $("headline").textContent = headline(r);
  $("otherside").textContent = otherside(r);
  $("rows").replaceChildren(...r.rows.map(rowView));
  often(r);
  assumed(r.assumed, r.rows);
  tour();
}

$("check").onclick = async () => {
  await press(state.choices);
  if (state.report) $("headline").scrollIntoView();
};
$("reset").onclick = () => {
  Object.assign(state, { choices: {}, report: null, open: null, refusal: "", step: 0 });
  $("result").hidden = true;
  $("rows").replaceChildren();
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  window.scrollTo(0, 0);
};
