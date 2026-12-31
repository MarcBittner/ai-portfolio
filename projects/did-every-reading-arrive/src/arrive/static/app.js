"use strict";
const $ = (id) => document.getElementById(id);
const num = (n) => n.toLocaleString("en-US");
const plural = (n, word) => `${num(n)} ${word}${n === 1 ? "" : "s"}`;
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
let run = null;      // set while Truck 7's link is down
let lastRun = null;  // the run whose rows the server still holds
let busy = false;

function age(seconds) {
  if (seconds === 0) return "now";
  return seconds < 60 ? `${seconds} s old` : `${Math.round(seconds / 60)} min old`;
}

function draw(frame) {
  $("rows").replaceChildren(...frame.trucks.map((t) => {
    const tr = document.createElement("tr");
    if (t.truck === 7) tr.className = "cut";
    const cells = [`Truck ${t.truck}`, num(t.made), num(t.stored), num(t.missing), num(t.twice), age(t.age_s)];
    cells.forEach((text, i) => {
      const td = document.createElement("td");
      td.textContent = text;
      if ((i === 3 && t.missing) || (i === 4 && t.twice)) td.className = "flag";
      tr.append(td);
    });
    return tr;
  }));
  const waiting = `${plural(frame.waiting, "reading")} ${frame.waiting === 1 ? "waits" : "wait"} in its memory`;
  const lost = frame.lost ? `, ${num(frame.lost)} pushed out and lost` : "";
  $("status").textContent = frame.link_up
    ? `${frame.clock}. The link is back. Truck 7: ${waiting}${lost}.`
    : `${frame.clock}. Truck 7 is out of range: ${waiting}${lost}.`;
}

async function play(frames) {
  for (const frame of frames) {
    draw(frame);
    await wait(110);
  }
}

function line(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function verdict(r) {
  const parts = [];
  if (r.complete && !r.twice) parts.push(line("h2", "Complete: every reading is stored, each once."));
  else if (r.complete) parts.push(line("h2", `Nothing is missing, but ${num(r.twice)} extra copies are stored.`));
  else parts.push(line("h2", "Not complete: readings are lost for good."));
  for (const g of r.gaps) {
    parts.push(line("p", `Truck ${g.truck}: numbers ${g.from} to ${g.to} are missing, ` +
      `taken ${g.from_time} to ${g.to_time}. The truck's memory was full.`));
  }
  parts.push(line("p", `${num(r.stored)} of ${num(r.made)} readings from 8 trucks are in the database. ` +
    `Truck 7 caught up ${Math.ceil(r.caught_up_s / 60)} min after the link came back (yard time).`));
  parts.push(line("p", `${num(r.lost_confirmations)} confirmations were lost on purpose, so readings were sent again. ` +
    (r.once ? `The database refused ${num(r.refused)} second copies.`
      : `With "Store each reading once" off, the database kept ${num(r.twice)} second copies.`)));
  const box = $("verdict");
  box.replaceChildren(...parts);
  box.className = r.complete && !r.twice ? "good" : "bad";
  box.hidden = false;
}

async function call(method, url, body) {
  const options = { method, headers: { "Content-Type": "application/json" } };
  if (body) options.body = JSON.stringify(body);
  const response = await fetch(url, options);
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(typeof data.detail === "string" ? data.detail : "The demo could not answer. Try again.");
    error.gone = response.status === 404 || response.status === 409;
    throw error;
  }
  return data;
}

function controls() {
  $("go").disabled = busy;
  $("go").textContent = busy ? "Running…" : run ? "Bring the link back" : lastRun ? "Cut the link again" : "Cut Truck 7's link";
  $("reset").disabled = busy;
  const locked = busy || Boolean(run);
  for (const input of document.querySelectorAll("input")) input.disabled = locked;
  $("settings-note").textContent = locked
    ? "These are locked while a run is going. Bring the link back first."
    : "A change counts from the next time you cut the link.";
}

async function guarded(work) {
  if (busy) return;
  busy = true;
  $("problem").hidden = true;
  controls();
  try {
    await work();
  } catch (error) {
    if (error.gone) run = null;
    $("problem").textContent = error.message;
    $("problem").hidden = false;
  }
  busy = false;
  controls();
}

$("go").addEventListener("click", () => guarded(async () => {
  if (run) {
    const data = await call("POST", `/api/runs/${run}/restore`);
    run = null;
    await play(data.frames);
    verdict(data.result);
    $("settings").hidden = false;
    $("why").hidden = false;
    return;
  }
  if (lastRun) await call("DELETE", `/api/runs/${lastRun}`);
  const data = await call("POST", "/api/runs", {
    minutes: Number(document.querySelector("[name=minutes]:checked").value),
    once: $("once").checked,
    memory: document.querySelector("[name=memory]:checked").value,
  });
  lastRun = data.run;
  $("verdict").hidden = true;
  $("result").hidden = false;
  draw(data.frames[0]);
  $("status").scrollIntoView({ behavior: "smooth", block: "nearest" });
  await play(data.frames);
  run = data.run;
}));

$("reset").addEventListener("click", () => guarded(async () => {
  if (lastRun) await call("DELETE", `/api/runs/${lastRun}`);
  location.reload();
}));

const TOUR = [
  "Leave 20 min chosen and press the blue button, Cut Truck 7's link.",
  "Truck 7 now keeps its readings in memory. Press Bring the link back and watch the yellow row.",
  "The answer box says whether all readings arrived, and the table counts them truck by truck.",
  "Under Now try to break it, switch off Store each reading once or pick 10 minutes of memory, then cut again.",
];
let step = 0;
function tour() {
  $("tour").hidden = step >= TOUR.length;
  if (step >= TOUR.length) return;
  $("tour-step").textContent = `Step ${step + 1} of ${TOUR.length}.`;
  $("tour-text").textContent = TOUR[step];
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
}
$("tour-open").addEventListener("click", () => { step = 0; tour(); });
$("tour-next").addEventListener("click", () => { step += 1; tour(); });

// A reloaded page may keep old form values; the first visit is the starting point.
for (const input of document.querySelectorAll("input")) input.checked = input.defaultChecked;
controls();
