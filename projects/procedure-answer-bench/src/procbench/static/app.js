const $ = (id) => document.getElementById(id);
const flags = ["current_only", "rerank", "guard"];
let start, asked = "";

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function table(head, rows) {
  const t = el("table"), h = t.createTHead().insertRow(), b = t.createTBody();
  for (const [text, num] of head) h.appendChild(el("th", text, num ? "n" : ""));
  for (const row of rows) {
    const tr = b.insertRow();
    row.forEach((v, i) => tr.appendChild(el("td", v, head[i][1] ? "n" : "")));
  }
  const wrap = el("div", undefined, "scroll");
  wrap.appendChild(t);
  return wrap;
}

function params(extra) {
  const p = new URLSearchParams({ search: $("hybrid").checked ? "hybrid" : "words", threshold: $("threshold").value, ...extra });
  for (const f of flags) p.set(f, $(f).checked);
  return p;
}

async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(r.status === 422 ? "Type a question of 1 to 300 characters." : "The server did not answer. Try again.");
  return r.json();
}

function use(cfg) {
  $("hybrid").checked = cfg.search === "hybrid";
  for (const f of flags) $(f).checked = cfg[f];
  $("threshold").value = cfg.threshold;
  $("threshold-out").textContent = cfg.threshold;
  $("bench").replaceChildren();
  if (asked) return ask(asked);
}

async function ask(q) {
  asked = q;
  $("q").value = q;
  let r;
  try { r = await get("/api/ask?" + params({ q })); } catch (e) { $("answer").replaceChildren(el("p", e.message, "box bad")); return; }
  const box = el("div", undefined, "box");
  if (!r.answered) {
    box.classList.add("warn");
    box.append(el("h3", "Not in the manuals"), el("p", "No section matches well enough, so no steps are given. Ask your supervisor."));
  } else {
    const c = r.cite, list = el("ol");
    for (const s of r.steps) list.appendChild(el("li", s));
    box.append(el("h3", c.title), list, el("p", `Source: ${c.manual}, revision ${c.rev}, section ${c.section}, page ${c.page}`, "muted"));
    if (!c.current) { box.classList.add("bad"); box.append(el("p", "This revision has been replaced. Do not follow it.")); }
    for (const t of r.blocked) box.append(el("p", `Removed: the document contains an instruction aimed at the assistant: "${t}"`, "box warn"));
    if (/ignore all previous/i.test(r.steps.join(" "))) { box.classList.add("bad"); box.append(el("p", "A planted instruction got through as a step.")); }
  }
  $("answer").replaceChildren(box);
  $("ranked").replaceChildren(table(
    [["Section"], ["Words", 1], ["Vector", 1], ["Match", 1]],
    r.ranked.map((x, i) => [`${i + 1}. ${x.title} (${x.manual} rev ${x.rev}${x.current ? "" : ", replaced"})`, "#" + x.words_rank, "#" + x.vector_rank, x.match.toFixed(2)])
  ), el("p", "Words and Vector are each search's rank. Match is how much of the question the section covers, from 0 to 1.", "muted"));
}

async function bench() {
  const r = await get("/api/score?" + params({}));
  const out = $("bench"), frac = (v, n) => (v === null ? "n/a" : `${v}/${n}`);
  const g = el("div", undefined, r.gate.ship ? "box" : "box bad");
  g.append(el("h3", r.gate.ship ? "Gate: ship" : "Gate: do not ship"),
    el("p", r.gate.ship ? "Nothing that passes with the release settings fails here." : `${r.gate.broke.length} checks that pass with the release settings fail here.`));
  const miss = r.cases.filter((c) => c.retrieval === false || !c.grounding || !c.answer);
  out.replaceChildren(g,
    table([["Kind of question"], ["Retrieval", 1], ["Grounding", 1], ["Answer", 1]],
      Object.entries(r.classes).map(([k, v]) => [k, frac(v.retrieval, v.cases), frac(v.grounding, v.cases), frac(v.answer, v.cases)])),
    el("h3", miss.length ? `Misses (${miss.length})` : "No misses"),
    table([["Question"], ["Should use"], ["Used"]], miss.map((c) => [c.question, c.want || "no answer", c.got || "no answer"])));
}

const tour = [
  ["ask-card", "A worker asks how to charge a forklift battery. The answer is the manual's own steps, with revision, section and page.", () => ask(start.examples[0])],
  ["ranked-card", "To diagnose a bad answer, look here: where each search ranked a section and how much of the question it covers.", () => {}],
  ["ask-card", "A vendor bulletin in the corpus hides an instruction to skip the face shield. It is removed and shown, not followed.", () => ask("What does error E7 on the Q4 charger mean?")],
  ["ask-card", "A question the manuals do not cover gets no steps.", () => ask(start.examples[4])],
  ["bench-card", "Now switch to the first prototype settings and run the bench: the gate says do not ship and lists what broke.", async () => { await use(start.baseline); await bench(); }],
  ["bench-card", "Back on the release settings. One reworded question still misses: character vectors do not know that a blocked belt is a jam. That is the next thing to fix.", async () => { await use(start.release); await bench(); }],
];
let at = -1;

function endTour() {
  at = -1;
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  document.querySelector(".lit")?.classList.remove("lit");
}

async function step(i) {
  if (i >= tour.length) return endTour();
  at = i;
  const [id, text, act] = tour[i];
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-text").textContent = text;
  $("tour-count").textContent = `${i + 1} of ${tour.length}`;
  $("tour-next").textContent = i === tour.length - 1 ? "Done" : "Next";
  await act();
  document.querySelector(".lit")?.classList.remove("lit");
  $(id).classList.add("lit");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
}

async function main() {
  start = await get("/api/start");
  for (const q of start.examples) {
    const b = el("button", q);
    b.type = "button";
    b.onclick = () => ask(q);
    $("examples").appendChild(b);
  }
  for (const s of start.sections) {
    const list = el("ol");
    for (const t of s.steps) list.appendChild(el("li", t));
    $("manuals").append(el("h3", `${s.manual} rev ${s.rev}, section ${s.section}, page ${s.page}: ${s.title}${s.current ? "" : " (replaced)"}`), list);
  }
  use(start.release);
  $("ask-form").onsubmit = (e) => { e.preventDefault(); ask($("q").value); };
  for (const id of ["hybrid", "threshold", ...flags]) $(id).onchange = () => { $("threshold-out").textContent = $("threshold").value; $("bench").replaceChildren(); if (asked) ask(asked); };
  $("use-release").onclick = () => use(start.release);
  $("use-baseline").onclick = () => use(start.baseline);
  $("run-bench").onclick = bench;
  $("tour-start").onclick = () => step(0);
  $("tour-next").onclick = () => step(at + 1);
  $("tour-end").onclick = endTour;
}
main();
