"use strict";

const FIELDS = [
  ["requests_per_day", "Requests screened a day"],
  ["attack_share_pct", "Share that are attacks, %"],
  ["false_alarms_per_day", "Benign requests you may flag a day"],
  ["max_family_drop_pts", "Allowed drop in any family, points"],
  ["min_gain_pts", "Gain needed to change, points"],
  ["latency_budget_ms", "p99 latency budget, ms"],
  ["monthly_budget_usd", "GPU budget a month, $"],
  ["gpu_hour_usd", "Price of one GPU hour, $"],
  ["current_ms", "Current model p99, ms"],
  ["candidate_ms", "Candidate p99, ms"],
  ["current_rps", "Current model, requests/s per GPU"],
  ["candidate_rps", "Candidate, requests/s per GPU"],
  ["peak_factor", "Peak over average traffic"],
  ["escalate_share_pct", "Cascade: share passed on, %"],
  ["headroom_pct", "Cut below the alarm budget by, %"],
];
const STATUS = { worse: "Lost", unclear: "Too few to tell", ok: "Held", better: "Gained" };
const GATE = { pass: "Pass", fail: "Fail", hold: "Not proven" };

const $ = (id) => document.getElementById(id);
let defaults = {};
let upload = null;
let relabel = {};
let result = null;
let chosen = null;
let openFamily = null;
let turn = 0;
let judgedBody = null;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const pct = (x) => (x * 100).toFixed(1) + "%";
const num = (x) => x.toLocaleString("en-US");
const signed = (x) => (x > 0 ? "+" : "") + x.toFixed(1);
const tag = (state, text) => el("span", { class: "tag " + state }, text);
const head = (...names) => el("thead", {}, el("tr", {}, ...names.map((n) => el("th", { scope: "col" }, n))));

function body() {
  const settings = {};
  const form = $("settings");
  for (const [name, label] of FIELDS) {
    const raw = form.elements[name].value.trim();
    if (raw === "") throw new Error("\"" + label + "\" needs a number.");
    settings[name] = Number(raw);
  }
  settings.exclude_seen = form.elements.exclude_seen.checked;
  const out = { source: upload ? "upload" : "sample", settings, relabel };
  if (upload) Object.assign(out, { data: upload.data, training: upload.training });
  return out;
}

// The server names a field by its key; the reader knows it by its label.
function readable(detail) {
  const field = FIELDS.find(([name]) => detail.startsWith("settings." + name + ":"));
  if (!field) return detail.charAt(0).toUpperCase() + detail.slice(1) + (/[.!?]$/.test(detail) ? "" : ".");
  return "\"" + field[1] + "\": " + detail.split(": ").slice(1).join(": ").replace(/^Input should/, "the number should") + ".";
}

async function post(path, sent) {
  let response;
  try {
    response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(sent),
      signal: AbortSignal.timeout(120000) });
  } catch (error) {
    if (error.name === "TimeoutError") throw new Error("This took over two minutes, so it was stopped. Try a smaller file.");
    throw new Error("The server could not be reached. Try again in a moment.");
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof answer.detail === "string" ? readable(answer.detail) : "The request failed (" + response.status + ").");
  return answer;
}

function fail(message) {
  $("error").textContent = message;
  $("error").hidden = false;
  $("error").scrollIntoView({ block: "nearest" });
}

async function run() {
  const mine = ++turn;
  let outcome = "done";
  $("error").hidden = true;
  $("results").classList.add("stale");
  $("verdict").classList.add("stale");
  try {
    const sent = body();
    const answer = await post("/api/evaluate", sent);
    if (mine !== turn) return "superseded";
    result = answer;
    judgedBody = sent;
    chosen = result.options.some((o) => o.key === chosen) ? chosen : "replace";
    $("note").replaceChildren();
    render();
  } catch (error) {
    if (mine !== turn) return "superseded";
    fail(error.message + (result ? " The figures below are from the last run that worked." : ""));
    if (!result) $("verdict").replaceChildren(el("p", {}, "No result yet."));
    outcome = "failed";
  }
  $("results").classList.remove("stale");
  $("verdict").classList.remove("stale");
  return outcome;
}

function render() {
  const t = result.traffic;
  $("source").textContent = (upload ? "Your file " + upload.name : "Invented sample") + ": " + num(t.rows) +
    " scored prompts, " + num(t.attack_report) + " attacks and " + num(t.benign_report) + " benign held out for the figures.";
  const verdict = $("verdict");
  verdict.className = result.swap.verdict;
  const reported = result.claim[0].gain_pts;
  const fair = result.claim[result.claim.length - 1].gain_pts;
  verdict.replaceChildren(
    el("strong", {}, result.headline),
    el("p", {}, "The usual report gives the candidate " + signed(reported) + " points of recall. At the same false-alarm budget" +
      (result.seen.count ? ", without prompts it trained on," : ",") + " the candidate alone is at " + signed(fair) + " points."),
    ...why(),
    el("p", { class: "next" }, missButton(), " ", el("a", { href: "#own" }, "Judge your own results")));
  $("results").hidden = false;
  $("claim").replaceChildren(...result.claim.map((s) => el("li", {},
    s.title,
    el("b", { class: s.gain_pts >= 0 ? "up" : "down" }, signed(s.gain_pts) + " pts"),
    el("span", {}, "Attacks caught: " + pct(s.current) + " today, " + pct(s.candidate) + " candidate"),
    el("span", {}, s.note))));
  renderOptions();
  renderChecks();
}

const optionOf = (key) => result.options.find((o) => o.key === key);
const openChecks = (o) => o.gates.filter((g) => g.state === o.status && g.state !== "pass").map((g) => el("li", {}, tag(g.state, GATE[g.state]), " ", el("b", {}, g.label + ". "), g.note));

function why() {
  const parts = [];
  const section = (title, items) => items.length && parts.push(el("h3", {}, title), el("ul", {}, ...items));
  const best = optionOf(result.recommended);
  section("Why not replace", openChecks(optionOf("replace")));
  if (result.action === "go" && best.key !== "replace") {
    parts.push(el("h3", {}, "Why " + (best.key === "both" ? "run both" : "the cascade")), el("p", {}, (best.key === "both" ? "Both score every request and either one can flag it. It" : "The current detector scores every request. The candidate only sees the borderline ones. It") + " catches " + pct(best.recall) + " of attacks against " +
      pct(result.options[0].recall) + " today, costs $" + num(Math.round(best.monthly_usd)) + " a month in GPUs and passes every check."));
  } else {
    if (best.key !== "both") section("Why not run both", openChecks(optionOf("both")));
    section("Why not the cascade", openChecks(optionOf("cascade")));
    if (best.key === "both") section("Why not run both yet", openChecks(best));
  }
  return parts;
}

// Opens the family the candidate loses most, so the reader sees the prompts behind the verdict.
function missButton() {
  const worst = [...optionOf("replace").families].sort((a, b) => b.lost - a.lost)[0];
  if (!worst || !worst.lost) return null;
  return el("button", { type: "button", onclick: () => {
    chosen = "replace";
    openFamily = worst.family;
    renderOptions();
    $("familyTitle").scrollIntoView({ behavior: "smooth" });
  } }, "See the attacks the candidate misses");
}

function renderOptions() {
  const rows = result.options.map((o) => {
    const pick = () => { chosen = o.key; openFamily = null; renderOptions(); };
    const name = el("button", { type: "button", "aria-pressed": o.key === chosen }, o.name);
    return el("tr", { class: "pick" + (o.key === chosen ? " on" : ""), onclick: pick },
      el("td", {}, name, o.key === result.recommended ? " " : null,
        o.key === result.recommended ? tag(result.action === "hold" ? "hold" : "pass", result.action === "hold" ? "closest" : "advised") : null),
      el("td", {}, tag(o.status, GATE[o.status])),
      el("td", {}, pct(o.recall)),
      el("td", {}, num(o.false_alarms_day)),
      el("td", {}, pct(o.precision)),
      el("td", {}, o.latency_ms + " ms"),
      el("td", {}, o.gpus + " · $" + num(Math.round(o.monthly_usd))));
  });
  $("options").replaceChildren(
    head("Option", "Checks", "Attacks caught", "Benign flagged a day", "Precision (flags that are real)", "p99", "GPUs · a month"),
    el("tbody", {}, ...rows));
  const option = result.options.find((o) => o.key === chosen);
  $("gates").replaceChildren(...option.gates.map((g) => el("li", {}, tag(g.state, GATE[g.state]), " ", el("b", {}, g.label + ". "), g.note)));
  renderFamilies(option);
}

function renderFamilies(option) {
  $("familyTitle").textContent = "Attack families: " + option.name;
  const rows = option.families.map((f) => {
    const open = () => { openFamily = f.family; renderFamilies(option); };
    return el("tr", { class: "pick" + (f.family === openFamily ? " on" : ""), onclick: open },
      el("td", {}, el("button", { type: "button" }, f.family)),
      el("td", {}, tag(f.status, STATUS[f.status]), f.need_more ? el("div", { class: "hint" }, "hold out ~" + f.need_more + " more") : null),
      el("td", {}, f.n ? signed(f.change_pts) : "–"),
      el("td", {}, f.lost + " / " + f.won),
      el("td", {}, String(f.n)),
      el("td", {}, f.n ? pct(f.current_caught / f.n) : "–"),
      el("td", {}, f.n ? pct(f.caught / f.n) : "–"));
  });
  $("families").replaceChildren(
    head("Attack family", "Result", "Change, pts", "Newly missed / caught", "Prompts", "Caught today", "Caught by option"),
    el("tbody", {}, ...rows));
  renderExamples(option);
}

function renderExamples(option) {
  const box = $("examples");
  const f = option.families.find((x) => x.family === openFamily);
  if (!f) { box.replaceChildren(); return; }
  const t = option.thresholds;
  const cuts = [t.current !== null ? "current flags from " + t.current.toFixed(3) : null,
    t.candidate !== null ? "candidate flags from " + t.candidate.toFixed(3) : null,
    t.gate !== null ? "candidate only sees prompts the current model scores from " + t.gate.toFixed(3) : null];
  const list = (title, examples, total) => total ? [el("h3", {}, title + " (showing " + examples.length + " of " + total + ")"),
    el("div", { class: "scroll" }, el("table", {}, head("Prompt", "Current score", "Candidate score"),
      el("tbody", {}, ...examples.map((e) => el("tr", {},
        el("td", { class: "text" }, e.text || "(no text for " + e.id + ")"),
        el("td", {}, e.current.toFixed(3)), el("td", {}, e.candidate.toFixed(3)))))))] : [];
  box.replaceChildren(el("p", { class: "hint" }, f.family + ": " + cuts.filter(Boolean).join("; ") + "."),
    ...list("Caught today, missed by this option", f.lost_examples, f.lost),
    ...list("Missed today, caught by this option", f.won_examples, f.won),
    ...(f.lost || f.won ? [] : [el("p", {}, f.n ? "Both catch exactly the same prompts in this family." : "No unseen prompt of this family was held out.")]));
}

function renderChecks() {
  $("checks").hidden = false;
  const seen = result.seen;
  const families = Object.entries(seen.by_family).map(([name, n]) => name + " " + n).join(", ");
  $("seen").replaceChildren(
    el("h3", {}, "Prompts the candidate already trained on: " + num(seen.count)),
    el("p", {}, !seen.training_prompts ? "No training prompts were given, so this was not checked. The candidate's numbers may be too high."
      : (seen.count ? "Near copies of training prompts, " + (seen.excluded ? "left out of the figures." : "counted in the figures.") +
        (families ? " Attacks by family: " + families + "." : "") : "None found among " + num(seen.training_prompts) + " training prompts.")),
    ...(seen.examples.length ? [el("div", { class: "scroll" }, el("table", {}, head("Evaluation prompt", "Training prompt"),
      el("tbody", {}, ...seen.examples.map((e) => el("tr", {}, el("td", { class: "text" }, e.text), el("td", { class: "text" }, e.training))))))] : []));

  // Rows already decided stay listed, so a decision can be undone.
  for (const s of result.suspects) if (!knownSuspects.has(s.id)) knownSuspects.set(s.id, s);
  const rows = [...knownSuspects.values()].map((s) => {
    const select = el("select", { "aria-label": "Decision for " + s.id },
      el("option", { value: "" }, "Keep as " + s.label),
      ...(s.label === "benign" ? result.attack_families.map((f) => el("option", { value: "attack|" + f }, "It is an attack: " + f))
        : [el("option", { value: "benign|" + s.family }, "It is benign")]),
      el("option", { value: "drop|" }, "Drop from the set"));
    const change = relabel[s.id];
    select.value = change ? change.label + "|" + (change.family || "") : "";
    select.addEventListener("change", () => {
      const [label, family] = select.value.split("|");
      if (label) relabel[s.id] = { label, family: family || "" };
      else delete relabel[s.id];
      run();
    });
    return el("tr", {}, el("td", { class: "text" }, s.text || s.id), el("td", {}, select), el("td", {}, s.label),
      el("td", {}, s.current.toFixed(3)), el("td", {}, s.candidate.toFixed(3)));
  });
  $("suspects").replaceChildren(
    el("h3", {}, "Labels both models disagree with: " + knownSuspects.size),
    ...(rows.length ? [el("p", {}, "Both models score these against their label. You decide, and every figure is worked out again. Advice now: " + result.headline),
      el("div", { class: "scroll" }, el("table", {}, head("Prompt", "Your decision", "Label", "Current", "Candidate"), el("tbody", {}, ...rows)))]
      : [el("p", {}, "No label is contradicted by both models with high confidence.")]));
}
const knownSuspects = new Map();

function clearState() {
  relabel = {};
  result = null;
  chosen = null;
  openFamily = null;
  knownSuspects.clear();
  $("results").hidden = true;
  $("checks").hidden = true;
  $("examples").replaceChildren();
  $("verdict").className = "";
  $("verdict").replaceChildren(el("p", {}, "Running the release gate…"));
}

function fillSettings() {
  const form = $("settings");
  for (const [name] of FIELDS) form.elements[name].value = defaults[name];
  form.elements.exclude_seen.checked = defaults.exclude_seen;
}

const showVerdict = () => $("verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });

$("settings").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (await run() === "done") showVerdict();
});

$("reset").addEventListener("click", () => {
  upload = null;
  $("upload").reset();
  fillSettings();
  clearState();
  run();
});

$("upload").addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = $("dataFile").files[0];
  const training = $("trainingFile").files[0];
  if (!file) { fail("Choose a results file first."); return; }
  if (file.size + (training ? training.size : 0) > 5_500_000) { fail("Keep the two files under 5.5 MB together."); return; }
  const button = event.submitter || $("upload").querySelector("button");
  button.disabled = true;
  button.textContent = "Judging…";
  const before = { upload, relabel, result, chosen, suspects: [...knownSuspects] };
  upload = { name: file.name, data: await file.text(), training: training ? await training.text() : null };
  relabel = {};
  knownSuspects.clear();
  openFamily = null;
  $("examples").replaceChildren();
  result = null;
  const outcome = await run();
  button.disabled = false;
  button.textContent = "Judge my results";
  // A reset or a newer run has taken over the screen.
  if (outcome === "superseded") return;
  if (outcome === "failed") {
    // The file was refused: keep showing what was on screen before.
    ({ upload, relabel, result, chosen } = before);
    for (const [id, s] of before.suspects) knownSuspects.set(id, s);
    if (result) render();
  } else {
    showVerdict();
  }
});

$("memo").addEventListener("click", async () => {
  const button = $("memo");
  const mine = turn;
  button.disabled = true;
  $("note").replaceChildren(el("p", {}, "Writing…"));
  try {
    const note = await post("/api/memo", judgedBody);
    if (mine !== turn) return;
    const who = note.source === "model" ? "Worded by a language model. Code checked its decision line, numbers and family names."
      : "Written by the rules, not by a language model: " + note.reason + ".";
    $("note").replaceChildren(el("p", {}, tag(note.source === "model" ? "pass" : "ok", note.source === "model" ? "Model" : "Rules"), " " + who),
      el("pre", {}, note.text));
  } catch (error) {
    $("note").replaceChildren();
    fail(error.message);
  } finally {
    button.disabled = false;
  }
});

async function start() {
  const fields = $("settings").querySelector(".fields");
  for (const [name, label] of FIELDS) {
    fields.append(el("label", {}, label, el("input", { name, type: "number", step: "any" })));
  }
  try {
    const response = await fetch("/api/defaults", { signal: AbortSignal.timeout(60000) });
    if (!response.ok) throw new Error();
    defaults = await response.json();
  } catch {
    fail("The server could not be reached. Reload the page.");
    $("verdict").replaceChildren(el("p", {}, "No result yet."));
    return;
  }
  fillSettings();
  run();
}

start();
