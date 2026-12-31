import { RUNS, STUDENTS, SKILLS, type Call, type Student } from "./data.ts";
import { check, cost, gate, payload, score, toCsv, type Score } from "./gate.ts";

type Run = "current" | "candidate";
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
let students: Student[] = [];
let runs: Record<Run, Record<string, Call>>;

function el(tag: string, text = "", cls = ""): HTMLElement {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const num = (id: string) => Math.max(0, Number($<HTMLInputElement>(id).value) || 0);
const runName = () => $<HTMLSelectElement>("run").value as Run;
const student = () => students.find((s) => s.code === $<HTMLSelectElement>("student").value)!;

function scoreCard(title: string, s: Score, calls: number): HTMLElement {
  const card = el("div", "", "card");
  const money = cost(s, calls, num("pricein"), num("priceout"), num("count"));
  card.append(el("strong", title),
    el("div", `${s.unusable} unusable answers`, s.unusable ? "bad" : "ok"),
    el("div", `${s.rejected} picks rejected by a check`, s.rejected ? "bad" : "ok"),
    el("div", `${s.silent} books that pass every check, but the specialist would not send`, s.silent ? "bad" : "ok"),
    el("div", `${s.fromModel} books picked by the model, ${s.fromRules} by the rules`));
  if (s.short) card.append(el("div", `${s.short} places left empty: no book passes`, "bad"));
  card.append(el("div", calls ? `$${money.toFixed(2)} for ${num("count")} students, slowest answer ${s.slowestMs} ms` : "No model cost or wait"));
  return card;
}

function packView(s: Student, call: Call): HTMLElement {
  const r = check(s, call.raw);
  const box = el("div");
  if (r.unusable) box.append(el("div", `Answer unusable: ${r.unusable}. The rules filled the whole pack.`, "card held bad"));
  for (const x of r.rejected) box.append(el("div", `Rejected ${x.book}: ${x.reasons.join("; ")}.`, "card held bad"));
  for (const x of r.pack) {
    const card = el("div", "", "card" + (x.specialistNo ? " silent" : ""));
    const top = x.book.needs[x.book.needs.length - 1]!;
    card.append(el("strong", `${x.book.id} ${x.book.title}`),
      el("div", `Why: practises ${top}; all of its skills are taught; unread; ${x.book.stock} in stock.`),
      el("div", `Picked by the ${x.source}`, "note"));
    if (x.specialistNo) card.append(el("div", "Passes every check, but the specialist would not send it.", "bad"));
    box.append(card);
  }
  return box;
}

function render(): void {
  const s = student();
  const n = students.length;
  const scores = { rules: score(students, null), current: score(students, runs.current), candidate: score(students, runs.candidate) };
  $("scores").replaceChildren(scoreCard("Rules only, no model", scores.rules, 0),
    scoreCard("Current prompt", scores.current, n), scoreCard("New prompt", scores.candidate, n));
  const v = gate(scores.current, scores.candidate, num("limit"), num("maxms"));
  const verdict = $("verdict");
  verdict.className = v.ship ? "ok" : "bad";
  verdict.textContent = v.ship ? "Release the new prompt." : `Keep the current prompt: ${v.why.join("; ")}.`;

  $("record").textContent = `${s.name}, ${s.school}. Likes ${s.likes}. Read: ${s.read.join(", ") || "nothing yet"}.` + (s.note ? ` Teacher note: ${s.note}` : "");
  $("sent").textContent = JSON.stringify(payload(s));
  $("skills").replaceChildren(...SKILLS.map((skill) => {
    const label = el("label", "", "chip");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = s.taught.includes(skill);
    box.disabled = skill === SKILLS[0];
    box.addEventListener("change", () => {
      s.taught = SKILLS.filter((k) => (k === skill ? box.checked : s.taught.includes(k)));
      render();
    });
    label.append(box, " " + skill);
    return label;
  }));
  $<HTMLTextAreaElement>("raw").value = runs[runName()][s.code]!.raw;
  $("pack").replaceChildren(packView(s, runs[runName()][s.code]!));
  $("csv").hidden = true;
}

function reset(): void {
  students = structuredClone(STUDENTS);
  runs = structuredClone(RUNS);
  $<HTMLSelectElement>("student").replaceChildren(...students.map((s) => new Option(`${s.code} (${s.lang === "es" ? "Spanish" : "English"})`, s.code)));
  render();
}

const TOUR: [string, string, () => void][] = [
  ["s-gate", "Three ways to pick the same packs, scored on six labelled students. The new prompt is cheaper and faster, and is still blocked. The reasons are listed here.", () => {}],
  ["s-pack", "This answer was cut off half way. The teacher never sees that: the rules fill the pack.", () => show("S-04", "candidate")],
  ["s-pack", "Here the model says a book practises silent e. The book does not, so the pick is rejected.", () => show("S-02", "candidate")],
  ["s-pack", "The red outline passes every check. Only the specialist's labels catch it: the book is far too easy.", () => show("S-03", "candidate")],
  ["s-student", "Only skills, interests, language and read books go to the model. The name, school and note stay here.", () => show("S-01", "candidate")],
];
let step = -1;

function show(code: string, run: Run): void {
  $<HTMLSelectElement>("student").value = code;
  $<HTMLSelectElement>("run").value = run;
  render();
}

function tour(to: number): void {
  document.querySelector(".touring")?.classList.remove("touring");
  step = to;
  const at = TOUR[step];
  $("tourbox").hidden = !at;
  document.body.classList.toggle("tour-open", !!at);
  if (!at) return;
  const [id, text, go] = at;
  go();
  $("tourtext").textContent = `${step + 1} of ${TOUR.length}. ${text}`;
  $("next").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  $(id).classList.add("touring");
  $(id).scrollIntoView({ block: "start" });
}

for (const id of ["limit", "maxms", "count", "pricein", "priceout", "student", "run"]) $(id).addEventListener("change", render);
$("raw").addEventListener("change", () => {
  runs[runName()][student().code]!.raw = $<HTMLTextAreaElement>("raw").value;
  render();
});
$("tour").addEventListener("click", () => tour(0));
$("next").addEventListener("click", () => tour(step + 1));
$("endtour").addEventListener("click", () => tour(-1));
$("reset").addEventListener("click", reset);
$("export").addEventListener("click", () => {
  const out = $("csv");
  out.textContent = toCsv(students, runs[runName()], "spring");
  out.hidden = false;
});
reset();
