"use strict";
const $ = (id) => document.getElementById(id);
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
const percent = (x) => Math.round(x * 100) + "%";
const points = (x) => (x >= 0 ? "+" : "−") + Math.abs(Math.round(x * 100));
const READERS = {
  recorded: "recorded answers of a Claude model",
  live: "a live model, answering when this server started",
  rules: "a word-matching rule, because no recorded answer fits",
};
let board = null;
let letters = [];
const struck = new Set();
let sent = false;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function row(cells, cls) {
  const tr = el("tr", undefined, cls);
  cells.forEach((c, i) => tr.append(el("td", c, c.length > 40 && i === cells.length - 1 ? "note" : undefined)));
  return tr;
}

async function api(path, body) {
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  if (path === "/api/requests") options.method = "POST";
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The server did not answer. Try again.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Try again.");
  return data;
}

function fail(error) {
  $("error").textContent = error.message;
  $("error").hidden = false;
  $("error").scrollIntoView({ block: "center" });
}

function showBoard() {
  const top = board.most_money;
  const many = board.most_people;
  $("money-step").textContent = top.name;
  $("money-sum").textContent = `${money(top.money)} · ${top.people} people`;
  $("people-step").textContent = many.name;
  $("people-sum").textContent = `${many.people} people · ${money(many.money)}`;
  const s = board.suspect;
  const cleared = s.gap_same_mix < 0.03;
  $("why").replaceChildren(
    el("b", "Why: "),
    `${board.reason.text} on ${board.reason.count} of those ${top.people}, more than any other reason. `,
    cleared ? `"Paperwork" is the doctor's signed order for the supplies. The ${s.channel} sales channel looks worse at finishing paperwork, but only because more of the people it brings are on Medicare, the US insurance for older people.`
      : `${s.channel} also does worse.`,
  );
  $("steps").replaceChildren(...board.steps.map((x) =>
    row([x.name, String(x.people), money(x.money)], x.step === top.step ? "hot" : undefined)));
  $("reasons-title").textContent = `Why orders stop at "${top.name}"`;
  $("reader").textContent = READERS[board.reader];
  const most = board.reasons[0].count;
  $("reasons").replaceChildren(...board.reasons.map((r) => {
    const li = el("li", undefined, r.doctor ? "doctor" : "");
    const line = el("div");
    line.append(el("span", r.text[0].toUpperCase() + r.text.slice(1) + (r.doctor ? " (doctor's office can fix)" : "")), el("b", String(r.count)));
    const bar = el("i");
    bar.style.width = (100 * r.count) / most + "%";
    li.append(line, bar);
    return li;
  }));
  $("channel-title").textContent = `Is ${s.channel} the problem?`;
  $("channel-text").textContent =
    `As counted, ${s.channel} is ${Math.round(s.gap_raw * 100)} points worse than the other channels at finishing paperwork. ` +
    `It brings more Medicare orders. At the same insurer mix the gap is ${Math.round(Math.abs(s.gap_same_mix) * 100)} points` +
    (cleared ? ": the channel is as good as the others." : ": part of the problem remains.");
  $("channels").replaceChildren(...board.channels.map((c) =>
    row([c.channel, percent(c.medicare_share), percent(c.raw), percent(c.same_mix)], c.channel === s.channel ? "hot" : undefined)));
  const total = board.saveable.reduce((sum, o) => sum + o.stake, 0);
  $("saveable-count").textContent =
    `${board.saveable.length} orders at this step wait on something a doctor's office can send: ${money(total)} at stake.`;
  $("saveable").replaceChildren(...board.saveable.map((o) =>
    row([o.order, money(o.stake), o.missing, String(o.waiting_days), o.note])));
  const m = board.measure;
  $("measure").textContent =
    `On ${m.of} labelled notes: ${m.right} right, ${m.wrong} wrong, ${m.not_clear} answered "not clear" when a reason was there. ` +
    `${m.said_unclear_rightly} of the right answers were "not clear" for a note that gives no reason. ` +
    `A word-matching rule got ${m.word_rule_right} right.`;
  $("misses").replaceChildren(...m.misses.map((x) => el("li", `"${x.note}" is ${x.label}; the model said ${x.model}.`)));
  $("to-save").textContent = `${board.saveable.length} of those ${top.people} orders can still be saved, because a doctor's office can send what they lack.`;
  $("prepare").disabled = false;
}

function updateSend() {
  const n = letters.length - struck.size;
  $("send").textContent = `Send approved (${n}) and run four weeks`;
  $("send").disabled = sent || n === 0;
  $("approve-all").disabled = $("strike-all").disabled = sent;
  $("send-why").textContent = sent
    ? "Already sent. Press Reset sample data to choose again."
    : n === 0 ? "Approve at least one request to send." : "";
}

function letter(r) {
  const li = el("li");
  const head = el("div", undefined, "head");
  const toggle = el("button");
  head.append(el("b", `${r.order} · ${money(r.stake)}`), toggle);
  li.append(head, el("p", r.text, "letter"), el("p", `Worker's note: ${r.note}`, "small"));
  if (r.check) li.append(el("p", `Check this one: a word-matching check reads the note as "${r.check}".`, "flag"));
  li.paint = () => {
    const off = struck.has(r.order);
    li.className = off ? "struck" : "";
    toggle.textContent = off ? "Struck. Approve again" : "Approved. Strike";
    toggle.disabled = sent;
  };
  toggle.onclick = () => {
    if (struck.has(r.order)) struck.delete(r.order);
    else struck.add(r.order);
    li.paint();
    updateSend();
  };
  li.paint();
  return li;
}

function paintAll() {
  [...$("letters").children].forEach((li) => li.paint());
  updateSend();
}

function showResult(r) {
  const e = r.effect;
  const titles = {
    helps: "Asking helped.",
    hurts: "Fewer came back when asked.",
    "cannot tell": "Cannot be told yet.",
  };
  $("verdict").textContent = titles[e.verdict];
  if (e.low === null) {
    $("effect-detail").textContent = "With one approved request there is no second half to compare with.";
  } else {
    $("effect-detail").textContent =
      `In the first two weeks, paperwork came back on ${e.first_in} of ${e.first_n} orders asked in week 1 ` +
      `(${percent(e.first_in / e.first_n)}), and on ${e.later_in} of ${e.later_n} not yet asked ` +
      `(${percent(e.later_in / e.later_n)}). The difference is ${points(e.diff)} points. ` +
      `The true difference very likely (95%) lies between ${points(e.low)} and ${points(e.high)} points` +
      (e.verdict === "cannot tell" ? ", a range that includes zero." : ".");
  }
  $("moved").textContent =
    `After four weeks: ${r.approved} sent, ${r.struck} struck. Orders stopped at this step ${r.people_before} → ${r.people_after}. ` +
    `Money standing still ${money(r.money_before)} → ${money(r.money_after)}. Some would have come back unasked, ` +
    `and these orders still have to be shipped.`;
  $("weeks").replaceChildren(...r.weeks.map((w) =>
    row([String(w.week), String(w.sent), String(w.completed), money(w.money_back)])));
  $("money-sum").textContent = `${money(r.money_before)} → ${money(r.money_after)} after four weeks`;
  $("result").hidden = false;
  $("result").scrollIntoView();
}

$("prepare").onclick = async () => {
  try {
    if (!letters.length) {
      letters = (await api("/api/requests", { reader: board.reader })).requests;
      $("letters").replaceChildren(...letters.map(letter));
      const flagged = letters.filter((r) => r.check).length;
      $("request-flag").textContent = flagged
        ? `Marked "Check this one", because a simple word-matching check reads the note differently: ${flagged}.`
        : "A simple word-matching check disagrees with none of these readings.";
      updateSend();
    }
    $("error").hidden = true;
    $("requests").hidden = false;
    $("reset").hidden = false;
    $("requests").scrollIntoView();
    if (step === 1) tourGo(2);
    else tourPaint();
  } catch (error) {
    fail(error);
  }
};

$("approve-all").onclick = () => { struck.clear(); paintAll(); };
$("strike-all").onclick = () => { letters.forEach((r) => struck.add(r.order)); paintAll(); };

$("send").onclick = async () => {
  $("send").disabled = true;
  try {
    const approved = letters.filter((r) => !struck.has(r.order)).map((r) => r.order);
    const result = await api("/api/run", { reader: board.reader, approved });
    sent = true;
    paintAll();
    $("error").hidden = true;
    showResult(result);
    if (step === 2) tourGo(3);
    else tourPaint();
  } catch (error) {
    updateSend();
    fail(error);
  }
};

async function start() {
  letters = [];
  struck.clear();
  sent = false;
  $("prepare").disabled = true;
  $("requests").hidden = $("result").hidden = $("error").hidden = $("reset").hidden = true;
  $("letters").replaceChildren();
  closeTour();
  try {
    board = await api("/api/board");
    showBoard();
  } catch (error) {
    fail(error);
  }
}

$("reset").onclick = async () => {
  await start();
  window.scrollTo(0, 0);
};

const TOUR = [
  ["1 of 4. Two different steps lead: one loses the most money, the other the most people.", "first", () => true],
  ["2 of 4. Press Prepare the requests. One note per order, naming the missing item.", "prepare", () => true],
  ["3 of 4. Strike any you would not send, then press Send approved, below the list.", "requests",
    () => letters.length > 0, "Press Prepare the requests to go on."],
  ["4 of 4. The result: did asking work, and how sure can we be?", "result",
    () => sent, "Send the approved requests to go on."],
];
let step = -1;

function tourPaint() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  if (step < 0) return;
  const [text, target] = TOUR[step];
  const next = TOUR[step + 1];
  $("tour-text").textContent = text;
  const blocked = next && !next[2]();
  $("tour-next").disabled = Boolean(blocked);
  $("tour-why").textContent = blocked ? next[3] : "";
  $("tour-next").textContent = next ? "Next" : "Close tour";
  $(target).classList.add("spot");
}

function tourGo(n) {
  step = n;
  $("tour").hidden = false;
  document.body.classList.add("touring");
  tourPaint();
  $(TOUR[step][1]).scrollIntoView({ block: step === 1 ? "center" : "start" });
}

function closeTour() {
  step = -1;
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  tourPaint();
}

$("tour-open").onclick = () => tourGo(0);
$("tour-next").onclick = () => (step === TOUR.length - 1 ? closeTour() : tourGo(step + 1));

start();
