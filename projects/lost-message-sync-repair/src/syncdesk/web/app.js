"use strict";
const $ = (id) => document.getElementById(id);
const CHOICES = {
  priority: ["urgent", "high", "medium", "low", "none"],
  status: ["Backlog", "Todo", "In Progress", "Done", "Cancelled"],
};
const OUTCOME = {
  lost: "The message was thrown away on the way. The connector heard nothing.",
  twice: "The same event was delivered twice. The log shows what the second one did.",
  order: "The value was changed twice, and the newer message arrived first.",
  both_same: "Both sides changed the same field before either message arrived.",
  both_other: "The two sides changed different fields before either message arrived.",
};

function visitId() {
  let id = sessionStorage.getItem("visit");
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(12)), (n) => n.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("visit", id);
  }
  return id;
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

let state = null;

async function call(path, body) {
  const buttons = [...document.querySelectorAll("button:not(#tour-next)")];
  buttons.forEach((b) => (b.disabled = true));
  $("error").hidden = true;
  try {
    const res = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: { "X-Visit": visitId(), "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const answer = await res.json();
    if (!res.ok) {
      $("error").textContent = answer.error;
      $("error").hidden = false;
      $("error").scrollIntoView({ block: "nearest" });
      return null;
    }
    render(answer);
    return answer;
  } catch {
    $("error").textContent = "The app did not answer. Try again.";
    $("error").hidden = false;
    return null;
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}

const load = (job) => call(`api/state?job=${encodeURIComponent(job)}`);

function current(field) {
  const row = state && state.job.rows.find((r) => r.field === field);
  return row ? row.tracker : "";
}

// The value box fits the field, and starts on something that differs from what is there.
function valueControl() {
  const field = $("field").value;
  let input;
  if (CHOICES[field]) {
    input = el("select");
    for (const choice of CHOICES[field]) input.add(new Option(choice, choice));
    input.value = CHOICES[field].find((c) => c !== current(field));
  } else {
    input = el("input");
    input.type = field === "due" ? "date" : "text";
    if (field === "due") {
      const day = new Date(`${current("due") || "2027-01-11"}T00:00:00Z`);
      day.setUTCDate(day.getUTCDate() + 14);
      input.value = day.toISOString().slice(0, 10);
    } else {
      input.maxLength = 80;
      input.value = `${current("title").slice(0, 70)} (urgent)`;
    }
  }
  input.id = "value";
  input.required = true;
  $("value-box").replaceChildren(input);
}

function render(next) {
  state = next;
  const { job, jobs, log, compare, held } = next;
  if ($("job").options.length !== jobs.length) $("job").replaceChildren(...jobs.map(() => new Option()));
  jobs.forEach((j, n) => {
    $("job").options[n].value = j.key;
    $("job").options[n].textContent = j.title;
  });
  $("job").value = job.key;
  $("ref").textContent = job.ref;
  $("ticket").textContent = job.key;

  const differing = job.rows.filter((r) => !r.same).map((r) => r.label.toLowerCase());
  $("verdict").className = job.same ? "same" : "differs";
  $("verdict").textContent =
    job.same === null ? "One side does not answer"
    : job.same ? "This job is the same on both sides"
    : job.waiting.length ? "Not the same, and a person has to decide"
    : `Not the same on both sides (${differing.join(", ")})`;

  $("rows").replaceChildren(...job.rows.map((r) => {
    const line = el("tr", undefined, r.same ? "" : "differs");
    const name = el("th", r.label);
    name.scope = "row";
    const legacy = el("td", r.old);
    if (r.old_raw !== r.old) legacy.append(el("small", `written there as ${r.old_raw}${r.field === "priority" ? " (1 is most urgent, 0 means not set)" : ""}`));
    line.append(name, el("td", r.tracker), legacy);
    return line;
  }));

  const boxes = job.waiting.map((w) => {
    const box = el("div", undefined, "held");
    box.append(el("p", `Your call: both sides changed the ${w.label.toLowerCase()}. Which value is right?`));
    const row = el("div");
    for (const [keep, name, value] of [["tracker", "new tracker", w.tracker], ["old", "old system", w.old]]) {
      const button = el("button", `Keep ${value} (${name})`);
      button.type = "button";
      button.onclick = async () => {
        const body = { job: job.key, field: w.field, keep, tracker: w.tracker, old: w.old };
        if (await call("api/decide", body)) $("outcome").textContent = "Your decision was written to the other side.";
        else await keepError(() => load(job.key));
      };
      row.append(button);
    }
    box.append(row);
    return box;
  });
  for (const other of held.filter((k) => k !== job.key)) {
    const button = el("button", `“${jobs.find((j) => j.key === other).title}” also waits for you. Show it`);
    button.type = "button";
    button.onclick = () => load(other);
    boxes.push(button);
  }
  $("waiting").replaceChildren(...boxes);

  $("summary").textContent = compare
    ? `Compared all ${compare.pairs} jobs on both sides: ${compare.differed} differed, `
      + `${compare.repaired} repaired, ${compare.waiting} waiting for you.`
    : "";

  $("empty").hidden = log.length > 0;
  $("log").replaceChildren(...log.map((line) => {
    const item = el("li", undefined, line.kind);
    const list = el("dl");
    for (const [term, text] of [["Arrived", line.arrived], ["Done", line.did], ["Why", line.why], ["By", line.by]]) {
      list.append(el("dt", term), el("dd", text));
    }
    item.append(list);
    return item;
  }));
}

async function keepError(reload) {
  const text = $("error").textContent;
  await reload();
  $("error").textContent = text;
  $("error").hidden = false;
}

async function send() {
  const body = { job: $("job").value, field: $("field").value, value: $("value").value, fault: $("fault").value };
  if (await call("api/change", body)) {
    $("outcome").textContent = OUTCOME[body.fault];
    if (!touring) $("result").scrollIntoView({ behavior: "smooth" });
  }
}
$("change").onsubmit = (event) => {
  event.preventDefault();
  send();
};
$("compare").onclick = async () => {
  if (await call("api/compare", { job: $("job").value })) $("outcome").textContent = "";
};
$("reset-data").onclick = async () => {
  if (await call("api/reset", { job: "OT-101" })) {
    $("change").reset();
    $("job").value = "OT-101";
    $("outcome").textContent = "";
    valueControl();
  }
};
$("job").onchange = async () => {
  $("outcome").textContent = "";
  await load($("job").value);
  valueControl();
};
$("field").onchange = valueControl;

const TOUR = [
  ["make", "1 of 4. Leave “The message gets lost” chosen and press Make the change."],
  ["result", "2 of 4. A lost message leaves the two sides different, and the connector does not know."],
  ["compare", "3 of 4. Press Compare both sides. It finds the difference without any message."],
  ["log-panel", "4 of 4. The log says what was found, what was written, why and for whom."],
];
let touring = 0;

function tourStep(step) {
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
  touring = step;
  $("tour").hidden = !step;
  document.body.classList.toggle("touring", !!step);
  if (!step) return;
  const [id, text] = TOUR[step - 1];
  $("tour-text").textContent = text;
  $("tour-next").textContent = step === TOUR.length ? "Close the tour" : "Next";
  $(id).classList.add("marked");
  $(id).scrollIntoView({ behavior: "smooth", block: "center" });
}
// The tour starts from the first visit, so that its first change is always a change.
$("tour-start").onclick = async () => {
  await $("reset-data").onclick();
  tourStep(1);
};
// Next does the step's action when the visitor has not, so that the following step tells the truth.
$("tour-next").onclick = async () => {
  const step = touring;
  $("tour-next").disabled = true;
  if (step === 1 && state.job.same && !state.log.length) {
    $("fault").value = "lost";
    await send();
  }
  if (step === 3 && !state.compare) await $("compare").onclick();
  $("tour-next").disabled = false;
  tourStep(step === TOUR.length ? 0 : step + 1);
};

load("OT-101").then(valueControl);
