"use strict";
const $ = (id) => document.getElementById(id);
let world, sid, run = null, quarter = null, busy = false, at = -1;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function link(text, url) {
  const a = el("a", text);
  a.href = url; a.target = "_blank"; a.rel = "noopener";
  return a;
}
function table(head, rows) {
  const t = el("table"), h = el("tr", undefined, "head");
  head.forEach((x) => h.append(el("th", x)));
  t.append(h);
  rows.forEach((r) => {
    const tr = el("tr");
    r.forEach((c, i) => { const td = el("td"); td.dataset.label = head[i]; td.append(c instanceof Node ? c : String(c)); tr.append(td); });
    t.append(tr);
  });
  const d = el("div", undefined, "scroll");
  d.append(t);
  return d;
}
const verdict = (ok) => el("span", ok ? "passes" : "STOPS IT", ok ? "pass" : "fail");

async function api(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : data.detail ? data.detail.map((d) => `${d.loc[d.loc.length - 1]}: ${d.msg}`).join("; ") : `The server answered ${r.status}.`);
  return data;
}
async function act(fn) {
  if (busy) return;
  busy = true; $("error").hidden = true; controls();
  try { await fn(); } catch (e) { $("error").textContent = e.message; $("error").hidden = false; $("error").scrollIntoView({ block: "center" }); }
  busy = false; controls();
}

function inRange(id) {
  const i = $(id), n = Number(i.value);
  return i.value !== "" && Number.isInteger(n) && n >= Number(i.min) && n <= Number(i.max);
}
function controls() {
  const picked = document.querySelector("input[name=proposal]:checked");
  const limits = inRange("max-steps") && inRange("max-cents");
  $("run").disabled = busy || !picked || !limits;
  $("run-why").textContent = !picked ? "Pick a change first." : !limits ? "Step limit: a whole number 1 to 30. Spending limit: 1 to 20 cents." : "";
  const waiting = run && run.status === "waiting for a person";
  const named = $("name").value.trim() !== "";
  $("approve").disabled = $("decline").disabled = busy || !waiting || !named;
  $("approve-why").textContent = !run ? "Cannot be pressed: the loop has not run." : !waiting ? (run.approval ? "Decided. Run the loop again for a new decision." : `Cannot be pressed: the run was ${run.status}.`) : !named ? "Type a name to decide." : "";
  $("download").disabled = busy || !run;
  $("download-why").textContent = run ? "" : "Cannot be pressed: there is no run yet.";
  $("plan").disabled = $("reset").disabled = busy;
}

function showRun() {
  const out = $("outcome"), list = $("steps"), box = $("checks"), can = $("canary");
  out.replaceChildren(); list.replaceChildren(); can.replaceChildren();
  box.replaceChildren(el("p", "Run the loop to see them.", "small"));
  if (!run) return showEvidence();
  const good = ["waiting for a person", "canary passed"].includes(run.status);
  const r = el("div", undefined, "result " + (good ? "good" : "bad"));
  r.append(el("div", run.status.toUpperCase()), el("div", run.why, "small"));
  const spent = `${run.calls.length} tool calls; model cost at the made-up price: ${(run.spent_dollars * 100).toFixed(2)} of ${run.max_cents} cents.`;
  out.append(r, el("p", spent, "small"));
  run.calls.forEach((c) => {
    const li = el("li"), d = el("details"), s = el("summary");
    s.append(el("b", c.tool), ` · ${c.actor}${c.cost_dollars ? ` · ${(c.cost_dollars * 100).toFixed(3)} cents` : ""}${c.refused ? " · refused" : ""}`);
    d.append(s, el("div", "Sent", "small"), el("pre", JSON.stringify(c.request, null, 1)), el("div", "Came back", "small"), el("pre", JSON.stringify(c.response, null, 1)));
    li.append(d); list.append(li);
  });
  if (run.tests || run.checks || run.diff) {
    box.replaceChildren();
    if (run.diff) box.append(el("h3", "The change to main.tf"), el("pre", run.diff));
    if (run.tests) box.append(el("h3", "The team's tests"), table(["Test", "Result", "Seen"], run.tests.map((t) => [t.test, verdict(t.passed), t.seen])));
    if (run.plan) {
      box.append(el("h3", "Plan (from this page's parser; no terraform program ran)"));
      box.append(table(["Resource", "Action", "Setting: before → after"], run.plan.map((p) => [p.address, p.action, p.attributes.map((a) => `${a.name}: ${JSON.stringify(a.before)} → ${JSON.stringify(a.after)}`).join("; ")])));
    }
    if (run.checks) {
      box.append(el("h3", "Rules"));
      run.checks.forEach((c) => box.append(ruleCard(c, true)));
    }
  }
  if (run.canary && run.canary.rows) {
    const rows = run.canary.rows.filter((x, i, a) => i === a.length - 1 || x.minute % 5 === 0);
    const res = el("div", undefined, "result " + (run.status === "canary passed" ? "good" : "bad"));
    res.append(el("div", run.status.toUpperCase()), el("div", `${run.why} It judges from ${run.canary.min_jobs} jobs on.`, "small"));
    can.append(res, table(["Minute", "Jobs on the change", "Errors", "Error share"], rows.map((x) => [x.minute, x.jobs, x.errors, x.error_percent + "%"])));
    can.append(el("p", `Approved by ${run.approval.name}, for change ${run.approval.change_id}.`, "small"));
  } else if (run.approval) {
    can.append(el("div", run.why, "result bad"));
  }
  showEvidence();
}
function ruleCard(c, judged) {
  const d = el("div", undefined, "card"), h = el("div");
  if (judged) h.append(verdict(c.passed), " ");
  h.append(el("b", c.title));
  d.append(h, el("div", c.reason, "small"));
  (c.found || []).forEach((f) => d.append(el("div", f, "fail")));
  const m = el("div", c.mapping.length ? "Mapped to (a mapping, not a certification): " : "The team's own rule; no outside criterion.", "small");
  c.mapping.forEach((x, i) => m.append(i ? " · " : "", link(x.label, x.url)));
  d.append(m);
  return d;
}

function showEvidence() {
  const box = $("evidence");
  box.replaceChildren();
  if (!run) { box.append(el("p", "Who or what did each step, the calls, the checks, the cost and the approval. Run the loop first.", "small")); return; }
  const who = {};
  run.calls.forEach((c) => { who[c.actor] = (who[c.actor] || 0) + 1; });
  const failed = (run.checks || []).filter((c) => !c.passed).length;
  box.append(table(["Item", "This run"], [
    ["Outcome", run.status],
    ...Object.entries(who).map(([k, v]) => [`Calls by ${k}`, v]),
    ["Rules checked / stopping", run.checks ? `${run.checks.length} / ${failed}` : "not reached"],
    ["Model cost, made-up price", `${(run.spent_dollars * 100).toFixed(2)} cents`],
    ["Person", run.approval ? `${run.approval.name}: ${run.approval.decision}` : "no decision"],
    ["Quarter plan included", quarter ? "yes" : "no, not made yet"],
  ]));
}

function weights() {
  return { reliability: Number($("w-reliability").value), cost: Number($("w-cost").value), hours: Number($("w-hours").value) };
}
function sliders() {
  document.querySelectorAll("input[type=range]").forEach((i) => { i.previousElementSibling.textContent = i.value; });
}
function showQuarter() {
  const box = $("quarter");
  box.replaceChildren();
  if (!quarter) return;
  const q = quarter;
  box.append(el("div", `${q.chosen.length} of ${q.chosen.length + q.left_out.length} chosen: ${q.used_weeks} of ${q.capacity_weeks} engineer-weeks, $${q.cost_dollars} a quarter, ${q.hours_per_week} engineer hours saved a week, ${q.reliability_points} reliability points.`, "result good"));
  if (q.chosen.length) box.append(el("h3", "Build, in this order"), table(["Investment", "Weeks of the quarter", "Score"], q.chosen.map((c) => [c.title, `${c.from_week} to ${c.to_week}`, c.score])));
  box.append(el("h3", "Left out, and why"), table(["Investment", "Why"], q.left_out.map((c) => [c.title, c.why])));
  box.append(el("p", "Score = reliability × its weight / 10 + hours × its weight / 10 − cost × its weight / 15000. The set with the highest total that fits the weeks is chosen.", "small"));
}
function invalidatePlan() {
  if (quarter) { quarter = null; showQuarter(); showEvidence(); }
  sliders();
}

const TOUR = [
  ["s-alarm", "The queue of recordings grew old. Pick a change. Try “Raise the worker ceiling” first, then one that opens the bucket or quiets the alarm. Press Run the loop."],
  ["s-alarm", "Each numbered step is a JSON-RPC tools/call to the tool server: open one to see it raw. Set the spending limit to 1 cent and run again to see the loop stop."],
  ["s-checks", "The change is parsed, compared into a plan and checked. Each rule says why it exists, and links the criterion it is mapped to."],
  ["s-person", "A passing change waits for a person. Release 42 passes every check and still fails on live traffic: approve it and watch it go back."],
  ["s-quarter", "The manager's part: move the weights and the team's size. The plan says what is left out and why."],
  ["s-evidence", "The evidence file lists who or what did each step, the calls, the checks, the cost and the approval. That is the end of the tour."],
];
function tour(i) {
  at = i;
  document.querySelectorAll("section.lit").forEach((s) => s.classList.remove("lit"));
  $("tour").hidden = i < 0;
  document.body.classList.toggle("touring", i >= 0);
  if (i < 0) return;
  $("tour-text").textContent = `${i + 1} of ${TOUR.length}. ${TOUR[i][1]}`;
  $("tour-back").disabled = i === 0;
  $("tour-next").textContent = i === TOUR.length - 1 ? "Finish tour" : "Next";
  $(TOUR[i][0]).classList.add("lit");
  $(TOUR[i][0]).scrollIntoView({ block: "start" });
}

async function visit() {
  world = await api("/api/session");
  sid = world.session;
  run = quarter = null;
  const set = $("proposals");
  set.querySelectorAll("label").forEach((l) => l.remove());
  Object.entries(world.proposals).forEach(([key, p]) => {
    const l = el("label"), i = el("input");
    i.type = "radio"; i.name = "proposal"; i.value = key; i.addEventListener("change", controls);
    l.append(i, " " + p.title, el("span", p.why));
    set.append(l);
  });
  $("price").textContent = `The cost is what a model would charge for the same messages at a made-up price of $${world.prices.in} in and $${world.prices.out} out per million tokens (4 characters to a token). The loop stops before a call that would pass a limit.`;
  $("tools").textContent = JSON.stringify(world.tools, null, 1);
  $("raw-log").textContent = world.raw_log.map((x) => JSON.stringify(x)).join("\n");
  $("rules").replaceChildren(...world.rules.map((r) => ruleCard(r, false)));
  $("sources").replaceChildren("HIPAA text: Cornell LII. SOC2 criterion text read in ", link("a public copy", world.public_sources.criteria_text), "; the official document is ", link("at AICPA", world.public_sources.criteria_official), ".");
  $("candidates").replaceChildren(table(["Candidate", "Reliability (of 10)", "Cost, $/quarter", "Hours saved/week", "Engineer-weeks", "Needs"], world.candidates.map((c) => [c.title, c.reliability, c.cost_dollars, c.hours_per_week, c.weeks, c.needs.map((n) => world.candidates.find((x) => x.id === n).title).join(", ") || "nothing"])));
  document.querySelectorAll("input, select").forEach((i) => { if (i.name !== "proposal") i.value = i.tagName === "SELECT" ? [...i.options].find((o) => o.defaultSelected)?.value || i.options[0].value : i.defaultValue; });
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  $("error").hidden = true;
  sliders(); showRun(); showQuarter(); tour(-1); controls();
}

$("run").addEventListener("click", () => act(async () => {
  run = await api("/api/run", { session: sid, proposal: document.querySelector("input[name=proposal]:checked").value, max_steps: Number($("max-steps").value), max_cents: Number($("max-cents").value) });
  showRun();
}));
const decide = (decision) => () => act(async () => {
  run = await api("/api/approve", { session: sid, name: $("name").value.trim(), decision, share: Number($("share").value) });
  showRun();
});
$("approve").addEventListener("click", decide("approve"));
$("decline").addEventListener("click", decide("decline"));
$("plan").addEventListener("click", () => act(async () => {
  quarter = await api("/api/quarter", { session: sid, weights: weights(), team: Number($("team").value) });
  showQuarter(); showEvidence();
}));
["w-reliability", "w-cost", "w-hours", "team"].forEach((id) => $(id).addEventListener("input", invalidatePlan));
["name", "max-steps", "max-cents"].forEach((id) => $(id).addEventListener("input", controls));
$("download").addEventListener("click", () => act(async () => {
  const r = await fetch("/api/evidence?session_id=" + encodeURIComponent(sid));
  if (!r.ok) throw new Error((await r.json()).detail);
  const a = el("a");
  a.href = URL.createObjectURL(await r.blob()); a.download = "run-evidence.json";
  document.body.append(a); a.click(); a.remove();
}));
$("reset").addEventListener("click", () => act(async () => { await visit(); scrollTo(0, 0); }));
$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(at === TOUR.length - 1 ? -1 : at + 1));
$("tour-back").addEventListener("click", () => tour(at - 1));
$("tour-end").addEventListener("click", () => tour(-1));
act(visit);
