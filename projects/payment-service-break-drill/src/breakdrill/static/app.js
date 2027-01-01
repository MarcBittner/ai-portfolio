"use strict";
const $ = (id) => document.getElementById(id);
const BUTTON = {
  primary: "Take the primary database away",
  table: "Delete the payments table",
  app: "Stop one application server",
  cert: "Let the certificate expire",
};
const WEAKNESS = {
  primary: [["behind", "The replica falls 5 seconds behind"]],
  table: [["no_log", "No copy of the change log is kept"], ["untested", "Backup cut short, never test-restored"]],
  app: [],
  cert: [],
};
const STEP_MARK = { ok: "done", weak: "weakened", failed: "FAILED", skipped: "skipped", running: "running" };

let runId = sessionStorage.getItem("run") || "";
let state = null;
let shown = "";
let sending = false;
let message = "";
const open = new Set();

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function choices() {
  const kind = $("kind").value;
  const list = WEAKNESS[kind];
  const select = $("weakness");
  select.replaceChildren(new Option(list.length ? "No, keep every protection on" : "None to switch off for this failure", ""));
  for (const [value, text] of list) select.add(new Option(text, value));
  $("when-box").hidden = kind !== "table";
  $("go").textContent = BUTTON[kind];
  controls();
}

function controls() {
  const run = state && state.run;
  const running = sending || Boolean(run && !run.done);
  const other = Boolean(state && state.busy_other);
  const starting = !state || (!state.ready && !running && !other);
  const busy = running || other || starting;
  $("go").disabled = busy;
  $("reset").disabled = running || other || starting;
  $("kind").disabled = running;
  $("when").disabled = running;
  $("weakness").disabled = running || !WEAKNESS[$("kind").value].length;
  let text = message;
  if (other) text = "Another visitor's drill is running. Yours can start when it ends.";
  else if (running) text = (run ? run.phase : "Starting") + " …";
  else if (starting) text = "The payment service is starting …";
  $("status").textContent = text;
}

function part(id, status, word) {
  const node = $("p-" + id);
  node.classList.toggle("up", status === "up");
  node.classList.toggle("down", status === "down");
  node.querySelector("em").textContent = word;
}

function picture() {
  const p = state.parts;
  $("accepted").textContent = state.accepted === null ? "–" : state.accepted;
  for (const id of ["nginx", "app-1", "app-2", "db-a", "db-b", "db-c", "archive", "backup"]) {
    if (!p) part(id, "", state.busy_other ? "in use" : "starting");
    else if (id === "backup") part(id, p.backup ? "up" : "", p.backup ? "taken" : "none yet");
    else if (id === "nginx") part(id, p.payments === "up" ? p.nginx : "down", p.payments === "up" ? "up" : "payments failing");
    else part(id, p[id], p[id] === "up" ? "up" : "down");
  }
  const primary = p ? p.primary : "db-a";
  $("n-db-a").textContent = primary === "db-a" ? "Primary database" : "Old primary";
  $("s-db-a").textContent = primary === "db-a" ? "takes the writes" : "refused new writes";
  $("n-db-b").textContent = primary === "db-b" ? "New primary" : "Replica";
  $("s-db-b").textContent = primary === "db-b" ? "takes the writes" : "live second copy";
  $("p-db-c").hidden = !p || p["db-c"] !== "up";
}

function number(label, value, note, bad) {
  const box = el("div", undefined, bad ? "bad" : "");
  const dd = el("dd", value);
  dd.append(el("small", note));
  box.append(el("dt", label), dd);
  return box;
}

function step(s) {
  const item = el("li", undefined, s.status);
  const details = el("details");
  details.open = open.has(s.id);
  details.addEventListener("toggle", () => (details.open ? open.add(s.id) : open.delete(s.id)));
  const summary = el("summary");
  summary.append(el("span", STEP_MARK[s.status], "mark"), el("span", s.title));
  if (s.t !== null) summary.append(el("span", "at " + s.t.toFixed(1) + " s", "time"));
  details.append(summary);
  details.append(el("p", "Log line (" + s.source + ")", "label"), el("pre", s.log || "nothing printed"));
  if (s.task) details.append(el("p", "Ansible task", "label"), el("pre", s.task));
  const pci = s.pci
    ? "Evidence for PCI DSS " + s.pci.id + ": “" + s.pci.text + "” " + s.pci.why
    : "No PCI DSS requirement is claimed for this step.";
  details.append(el("p", pci, "hint"));
  item.append(details);
  return item;
}

function result() {
  const run = state.run;
  $("result").hidden = !run;
  if (!run) return;
  const key = JSON.stringify([run.steps, run.result, run.error, run.done]);
  if (key === shown) return;
  shown = key;
  const r = run.result;
  const verdict = $("verdict");
  verdict.className = r ? (r.verdict.kept ? "kept" : "broken") : "";
  if (r) verdict.textContent = r.verdict.kept ? "Promise kept" : "Promise broken";
  else verdict.textContent = run.error ? "The drill did not finish" : "Drill running";
  $("failed-step").textContent = run.error || (r && !r.verdict.kept && r.verdict.step ? "Step that failed: " + r.verdict.step : "");
  const numbers = $("numbers");
  numbers.replaceChildren();
  if (r) {
    const limit = run.limits;
    numbers.append(
      number("Time down", r.recovered ? r.down.toFixed(1) + " s" : "Still down",
        r.recovered ? "promise: " + limit.down_seconds + " s at most" : "after " + r.down.toFixed(0) + " s, not recovered",
        r.verdict.broken.includes("down")),
      number("Payments accepted", String(r.accepted), "the shop was told yes", false),
      number("Payments lost", String(r.lost), "promise: none", r.lost > 0),
      number("Payments doubled", String(r.doubled), r.resent ? r.resent + " sent again, each stored once" : "promise: none", r.doubled > 0));
  }
  $("steps").replaceChildren(...run.steps.map(step));
}

async function call(path, body) {
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const reply = await fetch(path, options);
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

async function refresh() {
  try {
    state = await call("/api/state?run=" + encodeURIComponent(runId));
    picture();
    result();
    controls();
  } catch (error) {
    $("status").textContent = "The page cannot reach the server. Trying again …";
  }
}

async function poll() {
  if (!document.hidden) await refresh();
  setTimeout(poll, state && state.run && !state.run.done ? 500 : 1500);
}

$("go").addEventListener("click", async () => {
  sending = true;
  message = "";
  controls();
  try {
    const data = await call("/api/run", { kind: $("kind").value, weakness: $("weakness").value, when: Number($("when").value) });
    runId = data.run;
    sessionStorage.setItem("run", runId);
    open.clear();
    shown = "";
    await refresh();
    $("picture").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    message = error.message;
  }
  sending = false;
  controls();
});

$("reset").addEventListener("click", async () => {
  message = "Putting the sample data back …";
  $("reset").disabled = true;
  controls();
  try {
    await call("/api/reset", { run: runId });
    runId = "";
    sessionStorage.removeItem("run");
    open.clear();
    shown = "";
    $("kind").value = "primary";
    $("when").value = "3";
    choices();
    closeTour();
    window.scrollTo(0, 0);
    message = "";
  } catch (error) {
    message = error.message;
  }
  await refresh();
});

const TOUR = [
  ["picture", "This is the service, running now. Made-up card payments arrive while you watch. Green is alive."],
  ["kind", "Choose what fails. The list below it can also switch off one protection first."],
  ["go", "This button really breaks it. Ansible, a repair tool, then brings it back while the clock runs."],
  ["controls", "The result appears underneath: time down, payments lost and doubled, and each step with its log. To compare, switch off a protection and run again."],
];
let tourAt = -1;

function showTour(index) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  tourAt = index;
  const [id, text] = TOUR[index];
  const target = $(id);
  target.classList.add("spot");
  target.scrollIntoView({ block: "center" });
  $("tour").classList.toggle("top", target.getBoundingClientRect().top > window.innerHeight / 2);
  $("tour-text").textContent = text;
  $("tour-count").textContent = index + 1 + " of " + TOUR.length;
  $("tour-next").textContent = index === TOUR.length - 1 ? "Close" : "Next";
  $("tour").hidden = false;
}

function closeTour() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  $("tour").hidden = true;
  tourAt = -1;
}

$("tour-start").addEventListener("click", () => showTour(0));
$("tour-next").addEventListener("click", () => (tourAt === TOUR.length - 1 ? closeTour() : showTour(tourAt + 1)));
$("kind").addEventListener("change", () => { message = ""; choices(); });
choices();
poll();
