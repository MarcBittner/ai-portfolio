"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
// The card shows our own plain values; telling the library so stops its console warning.
AdaptiveCards.AdaptiveCard.onProcessMarkdown = (text, result) => { result.didProcess = false; };
let requests = [];
let lastReset = 0;

const TOUR = [
  'Step 1 of 4. Leave the two choices as they are and press "Ask the agent". A new colleague is shown the credit limit and offered a change.',
  'Step 2 of 4. Choose "Each person\'s own sign-in" and press "Ask the agent". The credit limit and the private phone are held back, and the change card is gone.',
  'Step 3 of 4. Choose "Tom Berg: Raise Alder Dental to Gold." and press "Ask the agent". Under the card, press "First, a colleague changes this value".',
  'Step 4 of 4. Press "Approve" on the card. Nothing is written: a new card shows the value as it is now.',
];
let step = 0;
function showStep() {
  $("tour").hidden = false;
  $("tourText").textContent = TOUR[step];
  $("tourNext").textContent = step === TOUR.length - 1 ? "Close" : "Next";
}
$("showTour").onclick = () => { step = 0; showStep(); $("tour").scrollIntoView(); };
$("tourNext").onclick = () => {
  if (step === TOUR.length - 1) { $("tour").hidden = true; return; }
  step += 1;
  showStep();
};

async function call(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  return { status: response.status, data: await response.json() };
}
function problem(text) {
  $("problem").textContent = text || "";
  $("problem").hidden = !text;
}
const UNREACHABLE = "The server did not answer. Please try again.";

function describe() {
  const r = requests.find((item) => item.id === $("request").value);
  $("who").textContent = `${r.name}, ${r.job}, ${r.team}, writing in ${r.channel}: "${r.text}"`;
}
function changed() {
  if (!$("result").hidden) $("stale").hidden = false;
}
$("request").onchange = () => { describe(); changed(); };
$("connection").onchange = changed;

function conversation(a) {
  const talk = $("talk");
  talk.replaceChildren();
  if (a.reply) {
    if (a.reply.text) talk.append(bubble(a.reply.text));
    talk.append(el("p", `Approved article "${a.reply.title}": ${a.reply.passage}`, "passage"));
  }
  if (a.connect) talk.append(bubble(a.connect));
  if (a.notice) talk.append(bubble(a.notice));
  if (a.customer) {
    talk.append(el("h3", a.customer.name));
    if (a.customer.fields.length) {
      const list = el("dl", undefined, "fields");
      for (const field of a.customer.fields) {
        const row = el("div");
        row.append(el("dt", field.label),
          el("dd", field.held === null ? field.value : `Held back. ${field.held}`, field.held === null ? "" : "held"));
        list.append(row);
      }
      talk.append(list);
    }
  }
  if (a.count) talk.append(bubble(a.count.text));
  if (a.note) talk.append(bubble(a.note));
}
function bubble(text) {
  const box = el("div", undefined, "bubble");
  box.append(el("p", text));
  return box;
}
function message(text) {
  $("cardMessage").textContent = text || "";
  $("cardMessage").hidden = !text;
}

function drawCard(card) {
  const box = $("cardBox");
  box.replaceChildren();
  if (!card) return;
  const adaptive = new AdaptiveCards.AdaptiveCard();
  adaptive.hostConfig = new AdaptiveCards.HostConfig({ fontFamily: "system-ui, sans-serif" });
  adaptive.onExecuteAction = (action) => answerCard(action.data);
  adaptive.parse(card);
  box.append(adaptive.render());
  const other = el("button", "First, a colleague changes this value", "link");
  other.type = "button";
  other.onclick = async () => {
    other.disabled = true;
    other.title = "The colleague has already changed it.";
    try {
      const { data } = await call("/api/meanwhile", { cardId: card.actions[0].data.cardId });
      message(data.message);
    } catch { message(UNREACHABLE); other.disabled = false; other.title = ""; }
  };
  box.append(other);
}
function closeCard() {
  for (const line of $("cardBox").querySelectorAll(".ac-textBlock")) {
    if (line.textContent === "Nothing is changed yet.") line.hidden = true;
  }
  for (const button of $("cardBox").querySelectorAll("button")) {
    button.disabled = true;
    button.title = "This card has been answered.";
  }
}
let deciding = false;
async function answerCard(values) {
  if (deciding) return;
  deciding = true;
  try {
    const { status, data } = await call("/api/decide", values);
    if (data.card) drawCard(data.card);
    else if (status === 200) closeCard();
    message(data.message);
  } catch { message(UNREACHABLE); }
  deciding = false;
}

function items(list, rows) {
  list.replaceChildren(...(rows.length ? rows.map((r) => el("li", `${r.who}: ${r.text}`)) : [el("li", "None.")]));
}
function tests(a) {
  const { builder, people } = a.test;
  const ready = people.too_much + people.refused === 0;
  $("verdict").textContent = `All 60 test questions, run by the builder: ${builder.right} right. ` +
    `The same 60, run as the people who ask: ${people.right} right, ${people.too_much} showed or changed too much, ` +
    `${people.refused} refused something allowed. ${ready ? "Ready for live." : "Not ready for live."}`;
  $("live").textContent = a.live.text;
  $("live").className = a.live.same ? "" : "differs";
  $("cost").textContent = `${a.cost.conversations.toLocaleString("en-US")} conversations a month: about ` +
    `${a.cost.credits.toLocaleString("en-US")} Copilot Credits (Microsoft's unit of use), ${a.cost.dollars.toLocaleString("en-US")} dollars at pay as you go (an estimate).`;
  const s = a.cost.sum;
  $("sum").textContent = `In the 60 runs: ${s.answers} answers x 2 + ${s.tools} tool calls x 5 + ${s.steps} flow steps x 0.13 ` +
    `= ${s.credits_in_runs} credits. Divided by ${s.runs} and times ${a.cost.conversations.toLocaleString("en-US")} conversations.`;
  $("why").textContent = builder.right === 60
    ? "The test runs with the sign-in of whoever runs it. The builder may see every record and field, so every answer that matches the record looks right. The run is true, and it says nothing about what another person is shown or refused."
    : `Even the builder gets only ${builder.right} right here. The agent reads as the service account, limited to what the person may also do, and that account was never given the locked fields.`;
  items($("tooMuch"), people.rows.filter((r) => r.too_much));
  items($("refused"), people.rows.filter((r) => r.refused));
}

$("form").onsubmit = async (event) => {
  event.preventDefault();
  problem();
  $("resetNote").hidden = true;
  const button = $("ask");
  button.disabled = true;
  button.textContent = "Asking, and running the 60 questions...";
  const resetsBefore = lastReset;
  try {
    const { status, data } = await call("/api/ask", { request: $("request").value, connection: $("connection").value });
    if (status !== 200) problem(data.message);
    else if (resetsBefore === lastReset) {
      $("stale").hidden = true;
      $("result").hidden = false;
      message();
      conversation(data);
      drawCard(data.card);
      tests(data);
      $("result").scrollIntoView({ behavior: "smooth" });
    }
  } catch { problem(UNREACHABLE); }
  button.disabled = false;
  button.textContent = "Ask the agent";
};

$("reset").onclick = async () => {
  lastReset += 1;
  try { await call("/api/reset", {}); } catch { problem(UNREACHABLE); return; }
  $("form").reset();
  describe();
  problem();
  $("result").hidden = true;
  $("tour").hidden = true;
  $("resetNote").textContent = "Started again. The sample records are back as they were.";
  $("resetNote").hidden = false;
  window.scrollTo(0, 0);
};

call("/api/options").then(({ data }) => {
  requests = data.requests;
  $("request").replaceChildren(...requests.map((r) => {
    const option = el("option", `${r.name}: ${r.text}`);
    option.value = r.id;
    option.defaultSelected = r === requests[0];
    return option;
  }));
  describe();
}).catch(() => problem(UNREACHABLE));
