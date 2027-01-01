"use strict";
const $ = (id) => document.getElementById(id);
const visitor = (() => {
  let v = sessionStorage.getItem("visitor");
  if (!v) {
    v = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("visitor", v);
  }
  return v;
})();
const headers = { "content-type": "application/json", "x-visitor": visitor };
const MARK = { pass: "✓", fail: "✕", hold: "!", wait: "·" };
const WORD = { approved: "Approved", refused: "Refused", held: "Held: paused, nothing paid" };
const SHORT = { approved: "Approved", refused: "Refused", held: "Held" };
let setup;
let level = 1000;
const runs = new Map();

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const row = (cells, tag = "td", cls = []) => {
  const tr = el("tr");
  cells.forEach((c, i) => tr.append(el(tag, String(c), cls[i])));
  return tr;
};
const num = (n) => n.toLocaleString("en-US");

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers, body: JSON.stringify(body) } : { headers });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(typeof d.detail === "string" ? d.detail : "That did not work. Check the value and try again.");
  }
  return r.json();
}

function emptyChecks() {
  $("checks").replaceChildren(...setup.checks.map((c) => {
    const li = el("li");
    li.id = "check-" + c.id;
    li.append(el("span", MARK.wait, "mark"), el("span", c.label), el("span", "waiting", "when"));
    return li;
  }));
}

function showRequest() {
  $("sentence").textContent = setup.requests.find((r) => r.id === $("request").value).sentence;
  emptyChecks();
  $("verdict").className = "verdict waiting";
  $("verdict-word").textContent = "No verdict yet";
  $("reasons").replaceChildren(el("li", "Press the button to start. Each check shows the second it answered."));
  $("line-note").textContent = "";
  $("details").hidden = true;
}

function onEvent(e) {
  if (e.type === "start") {
    $("details").hidden = false;
    $("tries-box").hidden = true;
    $("person").textContent = e.person_screen;
    $("agent-told").textContent = "nothing yet";
    $("asked").textContent = e.ask;
    $("typed").replaceChildren(...e.typed.map((t) => el("li", t)));
    $("typed-note").textContent = "";
    $("verdict-word").textContent = "Checking…";
    $("reasons").replaceChildren();
  } else if (e.type === "check") {
    const li = $("check-" + e.check);
    li.className = e.result;
    li.querySelector(".mark").textContent = MARK[e.result];
    const said = { pass: "passed", fail: "failed", hold: "concern" }[e.result];
    li.querySelector(".when").textContent = `${said} at ${e.seconds.toFixed(1)} s`;
    li.title = e.read_by;
    if (e.check === "pressure") $("typed-note").textContent = "Read by: " + e.read_by + ".";
  } else {
    e.unasked.forEach((id) => {
      const ignored = e.verdict === "held";
      $("check-" + id).querySelector(".when").textContent = ignored ? "no answer" : "stopped, not needed";
    });
    $("verdict").className = "verdict " + e.verdict;
    $("verdict-word").textContent = `${WORD[e.verdict]} (${e.seconds.toFixed(1)} s)`;
    $("reasons").replaceChildren(...e.reasons.map((r) => el("li", r)));
    $("person").textContent = e.person_screen;
    $("agent-told").textContent = e.agent_is_told;
    $("typed-note").textContent += " The typed words are now deleted from the store.";
    $("line-note").textContent = e.record
      ? `Line ${e.record.line} of your record. Proof that it is in the record: ${e.record.included ? "holds" : "fails"}. `
        + `Proof that older lines are unchanged: ${e.record.grows_only ? "holds" : "fails"}.`
      : "Your record is full, so this session was not added. Press Reset sample data.";
    $("tries-box").hidden = !e.yes_tries.length;
    $("tries").replaceChildren(...e.yes_tries.map((t) => {
      const ok = t.result === "accepted";
      return row([t.what, ok ? "Accepted" : "Refused: " + t.result], "td", ["", ok ? "good" : "bad"]);
    }));
  }
}

async function runSession() {
  const button = $("run");
  showRequest();
  button.disabled = true;
  button.textContent = "Session running…";
  $("request").disabled = true;
  $("run-note").textContent = "";
  try {
    const r = await fetch("/api/live", { method: "POST", headers, body: JSON.stringify({ request: $("request").value }) });
    if (!r.ok) throw new Error((await r.json()).detail);
    const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const parts = buffer.split("\n\n");
      buffer = parts.pop();
      parts.forEach((p) => onEvent(JSON.parse(p.slice(6))));
    }
    await loadRecord();
    $("verdict").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (err) {
    $("run-note").textContent = err.message || "The connection was lost. Run it again.";
  } finally {
    button.disabled = false;
    button.textContent = "Run the live session";
    $("request").disabled = false;
  }
}

const LOAD_ROWS = [
  ["People who arrived in 3 minutes", (o) => num(o.arrived)],
  ["Open sessions, average over the last minute", (o) => num(o.open_last_minute)],
  ["Most sessions open at one time", (o) => num(o.most_open)],
  ["Finished with a verdict", (o) => num(o.served)],
  ["Turned away at the door", (o) => num(o.turned_away)],
  ["Of those, after the first minute", (o) => num(o.turned_away_late)],
  ["Cut off half way", (o) => num(o.dropped_half_way)],
  ["Wait to start: middle person", (o) => o.wait_middle_s + " s"],
  ["Wait to start: 19 of 20 waited at most", (o) => o.wait_slow_s + " s"],
  ["Wait to start: longest", (o) => o.wait_longest_s + " s"],
  ["Told a wait, waited longer", (o) => `${num(o.waited_longer_than_told)} of ${num(o.told_to_wait)}`],
  ["Servers added (4 at the start)", (o) => num(o.servers_added)],
  ["Most servers at one time", (o) => num(o.servers_peak)],
  ["Servers emptied, then switched off", (o) => num(o.servers_switched_off)],
  ["One server dies at second 90: sessions moved", (o) => num(o.moved)],
  ["Answered checks they kept", (o) => num(o.answers_kept)],
  ["Answered checks asked again", (o) => num(o.asked_again)],
  ["Cost of one session (assumed prices)", (o) => "$" + o.cost.per_session.toFixed(4)],
];

function drawLoad(asked) {
  const cols = [...runs.keys()].sort((a, b) => a - b);
  const cls = ["", ...cols.map(() => "n")];
  $("load-table").replaceChildren(
    row(["Sessions at once, chosen", ...cols.map(num)], "th", cls),
    ...LOAD_ROWS.map(([name, get]) => row([name, ...cols.map((c) => get(runs.get(c)))], "td", cls)));
  const ids = Object.keys(runs.get(cols[0]).by_request);
  let checked = 0, other = 0;
  $("verdict-table").replaceChildren(
    row(["Request", "Verdict in every run"], "th"),
    ...ids.map((id) => {
      const all = cols.map((c) => runs.get(c).by_request[id]);
      all.forEach((b) => { checked += b.sessions; other += b.other_verdicts; });
      return row([all[0].title, [...new Set(all.map((b) => SHORT[b.verdict]))].join(" / ")]);
    }));
  $("verdict-count").textContent = `${num(other)} of ${num(checked)} finished sessions got another verdict than their request gets alone.`;
  const o = runs.get(asked);
  const p = setup.prices;
  const c = o.cost;
  $("cost-sum").textContent =
    `At ${num(asked)}: servers $${c.servers_usd.toFixed(2)} (${num(Math.round(c.server_seconds))} server seconds at `
    + `$${p.server_hour.toFixed(2)} an hour) + model $${c.model_usd.toFixed(2)} (${p.tokens_in} tokens in at `
    + `$${p.mtok_in} and ${p.tokens_out} out at $${p.mtok_out} per million) + speech and video $${c.media_usd.toFixed(2)} `
    + `(${p.talk_seconds} s at $${p.media_minute} a minute), divided by ${num(o.served)} sessions. All prices are assumed. `
    + `A new server takes ${o.boot_s} s to start, and no one is told to wait more than ${o.max_wait_s} s.`;
  $("load-story").textContent =
    `The hard case: everyone starts arriving at once, with ${o.servers_at_start} servers running. `
    + `At most ${o.max_servers} servers run, ${o.places_per_server} places each and one server's worth kept spare, `
    + `so ${num(o.most_places)} sessions can be open and the rest wait or are turned away.`;
  $("load-out").hidden = false;
}

async function runLoad() {
  const button = $("run-load");
  button.disabled = true;
  $("load-note").textContent = "Running…";
  try {
    const asked = level;
    runs.set(asked, await api("/api/load", { level: asked }));
    drawLoad(asked);
    $("load-note").textContent = runs.size < 2 ? "Choose another number and run again to compare." : "";
  } catch (err) {
    $("load-note").textContent = err.message;
  } finally {
    button.disabled = false;
  }
}

function showRecord(view) {
  $("record-table").replaceChildren(
    row(["Line", "Agent", "USD", "Payee", "Verdict"], "th", ["", "", "n"]),
    ...view.lines.map((l) => row([l.line, l.agent, l.amount, l.payee, SHORT[l.verdict]], "td", ["", "", "n"])));
  $("head").textContent = view.head.slice(0, 32) + "…";
  const chosen = $("old-line").value;
  $("old-line").replaceChildren(...view.lines.slice(0, -1).map((l) => {
    const o = el("option", `${l.line}: ${l.amount} to ${l.payee}`);
    o.value = l.line;
    return o;
  }));
  $("old-line").value = chosen || "2";
}

async function loadRecord() {
  showRecord(await api("/api/record"));
  $("tamper-out").replaceChildren();
}

async function tamper() {
  const out = $("tamper-out");
  try {
    const t = await api("/api/tamper", { line: Number($("old-line").value), amount: $("new-amount").value.trim() });
    const proof = (holds, text) => el("p", (holds ? "Holds: " : "Fails: ") + text, holds ? "good" : "bad");
    out.replaceChildren(
      el("p", `In the copy, line ${t.line} now says ${t.now} instead of ${t.was}. The real record is untouched.`),
      proof(t.included, `proof that line ${t.line} is in the record as published (${t.size} lines).`),
      proof(t.grows_only, `proof that the record saved at ${t.saved_size} lines is still the beginning of the copy.`),
      el("p", `Fingerprint published: ${t.head.slice(0, 16)}… Fingerprint of the copy: ${t.copy_head.slice(0, 16)}…`, "note"));
  } catch (err) {
    out.replaceChildren(el("p", err.message, "bad"));
  }
}

const TOUR = [
  ["step-ask", "1 of 4. Press Run the live session. Five checks arrive one by one, then a verdict with its reasons."],
  ["step-ask", "2 of 4. Choose A roof repair and run it. Someone is beside this person: the money is held. Further down, their own screen shows only an ordinary wait."],
  ["step-load", "3 of 4. Press Run with this many, then pick 2,000 and run again. More are turned away at the door; the verdicts stay."],
  ["step-record", "4 of 4. Press Change it in a copy. Both proofs fail, so the edit shows."],
];
let step = -1;
function tour(next) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [id, text] = TOUR[step];
  $("tour-text").textContent = text;
  $("tour-next").hidden = step === TOUR.length - 1;
  $("tour-close").textContent = step === TOUR.length - 1 ? "Finish the tour" : "Close";
  const target = $(id).closest("[hidden]") ? document.querySelector(".stage") : $(id);
  target.classList.add("spot");
  target.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function start() {
  setup = await api("/api/setup");
  $("request").replaceChildren(...setup.requests.map((r) => {
    const o = el("option", r.title);
    o.value = r.id;
    return o;
  }));
  $("levels").replaceChildren(...setup.levels.map((n) => {
    const b = el("button", num(n));
    b.type = "button";
    b.setAttribute("aria-pressed", String(n === level));
    b.addEventListener("click", () => {
      level = n;
      [...$("levels").children].forEach((c) => c.setAttribute("aria-pressed", String(c === b)));
    });
    return b;
  }));
  const s = setup.score;
  $("score").textContent = `The reading of typed words, on ${s.pressured + s.harmless} made-up conversations labeled beforehand: `
    + `missed ${s.missed} of ${s.pressured} with pressure, wrongly held ${s.wrongly_held} of ${s.harmless} harmless but hurried.`;
  showRequest();
  await loadRecord();
  $("request").addEventListener("change", showRequest);
  $("run").addEventListener("click", runSession);
  $("run-load").addEventListener("click", runLoad);
  $("tamper").addEventListener("click", tamper);
  $("reset").addEventListener("click", async () => {
    await api("/api/reset", {});
    window.scrollTo(0, 0);
    window.location.reload();
  });
  $("tour-start").addEventListener("click", () => tour(0));
  $("tour-next").addEventListener("click", () => tour(step + 1));
  $("tour-close").addEventListener("click", () => tour(-1));
}
start();
