"use strict";
const $ = (id) => document.getElementById(id);
const TAGS = { posted: "✓ Posted", entered: "○ Entered", unchanged: "○ No change", repeat: "↺ Repeat",
  older: "↓ Older", waiting: "‖ Waits" };
const STEPS = [
  "Tour, step 1 of 4: with the menu on “no rule yet”, press “Post the messages”.",
  "Tour, step 2 of 4: press the first message in the list, which waits, to see why.",
  "Tour, step 3 of 4: choose “24 bottles” and press “Approve the rule and post”. Watch the money and the units.",
  "Tour, step 4 of 4: choose “12 bottles” and press “Approve the rule and post”.",
];
let step = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showStep(next) {
  step = next;
  $("tour-text").textContent = STEPS[step] || "Tour done: with 12 bottles in a case all three rows add up.";
  $("tour-close").hidden = step < 3;
}

function table(head, rows) {
  const box = el("div", undefined, "box");
  const t = el("table");
  const top = t.createTHead().insertRow();
  head.forEach(([name, cls]) => top.append(el("th", name, cls)));
  const body = t.createTBody();
  rows.forEach((cells) => {
    const tr = body.insertRow();
    cells.forEach((c, i) => tr.append(el("td", c, head[i][1])));
  });
  box.append(t);
  return box;
}

const money = (cents) => cents ? (cents / 100).toFixed(2) : "";

function details(row) {
  const more = el("div", undefined, "more");
  more.append(el("p", `Message number ${row.message_id}. Variation ID ${row.version} (the version number of the order in this message).`));
  if (row.state === "waiting") {
    more.append(el("p", `What is wrong: ${row.reason.text} Field: ${row.reason.field}. Value: ${row.reason.value}.`));
    if (row.waits_for === "rule") {
      more.append(el("p", "Missing: a rule for how many bottles of hand soap are in one case. Choose one in the menu above."));
    }
  }
  if (row.confirm_bod) {
    const d = el("details");
    d.append(el("summary", "Show the ConfirmBOD (the answer an application writes when it cannot take a message)"), el("pre", row.confirm_bod));
    more.append(d);
  }
  if (row.journal.length) {
    more.append(el("h4", "Journal lines of this order (the ledger’s own entries)"));
    const entries = new Map();
    row.journal.forEach((j) => entries.set(j.entry, [...(entries.get(j.entry) || []), j]));
    entries.forEach((lines, entry) => {
      const rule = lines.find((j) => j.units && j.rule_version);
      more.append(el("p", `Entry ${entry}, from version ${lines[0].variation_id}` +
        (rule ? `, posted with rule version ${rule.rule_version}` : "")));
      more.append(table([["Account"], ["Debit", "num"], ["Credit", "num"], ["Units", "num"]],
        lines.map((j) => [`${j.account} ${j.account_name}`, money(j.debit_cents), money(j.credit_cents),
          j.units ? `${j.units} ${j.item_id}` : ""])));
    });
  } else {
    more.append(el("p", "Nothing of this order is in the ledger."));
  }
  const message = el("details");
  message.append(el("summary", "Show the message"), el("pre", row.xml));
  more.append(message);
  return more;
}

function listRow(row) {
  const li = el("li", undefined, row.state);
  const button = el("button", undefined, "row");
  button.type = "button";
  button.setAttribute("aria-expanded", "false");
  const time = row.received.slice(11, 16);
  const who = el("span", `${row.number}. ${time} · ${row.order} · ${row.site === "NORTH" ? "North" : "South"} · version ${row.version}`, "who");
  const what = el("span");
  what.append(el("span", TAGS[row.state], "tag"), document.createTextNode(" " + row.verdict));
  button.append(who, what);
  let more = null;
  button.addEventListener("click", () => {
    if (more) {
      more.remove();
      more = null;
    } else {
      more = details(row);
      li.append(more);
      if (step === 1 && row.state === "waiting") showStep(2);
    }
    button.setAttribute("aria-expanded", String(Boolean(more)));
  });
  li.append(button);
  return li;
}

function show(data) {
  $("sentence").textContent = data.sentence;
  $("tie-sentence").textContent = data.tie_sentence;
  $("tie-sentence").className = "verdict " + (data.tie.every((r) => r.ok) ? "ok" : "bad");
  const body = document.querySelector("#tie tbody");
  body.replaceChildren();
  data.tie.forEach((r) => {
    const tr = body.insertRow();
    tr.append(el("td", r.label), el("td", r.sales), el("td", r.ledger),
      el("td", r.ok ? "✓ adds up" : "✗ differs", r.ok ? "ok" : "bad"));
  });
  $("rule-note").textContent = data.rule
    ? `Rule version ${data.rule.version}: 1 case = ${data.rule.factor} bottles. Proposed by the ${data.rule.proposed_by}, ` +
      `approved by the ${data.rule.approved_by} (you, in this demo), from January 4, 08:00. Waiting messages were then sent in again.`
    : "";
  $("rows").replaceChildren(...data.rows.map(listRow));
  $("result").hidden = false;
}

function clearResult() {
  $("result").hidden = true;
  $("error").hidden = true;
}

async function go() {
  const rule = $("rule").value;
  $("go").disabled = true;
  $("error").hidden = true;
  try {
    const reply = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rule }) });
    if (!reply.ok) throw new Error(String(reply.status));
    show(await reply.json());
    if (step < 3 && rule === "24") showStep(3);
    else if (step === 0 && rule === "none") showStep(1);
    else if (step === 1 && rule === "12") showStep(0);
    else if (step === 3 && rule === "12") showStep(4);
    document.querySelector(".controls").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch {
    clearResult();
    $("error").textContent = "The messages could not be posted. Press the button again.";
    $("error").hidden = false;
  } finally {
    $("go").disabled = false;
  }
}

function label() {
  $("go").textContent = $("rule").value === "none" ? "Post the messages" : "Approve the rule and post";
}

$("rule").addEventListener("change", () => { label(); clearResult(); });
$("go").addEventListener("click", go);
$("tour-close").addEventListener("click", () => { $("tour").hidden = true; });
$("reset").addEventListener("click", () => {
  $("rule").value = "none";
  label();
  clearResult();
  $("tour").hidden = false;
  showStep(0);
  window.scrollTo(0, 0);
});

fetch("/api/count").then((r) => r.json()).then((c) => {
  $("count").textContent = `${c.deliveries} deliveries, shuffled: ours ended right in ${c.ours}, by message id alone in ${c.usual}.`;
});
label();
