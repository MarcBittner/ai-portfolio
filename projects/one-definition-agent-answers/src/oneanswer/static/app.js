const $ = (id) => document.getElementById(id);
const CHOOSERS = {
  recorded: "The tool was chosen by a Claude model; its answer was recorded earlier and is replayed now.",
  model: "The tool was chosen just now by a live language model.",
  rule: "The tool was chosen by a fixed rule, because no usable model answer was there.",
};
const STEPS = [
  { text: "Step 1 of 4. The agent asks how many nurses finished. The report reads the same definition.",
    button: "Ask it", set: { question: "own_count" }, fresh: true },
  { text: "Step 2 of 4. Let \"finished\" mean only opening the last page. Watch both numbers.",
    button: "Change the definition", set: { question: "own_count", finished: "opened_last_page" } },
  { text: "Step 3 of 4. Last night's copy arrives with a renamed column. It is held back.",
    button: "Break the load", set: { question: "own_count", load: "renamed" } },
  { text: "Step 4 of 4. Now the agent asks for names, which it is not allowed to see.",
    button: "Ask for names", set: { question: "names", load: "arrived" } },
];
const DONE = { text: "That is the tour: one meaning for the number, and refusals where there should be.",
  button: "Close the tour" };
let step = 0, asked = false, turn = 0;

function add(parent, tag, text, cls) {
  const el = document.createElement(tag);
  el.textContent = text;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}

function values() {
  return { question: $("question").value, finished: $("finished").value, window: $("window").value,
    sign: !$("unsigned").checked, load: $("load").value };
}

function defaults() {
  $("question").selectedIndex = 0;
  for (const id of ["finished", "window", "load"]) $(id).selectedIndex = 0;
  $("unsigned").checked = false;
}

function fullQuestion() {
  const option = $("question").selectedOptions[0];
  $("question-full").textContent = option ? option.textContent : "";
}

function groups(list) {
  $("groups").replaceChildren();
  if (!list) return;
  const table = add($("groups"), "table", "");
  const head = add(table, "tr", "");
  add(head, "th", "Clinic"); add(head, "th", "Finished", "number"); add(head, "th", "Nurses", "number");
  for (const g of list) {
    const row = add(table, "tr", "");
    add(row, "td", g.clinic);
    if (g.withheld) add(row, "td", "Not given: " + g.withheld).colSpan = 2;
    else { add(row, "td", g.finished, "number"); add(row, "td", g.of, "number"); }
  }
}

function fact(term, text, cls) {
  add($("facts"), "dt", term);
  add($("facts"), "dd", text, cls);
}

function show(data) {
  const a = data.answer;
  $("empty").hidden = true;
  $("out").hidden = false;
  $("more").hidden = false;
  $("asker").textContent = "Asked by the agent of " + data.firm + ".";
  $("figure").replaceChildren();
  $("figure").className = a.allowed ? "figure" : "figure refused";
  if (a.allowed) {
    add($("figure"), "span", a.value);
    add($("figure"), "small", " of " + a.of + " nurses");
  } else add($("figure"), "span", "Refused");
  $("message").textContent = a.message;
  groups(a.groups);
  $("facts").replaceChildren();
  if (a.allowed) {
    fact("The one definition used", a.definition, "plate");
    fact("Table it came from", a.table);
    fact("Load it came from", "Arrived " + a.load.arrived_at + ", " + a.load.age_hours + " hours old" +
      (a.load.held ? ". Last night's load was held back." : "."));
    if (a.before_last_load !== null)
      fact("Before last night's load the same table said", String(a.before_last_load));
  }
  $("log").textContent = a.log_line;

  $("report").replaceChildren();
  $("report").className = "";
  if (!data.report) $("report").textContent = "Not shown: this question comes from another firm's agent.";
  else if (data.report.value === null) $("report").textContent = "No figure. " + data.report.message;
  else {
    add($("report"), "strong", data.report.value);
    add($("report"), "span", " of " + data.report.of + " nurses finished");
  }

  $("raw-box").hidden = !data.raw || !a.allowed;
  $("raw").replaceChildren();
  if (data.raw && a.allowed) {
    const r = data.raw;
    for (const [what, n] of [
      ["Training system rows that count: one per attempt, dated by world time (UTC), not clinic time",
        r.learning_system_rows],
      ["Ticks in the staff records, typed in by managers, often late", r.personnel_system_ticks],
      ["The one agreed table: each person counted once, by clinic date", a.value],
      ["People with two logins in the learning system", r.people_with_two_accounts],
      ["Nurses who work at two clinics (counted at their home clinic)", r.people_at_two_clinics]]) {
      const row = add($("raw"), "tr", "");
      add(row, "td", what); add(row, "td", n, "number");
    }
  }

  $("checks").replaceChildren();
  add($("checks"), "li", data.gate.held
    ? "Held back. It did not reach the agreed table; yesterday's rows stay."
    : "Accepted into the agreed table.");
  for (const line of data.gate.failed) add($("checks"), "li", "Failed. " + line, "refusal");
  for (const line of data.gate.passed) add($("checks"), "li", "Passed. " + line);
  $("chooser").textContent = CHOOSERS[data.call.chosen_by];
  $("call").textContent = JSON.stringify({ tool: data.call.tool, arguments: data.call.arguments }, null, 2);
  $("contract").textContent = data.contract;
}

function forget() {
  fullQuestion();
  turn += 1;
  asked = false;
  $("out").hidden = true;
  $("more").hidden = true;
  $("empty").hidden = false;
  $("error").hidden = true;
  $("report").textContent = "Ask a question to fill it.";
  $("report").className = "quiet";
  $("go").disabled = false;
}

async function ask() {
  fullQuestion();
  const mine = ++turn;
  asked = true;
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const reply = await fetch("/api/ask", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(values()) });
    if (!reply.ok) throw new Error(reply.status);
    const data = await reply.json();
    if (mine === turn) show(data);
  } catch (e) {
    if (mine === turn) {
      $("error").textContent = "No answer came back. Press Let the agent ask to try again.";
      $("error").hidden = false;
    }
  } finally {
    if (mine === turn) $("go").disabled = false;
  }
}

function tour() {
  const s = STEPS[step] || DONE;
  $("tour").hidden = false;
  $("tour-text").textContent = s.text;
  $("tour-next").textContent = s.button;
}

$("question").addEventListener("change", fullQuestion);
$("ask").addEventListener("submit", (e) => { e.preventDefault(); ask(); });
for (const id of ["question", "finished", "window", "load", "unsigned"])
  $(id).addEventListener("change", () => { if (asked) ask(); });
$("reset").addEventListener("click", () => { defaults(); forget(); $("tour").hidden = true; });
$("tour-start").addEventListener("click", () => { step = 0; defaults(); forget(); tour(); });
$("tour-next").addEventListener("click", async () => {
  const s = STEPS[step];
  if (!s) { $("tour").hidden = true; return; }
  if (s.fresh) defaults();
  for (const [id, value] of Object.entries(s.set)) $(id).value = value;
  $("tour-next").disabled = true;
  await ask();
  $("tour-next").disabled = false;
  step += 1;
  tour();
  $("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
});

fetch("/api/start").then((r) => r.json()).then((data) => {
  for (const q of data.questions) add($("question"), "option", q.firm + ": " + q.text).value = q.id;
  fullQuestion();
  $("clock").textContent = "The clock in this demo stands at " + data.now + " UTC.";
});
