"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const pct = (right, n) => Math.round((100 * right) / n) + "%";
let state;
let answers = [];

const open = () => state.queue.filter((q) => !answers.some((a) => a.doc === q.doc && a.field === q.field));
const rightChoice = (q) => q.choices.findIndex((c) => c.value === state.docs[q.doc].right[q.field]);

function monitor() {
  const c = state.current;
  $("trained").textContent = `Trained on ${state.trained_on} labelled documents from two administrators. Tested on ${state.test_docs} separate ones: ${c.right} of ${c.n} fields right.`;
  $("admins").replaceChildren(...Object.entries(c.admins).map(([k, [right, n]]) => {
    const card = el("div", undefined, "card");
    card.append(el("span", state.admins[k] + (k === "C" ? " (new layout)" : "")), el("b", pct(right, n), right / n < 0.9 ? "down" : "up"), el("span", `${right} of ${n} test fields`));
    return card;
  }));
  const rows = Object.entries(c.fields).map(([k, [right, n]]) => [state.labels[k], `${right}/${n}`]);
  const misses = c.misses.slice(0, 8).map((m) => [`${m.doc} · ${m.field}`, `picked ${m.got}, should be ${m.want}`]);
  $("fields").replaceChildren(table(["Field", "Right"], rows), table(["Example miss", "What happened"], misses));
}

function table(head, rows) {
  const t = el("table");
  const tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr);
  rows.forEach((r) => {
    const line = el("tr");
    r.forEach((cell) => line.append(cell instanceof Node ? cell : el("td", cell)));
    t.append(line);
  });
  return t;
}

function review() {
  const rest = open();
  $("count").textContent = `${answers.length} field(s) answered, ${rest.length} left.`;
  $("bulk").disabled = $("careless").disabled = !rest.length;
  if (!rest.length) return $("item").replaceChildren(el("p", "Every incoming field has an answer."));
  const q = rest[0];
  const doc = el("div", undefined, "doc");
  doc.append(...state.docs[q.doc].lines.map((l, i) => el("div", l, i === q.choices[q.picked].line ? "hit" : "")));
  const row = el("div", undefined, "row");
  q.choices.forEach((c, i) => {
    const b = el("button", c.value, "pick" + (i === q.picked ? " model" : ""));
    b.onclick = () => { answer(q, i); review(); };
    row.append(b);
  });
  const h = el("p");
  h.append(el("strong", `Which is "${q.label}"?`), ` Model picked ${q.choices[q.picked].value}, lead over second choice ${q.margin}.`);
  $("item").replaceChildren(h, doc, row);
}

function answer(q, choice) {
  answers.push({ doc: q.doc, field: q.field, choice });
  $("result").replaceChildren(el("p", "Answers changed. Retrain to compare."));
}

function bulk(pick) {
  open().slice(0, 6).forEach((q) => answer(q, pick(q)));
  review();
}

function result(r) {
  const rows = Object.entries(r.current.fields).map(([k, [was, n]]) => {
    const now = r.candidate.fields[k][0];
    return [state.labels[k], `${was}/${n}`, el("td", `${now}/${n}${now > was ? " up" : now < was ? " worse" : ""}`, now > was ? "up" : now < was ? "down" : "")];
  });
  $("result").replaceChildren(
    el("p", `${r.verdict === "SHIP" ? "Ship it" : "Hold it"}`, "verdict " + r.verdict),
    el("p", `${r.why} In use: ${pct(r.current.right, r.current.n)}. New version with ${r.corrections} correction(s): ${pct(r.candidate.right, r.candidate.n)}.`),
    table(["Field", "In use", "New"], rows));
}

async function retrain() {
  $("retrain").disabled = true;
  try {
    const res = await fetch("/api/retrain", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ corrections: answers }) });
    if (!res.ok) throw new Error((await res.json()).detail);
    const r = await res.json();
    state.queue = r.queue;
    result(r);
    review();
  } catch (e) {
    $("result").replaceChildren(el("p", `Could not retrain: ${e.message}`, "down"));
  }
  $("retrain").disabled = false;
}

const STEPS = [
  ["s-monitor", "The model in use reads the two layouts it learned almost perfectly and fails on the new administrator's. That gap is what monitoring has to show."],
  ["s-review", "The fields the model is least sure of come first. Tap the right value, or use “Answer the next 6 correctly for me” a few times."],
  ["s-gate", "Press “Retrain and compare”. The new version is trained on your answers and scored on documents it never saw."],
  ["s-gate", "Now try “Start over”, then “Answer 6 carelessly” and retrain: the gate holds a version that learned from bad labels."],
];
let step = -1;
function tour(n) {
  step = n;
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  $("tour").hidden = n < 0 || n >= STEPS.length;
  if ($("tour").hidden) return;
  const [id, text] = STEPS[n];
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
  $("tour-text").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("tour-next").textContent = n === STEPS.length - 1 ? "Done" : "Next";
}

async function start() {
  state = await (await fetch("/api/state")).json();
  monitor();
  review();
  $("bulk").onclick = () => bulk(rightChoice);
  $("careless").onclick = () => bulk((q) => (rightChoice(q) + 1) % q.choices.length);
  $("reset").onclick = () => { location.reload(); };
  $("retrain").onclick = retrain;
  $("tour-start").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(step + 1);
  $("tour-close").onclick = () => tour(-1);
}
start();
