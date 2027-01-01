"use strict";
const $ = (id) => document.getElementById(id);
let start = null;
let answered = null;
let turn = 0;
let step = 0;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, value);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

async function get(url) {
  const response = await fetch(url);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || "The server did not answer. Try again.");
  return body;
}

function fail(error) {
  $("error").textContent = error.message === "Failed to fetch" ? "The server did not answer. Try again." : error.message;
  $("error").hidden = false;
}

function clear() {
  turn += 1;
  answered = null;
  $("ask").disabled = false;
  for (const id of ["answer", "moved", "error"]) {
    $(id).hidden = true;
    $(id).replaceChildren();
  }
  $("hint").hidden = false;
}

const word = (side) => (side === "free" ? "Free" : "Paid");

async function ask() {
  clear();
  const mine = turn;
  $("ask").disabled = true;
  try {
    const a = await get("/api/ask?feature=" + encodeURIComponent($("feature").value));
    if (mine !== turn) return;
    answered = a;
    const other = a.side === "free" ? "paid" : "free";
    const move = el("button", { id: "move", class: "primary", type: "button" }, `Put it on the ${other} side instead`);
    move.addEventListener("click", moveIt);
    $("answer").replaceChildren(
      el("p", { class: "small" }, a.title),
      el("p", { class: "verdict " + a.side }, word(a.side), " ", a.disputed ? el("span", { class: "tag" }, "disputed") : null),
      el("p", {}, "Who cares about it most: ", el("b", {}, a.cares), ". ", a.disputed ? "" : a.why),
      el("blockquote", {}, `“${a.rule}” `, el("a", { href: start.article, target: "_blank", rel: "noopener" }, "the rule")),
      a.disputed
        ? el("div", { class: "disputed" },
            el("p", {}, el("b", {}, "For free: "), a.for_free),
            el("p", {}, el("b", {}, "For paid: "), a.for_paid),
            el("p", {}, "It stays free, because the handbook says: ", `“${a.in_doubt}” `,
              el("a", { href: start.handbook, target: "_blank", rel: "noopener" }, "handbook")))
        : "",
      move,
    );
    $("answer").hidden = false;
    $("hint").hidden = true;
  } catch (error) {
    if (mine === turn) fail(error);
  } finally {
    if (mine === turn) $("ask").disabled = false;
  }
}

async function moveIt() {
  if (!answered) return;
  const mine = turn;
  const button = $("move");
  button.disabled = true;
  button.textContent = "Running the tool…";
  $("error").hidden = true;
  try {
    const r = await get("/api/move?feature=" + encodeURIComponent(answered.id));
    if (mine !== turn) return;
    draw(r);
    button.textContent = "Put it back";
    button.disabled = false;
    button.removeEventListener("click", moveIt);
    button.addEventListener("click", ask, { once: true });
    $("moved").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    if (mine !== turn) return;
    fail(error);
    button.disabled = false;
    button.textContent = "Try again";
  }
}

function draw(r) {
  const stopped = r.users.filter((u) => u.stopped_by_move).length;
  const freed = r.users.filter((u) => u.freed_by_move).length;
  const users = r.users.map((u) => {
    let state = "Works with the free tool.";
    if (u.needs_paid.length) state = "Needs the paid part for: " + u.needs_paid.join(", ") + ".";
    const change = u.stopped_by_move ? "Can no longer work alone. " : u.freed_by_move ? "Now works alone. " : "";
    return el("li", { class: u.stopped_by_move ? "stopped" : u.freed_by_move ? "freed" : "" },
      el("b", {}, u.role), el("span", { class: "small" }, " · " + u.job), el("br"), change, state);
  });
  const files = r.removed.length ? "without the file " + r.removed.join(", ") : "with the file " + r.added.join(", ") + " added";
  $("moved").replaceChildren(
    el("div", { class: "card" },
      el("h2", {}, `Now on the ${r.side} side`),
      el("p", { class: "whole " + (r.whole ? "yes" : "no") }, r.verdict),
      el("p", {}, stopped ? `${stopped} of 5 users can no longer do their work alone.`
        : freed ? `No user loses anything. ${freed} of 5 no longer needs the paid part.`
        : "No user loses anything. Each one who needed the paid part still needs it."),
    ),
    el("div", { class: "card" }, el("h2", {}, "Five made-up users"), el("ul", { class: "users" }, ...users)),
    el("div", { class: "card" },
      el("h2", {}, "What a company would still pay for"),
      el("ul", {}, ...r.still_paid.map((t) => el("li", {}, t))),
    ),
    el("div", { class: "card" },
      el("h2", {}, "The free tool, run just now"),
      el("p", {}, `A copy ${files}, on a made-up order file. ${r.found_now} findings, against ${r.found_before} with the tool as it is.`),
      r.lost.length ? el("div", {}, el("p", {}, el("b", {}, "Findings that are gone:")), el("ul", {}, ...r.lost.map((t) => el("li", {}, t)))) : "",
      ...r.runs.map((x) => el("pre", { class: "out" }, `$ ${x.command}\n${x.output}`)),
    ),
  );
  $("moved").hidden = false;
}

const TOUR = [
  ["feature", "1 of 4. Pick a feature. “Find doubled rows” is a good first one."],
  ["ask", "2 of 4. Press “Free or paid?” to get the answer and the rule."],
  ["move", "3 of 4. Move the feature to the other side and watch what breaks."],
  ["moved", "4 of 4. Read who is stopped, what is still sold, and what the free tool still finds."],
];

function unspot() {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
}

function showStep(n) {
  step = n;
  unspot();
  const [id, text] = TOUR[n];
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-text").textContent = text;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Close" : "Next";
  const target = $(id);
  if (target) {
    target.classList.add("spot");
    target.scrollIntoView({ behavior: "smooth", block: n === 3 ? "start" : "center" });
  }
}

function closeTour() {
  unspot();
  $("tour").hidden = true;
  document.body.classList.remove("touring");
}

async function next() {
  if (step === TOUR.length - 1) return closeTour();
  $("tour-next").disabled = true;
  if (step === 1 && !answered) await ask();
  if (step === 2 && $("moved").hidden) {
    if (!answered) await ask();
    await moveIt();
  }
  $("tour-next").disabled = false;
  if (!$("tour").hidden) showStep(step + 1);
}

function reset() {
  closeTour();
  clear();
  $("feature").value = start.first;
  window.scrollTo(0, 0);
}

async function load() {
  start = await get("/api/start");
  $("feature").replaceChildren(...start.features.map((f) => el("option", { value: f.id }, f.title)));
  $("feature").value = start.first;
  $("article").href = start.article;
  $("handbook").href = start.handbook;
  $("source").href = "/download/" + start.source;
  if (start.wheel) {
    $("wheel").href = "/download/" + start.wheel;
    $("wheel").hidden = false;
    $("install").textContent = `pip install ${location.origin}/download/${start.wheel}`;
  } else {
    $("install").textContent = "This copy was started without the built package. Use the source.";
  }
  const m = start.measured;
  if (m) {
    $("measured").textContent = `Measured while building: a made-up ${m.file_mb} MB file of ${m.rows.toLocaleString("en")} rows `
      + `needed at most ${m.peak_mb} MB of memory and ${m.seconds} seconds, on ${m.machine}.`;
    $("measured").hidden = false;
  }
}

$("ask").addEventListener("click", ask);
$("feature").addEventListener("change", clear);
$("reset").addEventListener("click", reset);
$("tour-start").addEventListener("click", () => { reset(); showStep(0); });
$("tour-next").addEventListener("click", next);
load().catch(fail);
