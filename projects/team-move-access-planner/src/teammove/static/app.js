"use strict";
const $ = (id) => document.getElementById(id);
const answers = {};
let info, data, busy = false;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await response.json();
  if (!response.ok) throw new Error(typeof json.detail === "string" ? json.detail : "The request was refused.");
  return json;
}

const person = () => info.people.find((p) => p.id === $("person").value);
const mine = () => (answers[person().id] ||= {});

async function load() {
  const id = person().id;
  const query = Object.entries(mine()).map(([k, v]) => `${k}=${v}`).join(",");
  try {
    const next = await api(`/api/plan?person=${id}&answers=${encodeURIComponent(query)}`);
    if (id !== person().id) return;
    data = next;
    render();
  } catch (error) {
    fail(error);
  }
}

function fail(error) {
  $("why-not").textContent = error.message;
}

function line(item) {
  const li = el("li");
  li.append(el("strong", item.right), el("span", ` in ${item.tool}`, "tool"));
  li.append(el("div", item.why, "why"));
  if (item.rule) li.append(el("div", item.rule, "rule"));
  const tags = el("div", undefined, "tags");
  if (item.when) tags.append(el("span", item.when, "tag"));
  if (item.seat) tags.append(el("span", item.seat, "tag seat"));
  li.append(tags);
  return li;
}

function question(item) {
  const li = line(item);
  const group = el("fieldset");
  group.append(el("legend", "Your answer"));
  const chosen = data.run.state === "new" ? mine()[item.right_key] : data.answers[item.right_key];
  for (const [value, text] of [["take", "Take it away"], ["keep", "Keep it"]]) {
    const label = el("label", undefined, "choice");
    const radio = el("input");
    radio.type = "radio";
    radio.name = item.right_key;
    radio.value = value;
    radio.checked = chosen === value;
    radio.disabled = data.run.state !== "new" || (value === "keep" && Boolean(item.keep_blocked));
    radio.onchange = () => { mine()[item.right_key] = value; load(); };
    label.append(radio, ` ${text}`);
    group.append(label);
  }
  li.append(group);
  if (item.keep_blocked) li.append(el("div", item.keep_blocked, "rule"));
  return li;
}

function fill(id, items, make) {
  $(id).replaceChildren(...items.map(make));
  if (!items.length) $(id).append(el("li", "Nothing."));
}

function renderButton() {
  const state = data.run.state;
  const open = data.ask.filter((q) => !mine()[q.right_key]).length;
  const go = $("go");
  go.textContent = { new: "Do it: change the tools", stopped: "Do the rest", handover: `Take old access away (${info.handover_end})`, done: "Move finished" }[state];
  go.disabled = busy || state === "done" || (state === "new" && open > 0);
  $("failure").disabled = state !== "new";
  let why = "";
  if (state === "new" && open) why = `Answer the open question${open > 1 ? "s" : ""} above first.`;
  if (state === "new" && !open) why = `You approve as ${person().lead}, lead of ${person().new}.`;
  if (state !== "new") why = "Answers are locked once the run has started.";
  if (state === "done") why = "Nothing left to do. Press Reset sample data to start again.";
  $("why-not").textContent = why;
}

function renderRun() {
  const box = $("run");
  box.replaceChildren();
  const { state, steps, message } = data.run;
  if (state === "new") return;
  const done = steps.filter((s) => s.status === "done").length;
  const already = steps.filter((s) => s.status === "already done").length;
  const head = {
    stopped: message,
    handover: `${info.monday} is done. New access is in place. Old access stays until ${info.handover_end}.`,
    done: `${info.handover_end} is done. Old access is gone.`,
  }[state];
  box.append(el("p", head, `banner ${state}`));
  box.append(el("p", `Sent and accepted now: ${done}. Already done, not sent again: ${already}.`, "small"));
  const list = el("ol", undefined, "steps");
  for (const step of steps) {
    const li = el("li", undefined, step.status.replace(" ", "-"));
    li.append(el("b", step.status), ` ${step.label}`);
    list.append(li);
  }
  box.append(list);
}

function render() {
  const who = person();
  $("dates").textContent = `${who.old} to ${who.new}, from ${info.monday}. Old access stays ${info.handover_days} days, until ${info.handover_end}, so work can be handed over. This move: ${data.take.length} to take away, ${data.give.length} to give, ${data.ask.length} to ask about.`;
  fill("ask", data.ask, question);
  fill("take", data.take, line);
  fill("give", data.give, line);
  for (const key of ["ask", "take", "give"]) $(`${key}-count`).textContent = data[key].length;
  const unanswered = data.run.state === "new" && data.ask.some((q) => !mine()[q.right_key]);
  const soFar = unanswered ? " so far (your answer can change it)" : "";
  $("freed").textContent = `License money freed: $${data.money.freed} a month${soFar}`;
  $("added").textContent = `License money added: $${data.money.added} a month`;
  $("stays").textContent = `Stays as it is: ${data.stays.map((s) => `${s.right} (${s.tool})`).join(", ")}.`;

  $("tools").replaceChildren(...data.tools.map((tool) => {
    const card = el("div", undefined, "tool-card");
    card.append(el("h3", tool.name));
    const seat = { open: "account open", closed: "account closed", none: "no account" }[tool.account];
    card.append(el("p", `${who.name}: ${seat}, $${tool.price} a month a seat`, "small"));
    const list = el("ul");
    for (const right of tool.rights) list.append(el("li", right.new ? `${right.name} (new)` : right.name, right.new ? "added" : ""));
    for (const name of tool.removed) list.append(el("li", `${name} (removed)`, "removed"));
    card.append(list);
    return card;
  }));
  $("write-count").textContent = data.writes.length;
  $("writes").replaceChildren(...data.writes.map((w) => row([w.tool, w.action, w.status < 300 ? `accepted (${w.status})` : `error ${w.status}`])));
  const heads = [...document.querySelectorAll("#audit-table th")].map((th) => th.textContent);
  $("audit").replaceChildren(...data.audit.map((a) => {
    const tr = row([a.person, `${a.right} (${a.tool})`, a.had_from, a.until, a.why, a.approved_by]);
    [...tr.children].forEach((td, i) => { td.dataset.head = heads[i]; });
    return tr;
  }));
  $("audit-table").hidden = !data.audit.length;
  $("audit-empty").hidden = data.audit.length > 0;
  renderRun();
  renderButton();
}

function row(cells) {
  const tr = el("tr");
  tr.append(...cells.map((c) => el("td", c)));
  return tr;
}

$("go").onclick = async () => {
  const state = data.run.state;
  busy = true;
  $("go").disabled = true;
  try {
    const id = person().id;
    const step = state === "handover" || (state === "stopped" && data.run.phase === "end") ? "end" : "monday";
    const next = await api("/api/do", {
      person: id, step, decisions: state === "new" ? mine() : {}, practice_failure: $("failure").checked,
    });
    busy = false;
    if (id === person().id) { data = next; render(); }
  } catch (error) {
    busy = false;
    await load();
    fail(error);
  }
};

$("reset").onclick = async () => {
  try {
    await api("/api/reset", {});
    for (const key of Object.keys(answers)) delete answers[key];
    $("failure").checked = true;
    await load();
  } catch (error) {
    fail(error);
  }
};

const TOUR = [
  ["decide", "1 of 4. Dana Okoro moves to Treasury. The lists say what goes and what comes, each with its reason. Note the rule on “Enter a payment”."],
  ["decide", "2 of 4. Answer the question under “Ask a person”, then press “Do it: change the tools”. One tool will answer with an error and the run stops."],
  ["decide", "3 of 4. Press “Do the rest”. Finished steps are not sent again."],
  ["decide", "4 of 4. Press “Take old access away”. Then read the record for the auditor at the bottom of the page."],
];
let at = 0;

function showTour() {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  const open = at < TOUR.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  $(TOUR[at][0]).classList.add("lit");
  if (at) $(TOUR[at][0]).scrollIntoView({ block: "nearest" });
  $("tour-text").textContent = TOUR[at][1];
  $("tour-next").textContent = at === TOUR.length - 1 ? "Close" : "Next";
}

$("tour-start").onclick = async () => {
  $("person").value = "dana";
  await $("reset").onclick();
  at = 0;
  showTour();
};
$("tour-next").onclick = () => { at += 1; showTour(); };
$("person").onchange = load;

api("/api/people").then((got) => {
  info = got;
  $("person").replaceChildren(...info.people.map((p) => {
    const option = el("option", p.name);
    option.value = p.id;
    return option;
  }));
  return load();
}).catch(fail);
