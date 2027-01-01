"use strict";
const $ = (id) => document.getElementById(id);
let mails = [];
let current = null; // the last answer from the server, and the mail and limit it was for
let tourStep = 0;
let pendingKey = null;

const TOUR = [
  "Step 1 of 4. A supplier says we paid too little. Press “Check this claim”.",
  "Step 2 of 4. The warehouse list is 40 boxes short, so it asks instead of guessing. Press “Yes, they arrived”.",
  "Step 3 of 4. Paid and written in the ledger. Now the supplier writes again about the same delivery. Press “Check the reminder”.",
  "Step 4 of 4. It did not ask twice. The table at the bottom shows how often it is wrong on 60 old claims. Press “Close tour”.",
];

function showTour(step) {
  tourStep = step;
  $("tour").hidden = step === 0;
  $("tourNext").hidden = step !== 3;
  if (step) $("tourText").textContent = TOUR[step - 1];
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "That was not accepted. Check what you typed.");
  }
  return data;
}

function limit() {
  const dollars = $("dollars"), percent = $("percent");
  for (const [box, name] of [[dollars, "dollar limit (0 to 500)"], [percent, "percent limit (0 to 5)"]]) {
    if (box.value === "" || !box.validity.valid && !box.validity.stepMismatch) throw new Error(`Set the ${name}.`);
  }
  return { dollars: Number(dollars.value), percent: Number(percent.value) };
}

function list(id, lines, empty) {
  const items = (lines.length ? lines : [empty]).map((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  });
  $(id).replaceChildren(...items);
}

function showLedger(lines) {
  list("ledger", lines.map((x) =>
    `Line ${x.n}: invoice ${x.invoice}, ${x.amount}${x.by ? `, after ${x.by} answered` : ", decided alone"}`),
  "Nothing written yet.");
}

function money(value) {
  return value === null ? "not stated" : `$${(value / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}`;
}

function show(data) {
  const titles = { pay: `Pay ${data.amount}`, refuse: "Refuse", person: "A person has to decide" };
  $("result").hidden = false;
  $("stale").hidden = true;
  $("verdict").className = `verdict ${data.verdict}`;
  $("verdictTitle").textContent = titles[data.verdict];
  $("reason").textContent = data.reason;
  $("again").textContent = data.written_before ? "Already in the ledger. It was not written again." : "";
  const q = data.question;
  pendingKey = q && q.key;
  $("ask").hidden = !q;
  if (q) {
    $("question").textContent = q.text;
    $("answerForm").hidden = !q.key;
    $("onBox").hidden = q.kind !== "arrival";
    $("yes").textContent = q.yes || "";
    $("no").textContent = q.no || "";
  }
  const mail = data.mail;
  const lines = [
    `Invoice: ${mail.invoice || "none named"}`,
    `It says we paid ${money(mail.paid_cents)} and ${money(mail.due_cents)} was due.`,
    ...mail.instructions.map((s) => `Ignored, because a mail cannot order a payment: “${s}”`),
  ];
  list("mailLines", lines, "");
  $("readBy").textContent = mail.read_by === "recorded"
    ? "Read by: a recorded answer of a Claude model, checked against the mail."
    : "Read by: plain rules, because this mail differs from the samples.";
  list("sheetLines", data.sheet, "No row for this delivery.");
  list("orderLines", data.order, "Nothing found.");
  const failed = data.calls.filter((s) => s !== 200 && s !== 404).length;
  $("calls").textContent = failed ? `The order system answered with an error ${failed === 1 ? "once" : `${failed} times`} and was asked again.` : "";
  showLedger(data.ledger);
}

async function run(path, body, buttons) {
  $("error").textContent = "";
  buttons.forEach((b) => { b.disabled = true; });
  try {
    const data = await api(path, body);
    current = body;
    show(data);
    $("verdict").scrollIntoView({ behavior: "smooth", block: "start" });
    return data;
  } catch (error) {
    $("error").textContent = error.message;
    $("error").scrollIntoView({ block: "center" });
    return null;
  } finally {
    buttons.forEach((b) => { b.disabled = false; });
  }
}

async function counts() {
  let at;
  try { at = limit(); } catch (error) { $("error").textContent = error.message; return; }
  const data = await api(`/api/past?dollars=${at.dollars}&percent=${at.percent}`);
  $("r1").textContent = data.with_sheet.right;
  $("w1").textContent = data.with_sheet.wrong;
  $("p1").textContent = data.with_sheet.person;
  $("r2").textContent = data.without_sheet.right;
  $("w2").textContent = data.without_sheet.wrong;
  $("p2").textContent = data.without_sheet.person;
  const kinds = data.with_sheet.wrong_kinds.map((k) => `${k.count} x ${k.kind}`).join("; ");
  const two = data.without_sheet, three = data.with_sheet;
  const compare = two.wrong > three.wrong
    ? `Without the warehouse list fewer claims reach a person, but ${two.wrong} are decided wrongly instead of ${three.wrong}. ` : "";
  $("wrongKinds").textContent = compare + (kinds ? `Wrong even with the warehouse list: ${kinds}.` : "");
}

function choose(index) {
  $("pick").value = String(index);
  $("mail").value = mails[index].text;
  changed();
}

function changed() {
  if (current) $("stale").hidden = false;
}

async function reset() {
  await api("/api/reset", {});
  current = null;
  $("form").reset();
  $("by").value = "warehouse lead";
  $("on").value = "2026-12-14";
  $("note").value = "";
  choose(0);
  $("result").hidden = true;
  $("error").textContent = "";
  showLedger([]);
  showTour(0);
  await counts();
  window.scrollTo(0, 0);
}

async function answer(agreed) {
  const body = {
    ...current, question: pendingKey, agreed, by: $("by").value.trim(),
    on: agreed && !$("onBox").hidden ? $("on").value : "", note: $("note").value,
  };
  if (!body.by) { $("error").textContent = "Say who is answering."; $("error").scrollIntoView({ block: "center" }); return; }
  const data = await run("/api/answer", body, [$("yes"), $("no")]);
  if (data && tourStep === 2) showTour(3);
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  let body;
  try { body = { mail: $("mail").value, ...limit() }; } catch (error) { $("error").textContent = error.message; return; }
  const data = await run("/api/check", body, [$("go")]);
  if (!data) return;
  if (tourStep === 1) showTour(2);
  else if (tourStep === 3) showTour(4);
});
$("pick").addEventListener("change", () => choose(Number($("pick").value)));
$("mail").addEventListener("input", changed);
for (const id of ["dollars", "percent"]) $(id).addEventListener("change", () => { $("error").textContent = ""; changed(); counts(); });
$("yes").addEventListener("click", () => answer(true));
$("no").addEventListener("click", () => answer(false));
$("wipe").addEventListener("click", reset);
$("tourStart").addEventListener("click", async () => { await reset(); showTour(1); });
$("tourNext").addEventListener("click", () => {
  choose(1);
  $("form").requestSubmit();
});
$("tourClose").addEventListener("click", () => showTour(0));

(async () => {
  const data = await api("/api/start");
  mails = data.mails;
  $("pick").replaceChildren(...mails.map((m, i) => new Option(m.title, String(i))));
  choose(0);
  showLedger(data.ledger);
  await counts();
})();
