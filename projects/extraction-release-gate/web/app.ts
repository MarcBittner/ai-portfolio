import { DOCS, LABELS, RUNS, type Doc, type Run } from "./data.ts";
import { gate, scoreRun, toCsv, type Cell, type Score } from "./gate.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
let docs: Doc[] = [];
let runs: Record<"current" | "candidate", Run>;
let fixes: Record<"current" | "candidate", Record<string, number>>;

function el(tag: string, text = "", cls = ""): HTMLElement {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const runName = () => $<HTMLSelectElement>("run").value as "current" | "candidate";
const doc = () => docs.find((d) => d.id === $<HTMLSelectElement>("doc").value)!;
const money = (n: number | null) => (n === null ? "no value" : "$" + n.toLocaleString("en-US"));

function input(label: string, value: string, type: string, change: (v: string) => void): HTMLElement {
  const wrap = el("label", label);
  const box = document.createElement("input");
  box.type = type;
  box.value = value;
  box.addEventListener("change", () => change(box.value));
  wrap.append(box);
  return wrap;
}

function scoreCard(title: string, s: Score): HTMLElement {
  const card = el("div", "", "card");
  card.append(el("strong", title), el("div", `${s.correct} of ${s.total} figures correct`),
    el("div", `${s.caught} wrong values caught by a check`),
    el("div", `${s.silent} wrong values that pass every check`, s.silent ? "bad" : "ok"),
    el("div", `${s.extra} correct values held anyway`));
  return card;
}

function figure(c: Cell): HTMLElement {
  const silent = !c.correct && !c.flags.length;
  const card = el("div", "", "card" + (c.flags.length ? " held" : "") + (silent ? " silent" : ""));
  card.append(el("strong", `${LABELS[c.field]}: ${money(c.answer.value)}`));
  if (c.flags.length) for (const f of c.flags) card.append(el("div", "Held: " + f.text, "bad"));
  else card.append(el("div", silent ? "Passes every check, but the labelled answer differs." : "Passes every check.", silent ? "bad" : "ok"));
  const set = (value: number | null, quote: string) => {
    (runs[runName()][doc().id] ??= {})[c.field] = { value, quote };
    delete fixes[runName()][`${c.doc}.${c.field}`];
    render();
  };
  card.append(
    input(`${LABELS[c.field]}: value the model returned`, c.answer.value === null ? "" : String(c.answer.value), "number", (v) => set(v === "" ? null : Number(v), c.answer.quote)),
    input(`${LABELS[c.field]}: quote the model gave`, c.answer.quote, "text", (v) => set(c.answer.value, v)));
  return card;
}

function render(): void {
  const scores = { current: scoreRun(docs, runs.current), candidate: scoreRun(docs, runs.candidate) };
  $("scores").replaceChildren(scoreCard("Current prompt", scores.current), scoreCard("New prompt", scores.candidate));
  const v = gate(scores.current, scores.candidate, Math.max(0, Number($<HTMLInputElement>("limit").value) || 0));
  const verdict = $("verdict");
  verdict.className = v.ship ? "ok" : "bad";
  verdict.replaceChildren(el("div", v.ship ? "SHIP the new prompt." : "HOLD the new prompt."), ...v.reasons.map((r) => el("div", r)));

  const score = scores[runName()];
  $("cells").replaceChildren(...score.cells.filter((c) => c.doc === doc().id).map(figure));

  const mine = fixes[runName()];
  const held = score.cells.filter((c) => c.flags.length);
  const rows = held.map((c) => {
    const key = `${c.doc}.${c.field}`;
    const card = el("div", "", "card" + (key in mine ? "" : " held"));
    const name = docs.find((d) => d.id === c.doc)!.name;
    card.append(el("strong", `${name} · ${LABELS[c.field]}`), el("div", `Model: ${money(c.answer.value)}. ${c.flags[0]!.text}`),
      input(`Correct value for ${name}, ${LABELS[c.field]}`, key in mine ? String(mine[key]) : "", "number", (value) => {
        if (value === "") delete mine[key];
        else mine[key] = Number(value);
        render();
      }));
    if (key in mine) card.append(el("div", "Reviewed.", "ok"));
    return card;
  });
  $("queue").replaceChildren(el("p", `${held.filter((c) => !(`${c.doc}.${c.field}` in mine)).length} figure(s) waiting.`), ...rows);
  $("csv").textContent = toCsv(docs, score, mine);
}

function reset(): void {
  docs = structuredClone(DOCS);
  runs = structuredClone(RUNS);
  fixes = { current: {}, candidate: {} };
  $<HTMLInputElement>("limit").value = "0";
  $<HTMLSelectElement>("run").value = "candidate";
  $<HTMLSelectElement>("doc").value = docs[0]!.id;
  $<HTMLTextAreaElement>("text").value = docs[0]!.text;
  $("csv").hidden = true;
  render();
}

const TOUR: [string, string][] = [
  ["s-gate", "Step 1 of 4. The new prompt gets more figures right, yet it is held: one wrong value would pass every check."],
  ["s-figures", "Step 2 of 4. Each figure carries the words it was read from. Change a value or a quote, or edit the document, and the checks run again. A red border marks an error no check sees."],
  ["s-queue", "Step 3 of 4. Held figures wait here. Type the right value and it is marked as reviewed by a person."],
  ["s-queue", "Step 4 of 4. Press Show export: held figures stay blank until reviewed."],
];
let step = -1;
function tour(n: number): void {
  document.querySelector(".touring")?.classList.remove("touring");
  step = n < TOUR.length ? n : -1;
  $("tourbox").hidden = step < 0;
  document.body.classList.toggle("tour-open", step >= 0);
  if (step < 0) return;
  const [id, text] = TOUR[step]!;
  $("tourtext").textContent = text;
  $("next").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  $(id).classList.add("touring");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
}

$<HTMLSelectElement>("doc").replaceChildren(...DOCS.map((d) => new Option(d.name, d.id)));
$("doc").addEventListener("change", () => { $<HTMLTextAreaElement>("text").value = doc().text; render(); });
$("run").addEventListener("change", render);
$("limit").addEventListener("change", render);
$("text").addEventListener("input", () => { doc().text = $<HTMLTextAreaElement>("text").value; render(); });
$("reset").addEventListener("click", reset);
$("export").addEventListener("click", () => { $("csv").hidden = false; });
$("tour").addEventListener("click", () => tour(0));
$("next").addEventListener("click", () => tour(step + 1));
$("endtour").addEventListener("click", () => tour(TOUR.length));
reset();
