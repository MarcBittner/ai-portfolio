"use strict";

const $ = (id) => document.getElementById(id);
const FIRST_KILL = "after:switch_endpoint";
const WAYS = [
  { move: "rollback", name: "Roll back", how: "Undo the steps the journal calls done.", button: "Run the rollback" },
  { move: "retry", name: "Retry the job", how: "Go on from the first step the journal does not call done.", button: "Run the retry" },
  { move: "advised", name: "Look first, then act", how: "", button: "Run the advised way" },
];
const WORDS = {
  clean: ["Clean", "good"], leftover: ["Volume left behind", "warn"], stuck: ["Stuck, customer can write", "warn"],
  down: ["Database down", "bad"], lost: ["Writes lost", "bad"], held: ["Left to a person", "warn"],
};
let start, plan, history, sweepSeen, turn;

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const tag = (verdict) => el("span", { className: `tag ${WORDS[verdict][1]}`, textContent: WORDS[verdict][0] });
const pause = (ms) => new Promise((done) => setTimeout(done, ms));
const looks = () => start.steps.map((s) => s.id).filter((id) => $(`look-${id}`)?.checked);
const label = (kill) => start.kills.find((k) => k.id === kill).label;
const moment = (kill) => label(kill).split(": ")[0];
const plural = (n, word) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;

async function call(path, body) {
  let answer;
  try {
    answer = await fetch(path, body !== undefined ? { method: "POST", headers: { "Content-Type": "application/json" }, body: typeof body === "string" ? body : JSON.stringify(body) } : {});
  } catch {
    throw new Error("The server does not answer. Check the connection and press the button again.");
  }
  const value = await answer.json().catch(() => null);
  if (!answer.ok || !value) throw new Error(value?.errors?.join("\n") ?? "The server is not ready yet. Wait a few seconds and press the button again.");
  return value;
}

function say(id, text, wrong = false) {
  $(id).textContent = text;
  $(id).classList.toggle("error", wrong);
}

// ---- what is known, and the three ways out

async function refresh() {
  const mine = ++turn;
  // A wrong number must not keep the facts of the chosen moment off the page, so only the uptime line says it.
  const wrong = ["minutes", "promise"].map($).filter((i) => i.value.trim() === "" || +i.value < +i.min || +i.value > +i.max);
  const field = (id) => Number(wrong.includes($(id)) ? $(id).defaultValue : $(id).value);
  let next;
  try {
    next = await call("/api/plan", { kill: $("kill").value, looks: looks(), answer_minutes: field("minutes"), promise: field("promise") });
  } catch (e) {
    if (mine === turn) say("status", e.message, true);
    return;
  }
  if (mine !== turn) return;
  plan = next;
  if ($("status").classList.contains("error")) say("status", "");
  drawFacts();
  say("budget", wrong.length ? wrong.map((i) => `${i.parentNode.textContent.trim()}: enter a number from ${i.min} to ${i.max}.`).join(" ") : budgetText(), wrong.length > 0);
  drawWays();
  drawFix();
  $("runbook").textContent = plan.runbook;
  $("test").textContent = plan.test;
}

function drawFacts() {
  $("customer").textContent = plan.customer_up ? "Database accepts writes" : "Database is down";
  $("customer").className = `pill ${plan.customer_up ? "good" : "bad"}`;
  $("facts").tBodies[0].replaceChildren(...start.steps.map((s, i) => {
    const word = plan.evidence.journal[s.id];
    const row = el("tr", {}, el("td", { textContent: `${i + 1}. ${s.title}` }), el("td", { textContent: word }),
      el("td", { textContent: plan.happened[s.id] ? "happened" : "has not happened" }));
    row.classList.toggle("differs", word === "started");
    return row;
  }));
}

function budgetText() {
  const b = plan.budget;
  const allowed = b.allowed_minutes.toLocaleString("en", { maximumFractionDigits: 1 });
  return plan.customer_up
    ? "The customer can write, so waiting costs no uptime. There is time to look before you act."
    : `Every minute of waiting is outage. ${plural(b.outage_minutes, "minute")} ${b.outage_minutes === 1 ? "uses" : "use"} ${b.percent_of_month}% of the ${allowed} minutes that a 30-day month allows.`;
}

function drawWays() {
  $("ways").replaceChildren(...WAYS.map((w) => {
    const advised = w.move === "advised";
    const body = el("div", {}, el("h3", { textContent: w.name }));
    if (advised) {
      body.append(el("p", {}, el("b", { textContent: plan.advice.headline })),
        el("ul", {}, ...plan.advice.because.map((t) => el("li", { textContent: t }))));
    } else {
      body.append(el("p", { textContent: w.how }));
    }
    const out = plan.forecast[w.move];
    body.append(el("p", {}, tag(out.verdict), " Forecast: " + out.text));
    if (w.move === "retry" && looks().length) body.append(el("p", { className: "small", textContent: `With the ${plural(looks().length, "check")} ticked below.` }));
    const button = el("button", { textContent: w.button, disabled: busy, onclick: () => tryOut(w) });
    return el("div", { className: advised ? "way best" : "way" }, body, button);
  }));
}

let busy = false;
function setBusy(value) {
  busy = value;
  document.querySelectorAll("#ways button").forEach((b) => { b.disabled = value; });
}

async function follow(id, onProgress) {
  for (;;) {
    const run = await call(`/api/runs/${id}`);
    if (run.status === "done") return run.result;
    if (run.status === "failed") throw new Error(run.error);
    onProgress(run);
    await pause(300);
  }
}

async function tryOut(way) {
  const session = history;
  const kill = $("kill").value;
  setBusy(true);
  say("status", "Starting two PostgreSQL servers …");
  try {
    const { id } = await call("/api/runs", { kill, move: way.move, looks: way.move === "retry" ? looks() : [] });
    const result = await follow(id, (run) => say("status", run.status === "waiting" && run.ahead
      ? `Waiting for the servers. ${run.ahead} ${run.ahead === 1 ? "trial is" : "trials are"} ahead of you.`
      : run.evidence ? "The worker is killed. Taking the way out and counting writes …" : "Moving the database, then killing the worker …"));
    if (session !== history) return;
    history.unshift({ way, result });
    drawResult();
    say("status", "Done. The result is below.");
    $("result").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  } catch (e) {
    if (session === history) say("status", e.message, true);
  } finally {
    if (session === history) setBusy(false);
  }
}

const outage = (m) => (m.db === "down" ? "still down" : `${m.gap_seconds.toFixed(2)} s`);

function drawResult() {
  const { way, result } = history[0];
  const m = result.measured;
  $("result").hidden = false;
  $("result-title").textContent = `${way.name}: ${m.text.charAt(0).toLowerCase()}${m.text.slice(1)}`;
  const figure = (name, value, hurt) => el("div", { className: hurt ? "hurt" : "" }, el("dt", { textContent: name }), el("dd", { textContent: value }));
  $("figures").replaceChildren(
    figure("Writes confirmed to the customer", m.confirmed), figure("Of these, still stored", m.kept),
    figure("Lost", m.missing, m.missing > 0), figure("Longest outage", outage(m), m.db === "down"));
  const same = m.verdict === result.predicted.verdict;
  $("match").textContent = `${label(result.kill)}. Measured ${result.at}. ${same ? "The forecast was right." : `The forecast was different: ${result.predicted.text}`}` +
    `${m.error ? ` The step stopped with: ${m.error}` : ""}${m.db === "up" ? " The outage leaves out the minutes before someone acts." : ""}`;
  $("log").tBodies[0].replaceChildren(...result.log.map((r) => {
    const note = r.text.startsWith("# ");
    const row = el("tr", {}, el("td", { className: "n", textContent: r.ms }),
      el("td", { textContent: note ? `${r.who}: ${r.text.slice(2)}` : r.text }), el("td", { textContent: r.out ?? "" }));
    row.classList.toggle("what", note);
    return row;
  }));
  $("history-box").hidden = history.length < 2;
  $("history").tBodies[0].replaceChildren(...history.map(({ way: w, result: r }) => el("tr", {},
    el("td", { textContent: moment(r.kill) }), el("td", { textContent: w.name + (r.looks.length ? `, ${plural(r.looks.length, "check")}` : "") }),
    el("td", {}, tag(r.measured.verdict)), el("td", { className: "n", textContent: r.measured.confirmed }),
    el("td", { className: "n", textContent: r.measured.missing }), el("td", { className: "n", textContent: outage(r.measured) }))));
}

// ---- the lasting fix

function drawFixRows() {
  $("fix").tBodies[0].replaceChildren(...start.steps.map((s, i) => {
    const box = el("input", { type: "checkbox", id: `look-${s.id}`, onchange: checksChanged });
    return el("tr", {}, el("td", { textContent: `${i + 1}. ${s.title}` }), el("td", {}, el("label", { className: "check" }, box, s.look)),
      el("td", { id: `cell-before:${s.id}` }), el("td", { id: `cell-after:${s.id}` }));
  }));
}

function checksChanged() {
  sweepSeen = {};
  say("sweep-status", "");
  refresh();
}

function drawFix() {
  const ends = Object.entries(plan.sweep);
  const bad = ends.filter(([, out]) => out.verdict !== "clean").length;
  $("count").textContent = bad ? `${bad} of ${ends.length} kill moments still need a person.` : `No kill moment needs a person any more (0 of ${ends.length}).`;
  ends.forEach(([kill, out]) => {
    const seen = sweepSeen[kill];
    const cell = $(`cell-${kill}`);
    cell.replaceChildren(tag(seen?.verdict ?? out.verdict),
      el("span", { className: "seen", textContent: seen ? `measured, ${seen.missing} of ${seen.confirmed} writes lost` : "forecast" }));
  });
}

async function sweep() {
  const mine = sweepSeen = {};
  drawFix();
  $("sweep").disabled = true;
  say("sweep-status", "Starting …");
  try {
    const { ids } = await call("/api/sweeps", { looks: looks() });
    for (const [n, id] of ids.entries()) {
      const result = await follow(id, (run) => {
        if (mine === sweepSeen) say("sweep-status", `${n} of ${ids.length} kills measured.${run.ahead ? ` ${run.ahead} trials ahead of the next one.` : " The servers are working."}`);
      });
      if (mine !== sweepSeen) return;
      mine[result.kill] = result.measured;
      drawFix();
    }
    const seen = Object.entries(mine);
    const bad = seen.filter(([, m]) => m.verdict !== "clean").length;
    const off = seen.filter(([kill, m]) => m.verdict !== plan.sweep[kill].verdict).length;
    say("sweep-status", `${seen.length} kills measured: ${bad ? `${bad} need a person` : "none needs a person"}. ${off ? `${off} differ from the forecast.` : "All match the forecast."}`);
  } catch (e) {
    if (mine === sweepSeen) say("sweep-status", e.message, true);
  } finally {
    $("sweep").disabled = false;
  }
}

// ---- own evidence

async function readOwn() {
  const box = $("own-answer");
  let out;
  try {
    out = await call("/api/evidence", $("own").value);
  } catch (e) {
    box.replaceChildren(el("h3", { textContent: "These facts cannot be read" }), el("ul", {}, ...e.message.split("\n").map((t) => el("li", { textContent: t }))));
    return;
  }
  const first = out.advice.until_up.length
    ? [el("h3", { textContent: "Until the customer can write again" }), el("ol", {}, ...out.advice.until_up.map((t) => el("li", { textContent: t })))] : [];
  box.replaceChildren(el("h3", { textContent: out.advice.headline }), el("ul", {}, ...out.advice.because.map((t) => el("li", { textContent: t }))), ...first,
    el("div", { className: "scroll" }, el("table", {}, el("tbody", {}, ...WAYS.map((w) => el("tr", {},
      el("td", { textContent: w.name }), el("td", {}, tag(out.forecast[w.move].verdict)), el("td", { textContent: out.forecast[w.move].text })))))));
}

async function copy(event) {
  const button = event.currentTarget;
  const name = button.textContent;
  const source = $(button.dataset.copy);
  try {
    await navigator.clipboard.writeText(source.textContent);
    button.textContent = "Copied";
  } catch {
    getSelection().selectAllChildren(source);
    button.textContent = "Selected, now copy";
  }
  setTimeout(() => { button.textContent = name; }, 2000);
  button.blur();
}

// ---- start and reset

function reset() {
  history = [];
  sweepSeen = {};
  setBusy(false);
  $("sweep").disabled = false;
  $("kill").value = FIRST_KILL;
  $("minutes").value = 12;
  $("promise").value = 99.95;
  $("result").hidden = true;
  say("status", "");
  say("sweep-status", "");
  start.steps.forEach((s) => { $(`look-${s.id}`).checked = false; });
  $("example").value = 0;
  $("own").value = JSON.stringify(start.examples[0].evidence, null, 2);
  $("own-answer").replaceChildren(el("p", { className: "note", textContent: "Pick an example or edit the facts, then press Read these facts." }));
  return refresh();
}

async function begin() {
  turn = 0;
  try {
    start = await call("/api/start");
  } catch {
    say("status", "The server is starting. Trying again …");
    return setTimeout(begin, 2000);
  }
  $("kill").replaceChildren(...start.kills.map((k) => el("option", { value: k.id, textContent: k.label })));
  $("example").replaceChildren(...start.examples.map((x, i) => el("option", { value: i, textContent: x.name })));
  $("evidence-source").textContent = `Facts recorded from a real kill on ${start.recorded_at}. Each run does the kill again.`;
  drawFixRows();
  $("kill").onchange = () => { say("status", ""); refresh(); };
  $("minutes").oninput = $("promise").oninput = refresh;
  $("tick").onclick = () => { start.steps.forEach((s) => { $(`look-${s.id}`).checked = start.needed.includes(s.id); }); checksChanged(); };
  $("sweep").onclick = sweep;
  $("reset").onclick = () => { reset(); scrollTo(0, 0); };
  $("example").onchange = () => { $("own").value = JSON.stringify(start.examples[$("example").value].evidence, null, 2); readOwn(); };
  $("read").onclick = readOwn;
  document.querySelectorAll("[data-copy]").forEach((b) => { b.onclick = copy; });
  return reset();
}

begin();
