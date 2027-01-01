"use strict";

const $ = (id) => document.getElementById(id);
const state = { report: "only-us", change: "none", changes: [], step: 0, toured: false };

const STEPS = [
  ["plan", "Read the plan from top to bottom: the hour, who acts, and the words each reader gets."],
  ["change", "Press a change, for example The repair slips five days."],
  ["changed", "Every step that moved is listed here with its reason."],
  ["notice", "The public notice. Crossed out sentences are refused, with the reason."],
];

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function call(url, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const response = await fetch(url, options);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

function cells(labels, values) {
  const tr = el("tr");
  values.forEach((value, i) => {
    const td = el("td");
    td.dataset.label = labels[i];
    td.append(value);
    tr.append(td);
  });
  return tr;
}

function told(row) {
  const box = el("div");
  if (!row.says) return el("span", "Nobody yet", "note");
  box.append(el("b", "Tells " + row.to + ": "), el("span", "“" + row.says + "”"));
  const ok = row.leaks.length === 0;
  box.append(el("span", ok ? "Checked" : row.leaks.join(" "), ok ? "ok" : "bad"));
  return box;
}

function noticeBlock(notice) {
  const box = el("article");
  box.append(el("h3", "Notice of " + notice.when));
  const good = el("ol", "", "sentences");
  for (const s of notice.sentences) {
    const li = el("li");
    li.append(el("p", s.text), el("small", "Fact: " + s.fact + " On record " + s.fact_when + "."));
    good.append(li);
  }
  const bad = el("ul", "", "refused");
  for (const s of notice.refused) {
    const li = el("li");
    li.append(el("s", s.text), el("small", "Refused. " + s.why));
    bad.append(li);
  }
  box.append(good, el("h4", "Refused sentences"), bad);
  return box;
}

function draw(plan) {
  const messages = plan.messages.length;
  const leaking = plan.messages.filter((m) => m.leaks.length).length;
  const last = plan.notices[plan.notices.length - 1];
  $("summary").textContent = `${plan.report.title}. ${plan.change}: ${plan.rows.length} steps, ` +
    `full public notice on ${last.when}. ${messages} messages and answers checked, ` +
    (leaking ? `${leaking} give the flaw away.` : "none gives the flaw away.");

  for (const button of $("changes").children) {
    button.setAttribute("aria-pressed", String(button.dataset.value === state.change));
  }

  const list = $("changelist");
  list.replaceChildren();
  if (!plan.changes.length) {
    list.append(el("p", "Nothing yet. Press a change above.", "note"));
  } else {
    const count = (kind) => plan.changes.filter((c) => c.kind === kind).length;
    list.append(el("p", ["added", "moved", "reworded", "removed"]
      .filter(count).map((kind) => `${count(kind)} ${kind}`).join(", ") + ".", "summary"));
    const ul = el("ul", "", "diff");
    for (const c of plan.changes) {
      const li = el("li");
      li.append(el("span", c.kind, "tag " + c.kind), el("p", c.what), el("small", "Why: " + c.why));
      ul.append(li);
    }
    list.append(ul);
  }

  const heads = ["When", "Who", "Does", "Tells"];
  $("rows").tBodies[0].replaceChildren(...plan.rows.map((row) => {
    const tr = cells(heads, [row.when, row.who, row.does, told(row)]);
    if (plan.changes.length && plan.changes.some((c) => c.key === row.key)) tr.className = "moved";
    return tr;
  }));
  $("statements").tBodies[0].replaceChildren(...plan.statements.map((s) =>
    cells(["From", "Until", "Answer"], [s.from_when, s.until_when, s.say])));

  const t = plan.tempting;
  const verdict = t.leaks.length ? "Refused. " + t.leaks.join(" ") : "Allowed. The public already knows.";
  $("tempting").replaceChildren(
    el("p", `For ${t.when}: “${t.text}”`),
    el("p", verdict, t.leaks.length ? "bad" : "ok"));

  $("final").replaceChildren(noticeBlock(last));
  const earlier = plan.notices.slice(0, -1);
  const holder = $("earlier");
  holder.replaceChildren();
  if (earlier.length) {
    const details = el("details");
    details.append(el("summary", `Earlier notices (${earlier.length})`), ...earlier.map(noticeBlock));
    holder.append(details);
  }
}

async function run(change) {
  $("error").hidden = true;
  try {
    const plan = await call("/api/plan", { report: state.report, change });
    state.change = change;
    draw(plan);
    $("result").hidden = false;
    return true;
  } catch {
    $("error").textContent = "The plan could not be worked out. Press the button again.";
    $("error").hidden = false;
    return false;
  }
}

function blockedNotes() {
  const notes = [];
  for (const button of $("changes").children) {
    const change = state.changes.find((c) => c.value === button.dataset.value);
    const reason = change.blocked[state.report];
    button.disabled = Boolean(reason);
    if (reason) notes.push(`“${change.label}” cannot be pressed: ${reason}`);
  }
  $("blocked").textContent = notes.join(" ");
}

function showStep(step, scroll) {
  state.step = step;
  $("tour").hidden = step === 0;
  document.body.classList.toggle("touring", step !== 0);
  for (const node of document.querySelectorAll(".here")) node.classList.remove("here");
  if (!step) return;
  const [id, text] = STEPS[step - 1];
  $("tourtext").textContent = `${step} of ${STEPS.length}. ${text}`;
  $("tournext").textContent = step === STEPS.length ? "Close tour" : "Next";
  $(id).classList.add("here");
  if (scroll) $(id).scrollIntoView({ behavior: "smooth", block: "start" });
}

async function start() {
  const data = await call("/api/start");
  state.changes = data.changes;
  for (const report of data.reports) {
    const label = el("label");
    const radio = el("input");
    Object.assign(radio, { type: "radio", name: "report", value: report.value });
    radio.defaultChecked = radio.checked = report.value === state.report;
    radio.addEventListener("change", () => {
      state.report = report.value;
      $("result").hidden = true;
      showStep(0);
    });
    const text = el("span");
    text.append(el("b", report.title), el("small", report.detail));
    label.append(radio, text);
    $("reports").append(label);
  }
  for (const change of data.changes) {
    const button = el("button", change.label, "quiet");
    button.type = "button";
    button.dataset.value = change.value;
    button.addEventListener("click", async () => {
      if (await run(change.value) && state.step === 2 && change.value !== "none") showStep(3, true);
      else if (change.value !== "none") $("changed").scrollIntoView({ behavior: "smooth" });
    });
    $("changes").append(button);
  }
  $("house").replaceChildren(...data.house_rules.map((rule) => el("li", rule)));

  $("ask").addEventListener("submit", async (event) => {
    event.preventDefault();
    blockedNotes();
    if (!(await run("none"))) return;
    $("summary").scrollIntoView({ behavior: "smooth" });
    if (!state.toured) {
      state.toured = true;
      showStep(1, false);
    }
  });
  $("tournext").addEventListener("click", () => showStep(state.step === STEPS.length ? 0 : state.step + 1, true));
  $("reset").addEventListener("click", () => {
    Object.assign(state, { report: "only-us", change: "none", toured: false });
    $("ask").reset();
    $("result").hidden = true;
    $("error").hidden = true;
    for (const details of document.querySelectorAll("details")) details.open = false;
    showStep(0);
    window.scrollTo({ top: 0 });
  });
}

start().catch(() => {
  $("error").textContent = "The page could not load the reports. Reload the page.";
  $("error").hidden = false;
});
