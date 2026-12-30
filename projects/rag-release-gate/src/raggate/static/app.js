"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const FIELDS = [
  ["method", "Search", [["bm25", "Keyword"], ["vector", "Vector"], ["hybrid", "Hybrid"]]],
  ["chunk_words", "Passage size (words)", [15, 400, 1]],
  ["top_k", "Passages returned", [1, 8, 1]],
  ["rerank", "Rerank", null],
  ["floor", "Refuse below", [0, 1.5, 0.05]],
];
let sample, last, filter = "all";

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({ error: "the server did not answer" }));
  if (!r.ok) throw new Error(data.error || "request failed");
  return data;
}

function control(side, [key, label, spec]) {
  let n;
  if (spec === null) {
    n = el("input");
    n.type = "checkbox";
  } else if (Array.isArray(spec[0])) {
    n = el("select");
    for (const [value, text] of spec) n.append(new Option(text, value));
  } else {
    n = el("input");
    n.type = "number";
    [n.min, n.max, n.step] = spec;
  }
  n.id = side + "_" + key;
  n.setAttribute("aria-label", label + ", " + (side === "live" ? "today" : "change"));
  return n;
}

function setSide(side, cfg) {
  for (const [key, , spec] of FIELDS) {
    const n = $(side + "_" + key);
    if (spec === null) n.checked = cfg[key];
    else n.value = cfg[key];
  }
}

function readSide(side) {
  const cfg = { price_in: Number($("price_in").value), price_out: Number($("price_out").value) };
  for (const [key, , spec] of FIELDS) {
    const n = $(side + "_" + key);
    cfg[key] = spec === null ? n.checked : key === "method" ? n.value : Number(n.value);
  }
  return cfg;
}

function restore() {
  $("documents").value = sample.documents;
  $("questions").value = sample.questions;
  setSide("live", sample.live);
  setSide("candidate", sample.candidate);
  for (const k of ["retrieval", "answers", "refusals"]) $("min_" + k).value = sample.minimum[k];
  $("price_in").value = sample.live.price_in;
  $("price_out").value = sample.live.price_out;
  $("sResult").hidden = true;
  $("error").textContent = "";
}

async function run() {
  $("error").textContent = "";
  $("run").disabled = true;
  try {
    const body = {
      documents: $("documents").value,
      questions: $("questions").value,
      live: readSide("live"),
      candidate: readSide("candidate"),
      minimum: Object.fromEntries(["retrieval", "answers", "refusals"].map((k) => [k, Number($("min_" + k).value)])),
    };
    last = { ...(await post("/api/compare", body)), body };
    render();
  } catch (e) {
    $("error").textContent = e.message;
    $("sResult").hidden = true;
  } finally {
    $("run").disabled = false;
  }
}

const METRICS = [
  ["retrieval", "Right passage retrieved", "%"],
  ["answers", "Correct answers", "%"],
  ["refusals", "Correct refusals", "%"],
  ["tokens", "Input tokens a question", ""],
  ["cost_per_1000", "Cost per 1,000 answers", "$"],
];
const show = (v, unit) => (v === null ? "no such questions" : unit === "$" ? "$" + v.toFixed(2) : v + unit);

function render() {
  const { gate, live, candidate } = last;
  $("sResult").hidden = false;
  const v = $("verdict");
  v.className = gate.ship ? "ship" : "hold";
  v.replaceChildren(el("strong", gate.ship ? "SHIP" : "HOLD"));
  const list = el("ul");
  for (const r of gate.reasons) list.append(el("li", r));
  if (gate.ship) list.append(el("li", "Every minimum is met and no question that works today stops working."));
  if (gate.fixed.length) list.append(el("li", gate.fixed.length + " question(s) that fail today would start working."));
  v.append(list);
  const table = $("metrics");
  const head = el("tr");
  for (const t of ["Measure", "Today", "Change"]) head.append(el("th", t));
  table.replaceChildren(head);
  for (const [key, label, unit] of METRICS) {
    const tr = el("tr");
    tr.append(el("td", label), el("td", show(live.metrics[key], unit)), el("td", show(candidate.metrics[key], unit)));
    table.append(tr);
  }
  renderRows();
  v.scrollIntoView({ block: "nearest" });
}

function renderRows() {
  const { gate, live, candidate } = last;
  const rows = $("rows");
  rows.replaceChildren();
  candidate.rows.forEach((r, i) => {
    if (filter === "broke" && !gate.broke.includes(r.question)) return;
    if (filter === "failed" && r.passed) return;
    const li = el("li");
    const d = el("details");
    const s = el("summary");
    const before = live.rows[i];
    s.append(el("span", "today: " + before.verdict, "tag " + (before.passed ? "ok" : "bad")),
      el("span", "change: " + r.verdict, "tag " + (r.passed ? "ok" : "bad")), el("span", r.question));
    d.append(s, el("p", r.expect ? "Must contain: " + r.expect : "Should refuse: the documents do not cover it."));
    d.append(el("p", r.answer ? "Answer with the change (" + r.source + "): " + r.answer : "With the change it refused to answer."));
    for (const p of r.passages) d.append(el("blockquote", p.doc + ": " + p.text));
    const b = el("button", "Ask a model and check its sentences", "ghost");
    const out = el("div");
    b.onclick = () => ask(r.question, b, out);
    d.append(b, out);
    li.append(d);
    rows.append(li);
  });
  if (!rows.children.length) rows.append(el("li", "No question in this list."));
}

async function ask(question, button, out) {
  button.disabled = true;
  out.replaceChildren(el("p", "Asking, this can take half a minute…"));
  try {
    const r = await post("/api/ask", { documents: last.body.documents, question, config: last.body.candidate });
    out.replaceChildren();
    if (r.problem) out.append(el("p", r.problem));
    for (const c of r.checks) {
      const p = el("p");
      const refused = /passages do not say/i.test(c.sentence);
      const good = refused || c.supported;
      const tag = refused ? "the model declined" : c.supported ? "supported by passage " + c.passage : "not supported: " + c.why;
      p.append(el("span", tag, "tag " + (good ? "ok" : "bad")), el("span", c.sentence));
      out.append(p);
    }
  } catch (e) {
    out.replaceChildren(el("p", e.message));
  }
  button.disabled = false;
}

function report() {
  const { gate, live, candidate, body } = last;
  const lines = ["RAG release check: " + (gate.ship ? "SHIP" : "HOLD"), ...gate.reasons, ""];
  for (const [key, label, unit] of METRICS) lines.push(`${label}: ${show(live.metrics[key], unit)} -> ${show(candidate.metrics[key], unit)}`);
  lines.push("", "Today: " + JSON.stringify(body.live), "Change: " + JSON.stringify(body.candidate));
  if (gate.broke.length) lines.push("", "Would stop working:", ...gate.broke.map((q) => "- " + q));
  return lines.join("\n");
}

const TOUR = [
  ["sData", "The test set: your documents, and questions with the words a right answer must hold. A dash means the documents do not cover it, so the right behaviour is to refuse."],
  ["sConfig", "Today's setup stands beside the change. The change on screen is a cost cut: small passages and one result."],
  ["run", "Press Run the check."],
  ["verdict", "HOLD: the cut halves the tokens, but the right passage comes back less often and a question that works today breaks."],
  ["filters", "Open a question to see the passage that was returned and the answer. You can also ask a model and have each sentence checked."],
  ["pFix", "Now try Longer passages, hybrid search, and run again: it meets the minimums and breaks nothing, for a little more cost."],
];
let step = -1;
function tour(n) {
  document.querySelectorAll(".lit").forEach((x) => x.classList.remove("lit"));
  step = n;
  $("tour").hidden = n < 0;
  if (n < 0) return;
  if (n >= 3 && !last) return tour(2);
  const [id, text] = TOUR[n];
  $("tourText").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start" });
  $("tourNext").textContent = n === TOUR.length - 1 ? "Done" : "Next";
}

async function start() {
  const body = document.querySelector("#cfg tbody");
  for (const f of FIELDS) {
    const tr = el("tr");
    const a = el("td");
    const b = el("td");
    a.append(control("live", f));
    b.append(control("candidate", f));
    tr.append(el("td", f[1]), a, b);
    body.append(tr);
  }
  sample = await (await fetch("/api/sample")).json();
  restore();
  $("run").onclick = run;
  $("reset").onclick = restore;
  $("pCheap").onclick = () => setSide("candidate", sample.candidate);
  $("pFix").onclick = () => setSide("candidate", sample.fix);
  $("copy").onclick = async () => {
    try {
      await navigator.clipboard.writeText(report());
      $("copy").textContent = "Copied";
    } catch {
      $("copy").textContent = "Copy is blocked here";
    }
  };
  for (const b of document.querySelectorAll("#filters button")) {
    b.onclick = () => {
      filter = b.dataset.f;
      document.querySelectorAll("#filters button").forEach((x) => x.classList.toggle("on", x === b));
      renderRows();
    };
  }
  $("tourStart").onclick = () => tour(0);
  $("tourEnd").onclick = () => tour(-1);
  $("tourNext").onclick = async () => {
    if (step === 2 && !last) await run();
    tour(step === TOUR.length - 1 ? -1 : step + 1);
  };
}
start();
