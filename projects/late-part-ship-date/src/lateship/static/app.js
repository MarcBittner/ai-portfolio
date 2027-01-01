"use strict";
const $ = (id) => document.getElementById(id);
let state = null;
let proposal = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw { status: 0, message: "The server did not answer. Nothing was changed by this press. Try again." };
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw { status: response.status, message: body.message || "That did not work. Try again." };
  return body;
}

const post = (path, data, headers = {}) =>
  call(path, { method: "POST", headers: { "Content-Type": "application/json", ...headers },
    body: data ? JSON.stringify(data) : undefined });

function notice(message, again) {
  const box = $("notice");
  box.replaceChildren();
  box.hidden = !message;
  if (!message) return;
  box.append(el("p", message));
  if (again) {
    const button = el("button", "Make a new proposal", "main");
    button.type = "button";
    button.onclick = find;
    box.append(button);
  }
}

function forget() {
  proposal = null;
  $("result").hidden = true;
  $("score").hidden = true;
  $("reading-box").hidden = true;
}

function show(next) {
  state = next;
  const done = state.decision;
  $("facts").textContent = `8 robots, 3 have their motor sets. Promised day: ${state.promised}. Today: Mon 4 Jan.`;
  for (const radio of document.querySelectorAll("input[name=late]")) {
    radio.checked = Number(radio.value) === state.late;
    radio.disabled = Boolean(done);
  }
  $("late-why").hidden = $("find-why").hidden = !done;
  $("find").disabled = Boolean(done);
  $("mail").textContent = state.mail;
  $("customer").textContent = state.customer;
  showRobots(state.robots);
  $("changed").hidden = !done;
  if (done) {
    $("changed-title").textContent = `${done.label === WAIT ? "Decided" : "Ordered"}. Here is what changed.`;
    showDecision(done);
  }
}

function showRobots(robots) {
  const open = new Set([...document.querySelectorAll("#robots details[open]")].map((d) => d.dataset.no));
  $("robots").replaceChildren(...robots.map((r) => {
    const box = el("details");
    box.dataset.no = r.no;
    box.open = open.has(String(r.no));
    const list = el("dl");
    for (const [name, value] of [["Motor serial number", r.motor], ["Drawing version", r.drawing], ["Step", r.step],
      ["Test result", r.test], ["Plan", r.planned], ["Ships", r.ships]]) {
      const pair = el("div");
      pair.append(el("dt", name), el("dd", value));
      list.append(pair);
    }
    box.append(el("summary", `Robot ${r.no}`), list);
    return box;
  }));
}

const WAIT = "Wait for the supplier";

function showProposal(p) {
  $("yes").textContent = p.rows.some((row) => row.chosen && row.label === WAIT)
    ? "Yes, wait for the supplier" : "Yes, order this";
  $("sentence").textContent = p.sentence;
  $("source").textContent = (p.source === "live"
    ? "The mail and quotes were read just now by a live model. "
    : "The mail and quotes were read by recorded answers of a Claude model. ")
    + "Code checked each value against the words in them. The plan, the cost and the order are code.";
  $("offers").replaceChildren(...p.rows.map((row) => {
    const item = el("li", null, row.chosen ? "offer chosen" : "offer");
    const name = el("div", row.label, "name");
    if (row.chosen) name.append(el("span", "Proposed", "badge"));
    const list = el("dl");
    for (const [label, value, cls] of [["Costs more", row.cost], ["Motors can be used", row.usable],
      ["Last robot ready", row.ready], ["Promised day", row.verdict, row.keeps ? "keeps" : "misses"]]) {
      const pair = el("div");
      pair.append(el("dt", label), el("dd", value, cls));
      list.append(pair);
    }
    item.append(name, list);
    if (row.note) item.append(el("p", row.note, "note"));
    return item;
  }));
  $("not-offered").replaceChildren(...p.not_offered.map((line) => el("p", line)));
  $("reading").replaceChildren(...p.reading.flatMap((doc) => {
    const title = doc.from.startsWith("mail") ? "The supplier's mail" : `Quote of maker ${doc.from.slice(-1).toUpperCase()}`;
    const box = el("div", null, "scroll");
    const table = el("table");
    const head = el("tr");
    head.append(el("th", "Field"), el("th", "Read as"), el("th", "Words it came from"));
    table.append(head);
    for (const field of doc.fields) {
      const line = el("tr");
      line.append(el("td", field.name), el("td", field.value), el("td", field.words));
      table.append(line);
    }
    box.append(table);
    const questions = doc.questions.map((q) => el("p", `Question for the sender (not sent): ${q}`, "small"));
    return [el("h3", title), box, ...questions];
  }));
  $("result").hidden = $("reading-box").hidden = false;
}

function showDecision(done) {
  $("changes").replaceChildren(...done.changes.map((c) => {
    const item = el("li");
    const was = el("div", null, "was");
    was.append(el("dt", "Before"), el("div", c.old));
    const now = el("div", null, "now");
    now.append(el("dt", "Now"), el("div", c.new));
    item.append(el("b", c.what), was, now);
    return item;
  }));
  $("by").textContent = `${done.by}, ${done.at}. Chosen: ${done.label}.`;
  $("known").replaceChildren(...done.known.map((k) => el("li", k)));
  $("goes-out").textContent = done.goes_out;
  $("plan-rows").replaceChildren(...done.robots.map((r) => {
    const line = el("tr");
    line.append(el("td", r.robot), el("td", r.old), el("td", r.new));
    return line;
  }));
}

async function find() {
  notice("");
  $("find").disabled = true;
  try {
    const answer = await post("/api/find");
    show(await call("/api/state"));
    proposal = answer.proposal;
    showProposal(proposal);
    const m = answer.mornings;
    $("score").textContent = `${m.total} made-up mornings: right offer in ${m.right}. In ${m.trap} of them the offer `
      + "with the shortest promised days would have missed the date.";
    $("score").hidden = false;
    $("sentence").scrollIntoView({ block: "nearest" });
  } catch (error) {
    forget();
    show(await call("/api/state"));
    notice(error.message);
  }
  $("find").disabled = Boolean(state.decision);
}

async function yes() {
  notice("");
  $("yes").disabled = true;
  try {
    const answer = await post("/api/yes", { proposal: proposal.id, yes: true }, { "If-Match": `"${proposal.version}"` });
    forget();
    show(answer.state);
    if (answer.already) notice("This was already decided. Nothing was done a second time.");
    $("changed").scrollIntoView();
  } catch (error) {
    if (error.status === 412) {
      forget();
      show(await call("/api/state"));
      notice(`Not ordered. ${error.message}`, !state.decision);
    } else {
      notice(error.message);
    }
  }
  $("yes").disabled = false;
}

async function change(path, data) {
  notice("");
  try {
    const next = await post(path, data);
    forget();
    show(next);
  } catch (error) {
    show(await call("/api/state"));
    notice(error.message);
  }
}

const TOUR = [
  ["late", "1 of 4. Pick how late the part is. The supplier's mail changes with it."],
  ["find", "2 of 4. Press this. The shop's plan is worked out again for each offer."],
  ["offers", "3 of 4. Read the offers. A low price or a short promise can still miss the date."],
  ["yes", "4 of 4. Only this button orders. Afterwards you see each old and new value."],
];
let step = -1;

function tour(next) {
  document.querySelector(".pointed")?.classList.remove("pointed");
  step = next;
  $("tour").hidden = step < 0 || step >= TOUR.length;
  if ($("tour").hidden) return;
  const [id, text] = TOUR[step];
  $("tour-text").textContent = text;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close" : "Next";
  const target = $(id);
  if (target.offsetParent) {
    target.classList.add("pointed");
    target.scrollIntoView({ block: "center" });
  }
}

$("find").onclick = find;
$("yes").onclick = yes;
$("reset").onclick = () => change("/api/reset");
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
for (const radio of document.querySelectorAll("input[name=late]")) {
  radio.onchange = () => change("/api/mail", { late: Number(radio.value) });
}
call("/api/state").then(show).catch((error) => notice(error.message));
