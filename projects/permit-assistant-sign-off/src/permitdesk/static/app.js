"use strict";
const $ = (id) => document.getElementById(id);
let me = null, now = null, timer = null, auditShown = [];

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

async function call(method, path, body) {
  const headers = { "content-type": "application/json" };
  if (me) { headers["x-visit"] = me.visit; headers["x-supervisor-key"] = me.supervisor_key; }
  const r = await fetch(path, { method, headers, body: method === "POST" ? JSON.stringify(body || {}) : undefined });
  return { status: r.status, data: await r.json() };
}

async function begin() {
  try { me = JSON.parse(sessionStorage.getItem("visit")); } catch { me = null; }
  let r = me ? await call("GET", "/api/state") : { status: 401 };
  if (r.status !== 200) {
    me = null;
    me = (await call("POST", "/api/visit")).data;
    sessionStorage.setItem("visit", JSON.stringify(me));
    r = await call("GET", "/api/state");
  }
  show(r.data);
}

function problem(text) {
  $("error").textContent = text || "";
  $("error").hidden = !text;
}

async function act(path, body, button) {
  if (button) button.disabled = true;
  problem("");
  try {
    const r = await call("POST", path, body);
    if (r.status === 401) { sessionStorage.removeItem("visit"); me = null; await begin(); problem("The visit had ended. The sample data is fresh again."); return null; }
    if (r.status !== 200) { problem(r.data.error); if (r.data.state) show(r.data.state); return null; }
    if (r.data.messages) show(r.data);
    if ((path === "/api/ask" || path === "/api/restart") && window.innerWidth < 820) $("work").scrollIntoView();
    return r.data;
  } catch {
    problem("The server could not be reached. Try again.");
    return null;
  } finally {
    if (button) button.disabled = false;
    if (now) controls();
  }
}

const SOURCE = {
  live: (r) => `Live answer from the model ${r.model}.`,
  recorded: (r) => `Recorded answers of a Claude model (Sonnet), recorded ${new Date(r.recorded_on + "T12:00:00").toLocaleDateString("en-US", { dateStyle: "long" })}. The steps are replayed one by one; the tools run now.`,
  rules: () => "Rule-based answer: plain rules chose the steps. No model was used.",
};

const STATUS = {
  idle: "",
  requested: "Waiting for a signature",
  done: "Signed and carried out", held: "Held by the pause", refused: "Refused",
  replaced: "Replaced", voided: "Cannot be signed", lapsed: "Lapsed", withdrawn: "Withdrawn",
};

function controls() {
  const run = now.run, running = run && run.status === "running";
  $("chosen").textContent = $("message").selectedOptions[0]?.textContent || "";
  $("answer").disabled = now.paused || !!running;
  $("asknote").textContent = now.paused ? "Paused: resume the assistant before sending a message."
    : running ? "Working on the last message." : "";
  $("pause").textContent = now.paused ? "Resume the assistant" : "Pause the assistant";
  $("pause").classList.toggle("paused", now.paused);
  $("pausenote").textContent = now.paused
    ? "Paused. No step, no signature and no change can happen. Resuming restarts nothing by itself."
    : "Stops every step and every change at once. The assistant has no way to reach this switch.";
  $("restart").hidden = !(run && run.can_restart);
  $("restart").disabled = now.paused;
  $("restart").textContent = now.paused ? "Restart this request (resume first)" : "Restart this request";
}

function requestCard(a) {
  const card = el("div", undefined, "card " + (a.status === "waiting" || a.status === "held" ? "waiting" : a.status === "done" ? "done" : ""));
  const label = a.status === "waiting" ? `Waiting for ${now.supervisor}` : STATUS[a.status];
  card.append(el("h3", label), el("p", a.title));
  if (a.told) card.append(el("p", "The resident is told: " + a.told));
  else if (a.why) card.append(el("p", a.why, "note"));
  if (a.status === "held") {
    const again = el("button", now.paused ? "Restart this request (resume first)" : "Restart this request");
    again.type = "button";
    again.disabled = now.paused;
    again.addEventListener("click", () => act("/api/restart", { run: a.run }, again));
    card.append(again);
  }
  if (a.status === "waiting") {
    const row = el("div", undefined, "row"), yes = el("button", "Approve", "approve");
    const reason = el("input"), no = el("button", "Refuse");
    reason.maxLength = 200;
    reason.placeholder = "Reason, if you refuse";
    reason.setAttribute("aria-label", "Reason for refusing");
    reason.className = "reason";
    reason.dataset.request = a.id;
    yes.type = no.type = "button";
    yes.addEventListener("click", () => act(`/api/requests/${a.id}/approve`, { seal: a.seal }, yes));
    no.addEventListener("click", () => act(`/api/requests/${a.id}/refuse`, { reason: reason.value }, no));
    row.append(yes, reason, no);
    card.append(row, el("p", "Your signature covers exactly these values. If the date, the fee or the file changes, it no longer counts.", "note"));
  }
  return card;
}

function show(state) {
  now = state;
  const select = $("message");
  if (!select.options.length) {
    for (const m of state.messages) {
      const o = el("option", `"${m.text}"`);
      o.value = m.id;
      select.append(o);
    }
  }
  $("who").textContent = state.supervisor;
  const run = state.run;
  $("work").hidden = !run && !state.paused;
  $("logbox").hidden = !state.log_lines;
  if (!run) { $("steps").replaceChildren(); $("reply").hidden = true; }
  if (run) {
    $("asked").textContent = `"${run.text}" (file ${run.file.number})`;
    $("steps").replaceChildren(...run.steps.map((s) => {
      const li = el("li", undefined, s.refused ? "refused" : "");
      li.append(el("b", s.label), el("div", (s.query ? `Asked for "${s.query}". ` : "") + s.detail));
      return li;
    }));
    const time = new Date(run.started * 1000).toLocaleTimeString("en-US");
    $("status").textContent = run.status === "running" ? "Working..."
      : run.status === "stopped" ? "Stopped by the pause. What was half done has changed nothing."
      : run.status === "restarted" ? "Restarted."
      : `Finished. Started ${time}` + (run.seconds === null ? "." : `, took ${run.seconds} s.`);
    const box = $("reply");
    box.hidden = !run.reply;
    if (run.reply) {
      box.className = "card" + (run.problem ? " blocked" : "");
      box.replaceChildren();
      if (run.problem) box.append(el("h3", "Draft blocked"), el("p", `The check stopped the draft: ${run.problem}.`));
      else box.append(el("h3", run.reply.to_person ? "Draft reply, handed to a person (not sent)" : "Draft reply (not sent)"));
      box.append(el("p", run.reply.body));
      for (const c of run.reply.cites) box.append(el("p", `Source ${c.id}, ${c.title}: "${c.text}"`, "note"));
    }
    $("source").textContent = run.source && SOURCE[run.source] ? SOURCE[run.source](run) : "";
    const f = run.file;
    $("file").replaceChildren(el("h3", `File ${f.number}: ${f.kind}, ${f.address}`),
      el("p", `Status: ${f.status}. Expires: ${f.expires}. Unpaid fees: $${f.balance}.`));
  }
  $("file").hidden = !run;
  const typed = [...document.querySelectorAll(".reason")].map((i) => ({ id: i.dataset.request, value: i.value, focus: i === document.activeElement }));
  $("requests").replaceChildren(...state.actions.map(requestCard));
  for (const t of typed) {
    const i = document.querySelector(`.reason[data-request="${t.id}"]`);
    if (!i) continue;
    i.value = t.value;
    if (t.focus) i.focus({ preventScroll: true });
  }
  controls();
  if ($("logbox").open) loadLog();
  clearTimeout(timer);
  if (run && run.status === "running") timer = setTimeout(poll, 400);
}

async function poll() {
  const r = await call("GET", "/api/state").catch(() => null);
  if (!r || r.status !== 200) { problem("The server could not be reached. Reload the page."); return; }
  show(r.data);
}

async function loadLog() {
  const r = await call("GET", "/api/audit");
  if (r.status !== 200) return;
  auditShown = r.data.lines;
  $("log").replaceChildren(...auditShown.map((x) => {
    const tr = el("tr");
    const values = Object.entries(x.values).map(([k, v]) => `${k.replaceAll("_", " ")}: ${v}`).join("; ");
    for (const t of [x.n, new Date(x.at * 1000).toLocaleTimeString("en-US"), x.actor, x.tool.replaceAll("_", " "), values, x.source, x.decision]) tr.append(el("td", String(t)));
    return tr;
  }));
}

const TOUR = [
  "Step 1 of 4. Press \"Answer this resident\" and watch each step. The file does not change.",
  "Step 2 of 4. At your desk, press Approve, or type a reason and press Refuse.",
  "Step 3 of 4. Choose the deck permit message, answer it, and press \"Pause the assistant\" while steps appear. Then resume and restart.",
  "Step 4 of 4. Open the audit log and press \"Check the log\". Edit a line by hand and check again.",
];
let tour = 0;
function showTour() {
  $("tour").hidden = tour >= TOUR.length;
  if (tour < TOUR.length) $("tourtext").textContent = TOUR[tour];
  $("tournext").textContent = tour === TOUR.length - 1 ? "Close tour" : "Next";
}
$("tourstart").addEventListener("click", () => { tour = 0; showTour(); });
$("tournext").addEventListener("click", () => { tour += 1; showTour(); });

$("ask").addEventListener("submit", (e) => { e.preventDefault(); $("verdict").textContent = ""; act("/api/ask", { message: $("message").value }, $("answer")); });
$("message").addEventListener("change", controls);
$("pause").addEventListener("click", () => act(now.paused ? "/api/resume" : "/api/pause", {}, $("pause")));
$("restart").addEventListener("click", () => act("/api/restart", { run: now.run.id }, $("restart")));
$("reset").addEventListener("click", async () => {
  await act("/api/reset", {}, $("reset"));
  $("message").selectedIndex = 0;
  controls();
  $("logbox").open = false;
  $("verdict").textContent = "";
  tour = TOUR.length;
  showTour();
  window.scrollTo(0, 0);
});
$("logbox").addEventListener("toggle", () => { if ($("logbox").open) loadLog(); });
$("verify").addEventListener("click", async () => {
  const r = await act("/api/audit/verify", {}, $("verify"));
  if (r) $("verdict").textContent = r.ok ? `All ${r.lines} lines are as they were written.`
    : `Line ${r.line} does not match: it was changed or removed after it was written.`;
  loadLog();
});
$("edit").addEventListener("click", async () => {
  const r = await act("/api/audit/edit", {}, $("edit"));
  if (r) $("verdict").textContent = `Line ${r.line} was edited behind the assistant's back. Now press "Check the log".`;
  loadLog();
});

begin().catch(() => problem("The server could not be reached. Reload the page."));
