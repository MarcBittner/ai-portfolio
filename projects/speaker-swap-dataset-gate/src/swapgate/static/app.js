"use strict";
const $ = (id) => document.getElementById(id);
const KEEP = "swapgate-1";
const FRESH = () => ({ decisions: {}, settled: {}, answers: {}, floor: 4, minutes: 0.8, plant: null });
const ROLE = { clinician: "c", participant: "p" };
const WAY = { repair: "Repair, ask only about touched turns", again: "Label the whole session again", drop: "Leave the session out" };

let state = load(), view = null, chosen = "S-202", version = null, note = null, busy = false, ticket = 0;
let own = null, ownSettled = "", ownSound = null;
const sounds = new Map();
let audio = null, playing = null;

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEEP));
    return s && s.decisions && s.settled && s.answers ? { ...FRESH(), ...s } : FRESH();
  } catch { return FRESH(); }
}
function save() { try { localStorage.setItem(KEEP, JSON.stringify(state)); } catch { /* private window */ } }

/* Everything is put on the page as text, never as markup. */
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((x) => x !== null && x !== undefined && x !== false));
  return el;
}
const many = (n, one, more) => `${n} ${n === 1 ? one : more || one + "s"}`;
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
const codeName = (c) => (c ? view.codes[c][0] : "none");
const who = (r) => h("span", { class: "who " + (ROLE[r] || (r === "someone else" ? "x" : "u")) }, r || "not known");

async function post(path, body) {
  const form = body instanceof FormData;
  let r;
  try {
    r = await fetch(path, { method: "POST", body: form ? body : JSON.stringify(body),
      headers: form ? {} : { "content-type": "application/json" }, signal: AbortSignal.timeout(60000) });
  } catch { throw new Error("The server did not answer. Your choices are kept in this browser."); }
  const data = await r.json().catch(() => null);
  if (r.ok && data) return data;
  const e = new Error((data && data.error) || "The server could not do this. Try again in a moment.");
  e.status = r.status; e.data = data;
  throw e;
}
function fail(e, again) {
  $("error").hidden = false;
  $("error").replaceChildren(h("span", {}, e.message), h("button", { class: "plain", onclick: again }, "Try again"),
    h("button", { class: "plain", onclick: () => { $("error").hidden = true; } }, "Close"));
}

async function refresh() {
  const mine = ++ticket;
  busy = true;
  try {
    const got = await post("api/evaluate", state);
    if (mine !== ticket) return;
    view = got; $("error").hidden = true;
    save();
  } catch (e) {
    if (mine !== ticket) return;
    if (e.status === 422 && !view) { state = FRESH(); save(); return refresh(); }
    if (e.status === 422) { state = load(); return fail(e, refresh); }
    if (!view) $("lead").replaceChildren(h("h1", {}, "The recordings could not be checked"));
    return fail(e, refresh);
  } finally { if (mine === ticket) busy = false; }
  draw();
}
function change(edit) { edit(state); version = null; note = null; return refresh(); }

/* Sound: one turn at a time, cut from the recording itself. */
async function play(key, from, to, mark) {
  const same = playing && playing.mark === mark;
  stop();
  if (same) return;
  const token = { mark }; playing = token;
  try {
    audio = audio || new (window.AudioContext || window.webkitAudioContext)();
    audio.resume();
    if (!sounds.has(key)) {
      let data;
      if (key === "Yours") data = await ownSound.arrayBuffer();
      else { const r = await fetch("api/recording/" + key); if (!r.ok) throw new Error(); data = await r.arrayBuffer(); }
      sounds.set(key, await audio.decodeAudioData(data));
    }
    if (playing !== token) return;
    const node = audio.createBufferSource();
    node.buffer = sounds.get(key); node.connect(audio.destination);
    node.onended = () => { if (playing === token) stop(); };
    node.start(0, Math.max(0, from - 0.05), to - from + 0.1);
    token.node = node; paintPlaying();
  } catch { if (playing === token) stop(); fail(new Error("This recording could not be played."), () => play(key, from, to, mark)); }
}
function stop() {
  const was = playing; playing = null;
  if (was && was.node) { was.node.onended = null; try { was.node.stop(); } catch { /* ended */ } }
  paintPlaying();
}
function paintPlaying() {
  document.querySelectorAll("[data-mark]").forEach((b) => {
    const on = Boolean(playing && playing.mark === b.dataset.mark);
    b.textContent = on ? "■" : "▶"; b.closest("tr")?.classList.toggle("playing", on);
  });
}
const playButton = (key, t, tag) => h("button", { type: "button", class: "plain play", "data-mark": tag + t.start,
  "aria-label": `Play ${clock(t.start)}`, onclick: () => play(key, t.start, t.end, tag + t.start) }, "▶");

/* What the session shows, in words. */
function runs(turns, finding) {
  const out = [];
  for (const t of turns) {
    if (t.finding !== finding) continue;
    const last = out[out.length - 1];
    if (last && last[1] === t.n - 1) last[1] = t.n; else out.push([t.n, t.n]);
  }
  return out.map(([a, b]) => (a === b ? `turn ${a}` : `turns ${a} to ${b}`)).join(", ");
}
function short(s) {
  const n = s.turns.filter((t) => t.finding === "swapped").length;
  const say = { reversed: "speakers may be reversed", close: "voices too alike to check", roles: "who is who is not clear",
    third: "a third person speaks", joined: "two people in one turn", unsure: "some turns not clear" };
  if (s.problems.includes("swap")) return many(n, "turn") + " swapped";
  return s.problems.length ? say[s.problems[0]] : "agrees";
}
function explain(s) {
  const out = [], t = s.turns, hz = s.hz;
  const lost = t.filter((x) => x.finding === "swapped" && x.code && !["either", x.role].includes(view.codes[x.code][1]));
  if (s.settled === "labels") return ["You listened and said that the transcript names the right people. The voice check is set aside."];
  if (s.problems.includes("close")) return [`The two voices score ${s.separation} on separation, and the check needs ${s.enough}. Below that it does not name anybody. Listen to a few turns and say whether the transcript is right, or leave the session out.`];
  if (s.problems.includes("reversed")) {
    const v = "AB"[s.words_say];
    out.push(`The transcript keeps the two voices apart, but voice ${v} asks the questions and is called the participant most of the time. Words alone are weak proof, so nothing is changed until you say who is who.`);
  }
  if (s.problems.includes("roles")) out.push("The two voices are clear, but neither the words nor the transcript show which one is the clinician. Listen and say who is who.");
  if (s.problems.includes("swap")) {
    out.push(`From the recording, ${runs(t, "swapped")} ${t.filter((x) => x.finding === "swapped").length === 1 ? "is" : "are"} under the wrong person. The clinician's voice is near ${hz[s.clinician_voice]} Hz and the participant's near ${hz[1 - s.clinician_voice]} Hz.`);
    if (lost.length) out.push(`${many(lost.length, "expert code sits", "expert codes sit")} on the wrong person: ${lost.map((x) => `“${codeName(x.code)}” on turn ${x.n}`).join(", ")}.`);
  }
  if (s.problems.includes("third")) out.push(`In ${runs(t, "neither")} the voice is neither of the two. The transcript calls it the participant, so somebody else's words count as theirs.`.replace("the participant", "the " + t.find((x) => x.finding === "neither").speaker));
  if (s.problems.includes("joined")) {
    const j = t.find((x) => x.finding === "both");
    out.push(`Turn ${j.n} starts with one voice and ends with the other. They change at ${j.split.toFixed(1)} s.`);
  }
  const unclear = t.filter((x) => ["short", "unsure"].includes(x.finding));
  if (unclear.length) out.push(`${many(unclear.length, "turn")} (${unclear.map((x) => x.n).join(", ")}) ${unclear.length === 1 ? "is" : "are"} too short or too unclear to give to one voice.`);
  const taken = t.filter((x) => x.taken);
  if (!out.length) out.push(`The recording agrees with the transcript in ${taken.length ? `the ${t.length - taken.length} turns it can measure` : `all ${t.length} turns`}. The voices are near ${hz[0]} and ${hz[1]} Hz.`);
  if (taken.length) out.push(`${taken.length === 1 ? "Turn" : "Turns"} ${taken.map((x) => x.n).join(", ")} ${taken.length === 1 ? "is" : "are"} too short to measure. The transcript's speaker is kept there, because the turns around agree.`);
  return out;
}

function lane(s, side, big, pick) {
  const scale = (x) => (100 * x / s.length).toFixed(2) + "%";
  const color = (t) => side === "says" ? ROLE[t.speaker] : t.finding === "neither" ? "x" : (!t.taken && ROLE[t.role]) || "u";
  const bar = h("div", { class: "lane" }, s.turns.map((t) => {
    const at = `left:${scale(t.start)};width:${scale(t.end - t.start)}`;
    return big ? h("button", { type: "button", class: color(t), style: at, title: `Turn ${t.n}: ${t.text}`, "aria-label": `Go to turn ${t.n}`, onclick: () => pick(t.n) })
      : h("span", { class: color(t), style: at });
  }));
  if (big && side === "is") for (const t of s.turns.filter((x) => !["agrees", "unknown"].includes(x.finding)))
    bar.append(h("span", { class: "zone", style: `left:${scale(t.start)};width:${scale(t.end - t.start)}` }));
  return bar;
}

function panel(s, tag, act) {
  const host = h("div", { class: "box" });
  const go = (n) => {
    const row = host.querySelector(`tr[data-n="${n}"]`), box = host.querySelector(".turns");
    box.scrollTo({ top: row.offsetTop - 60, behavior: "smooth" });
  };
  const key = tag === "own" ? "Yours" : s.id;
  const playable = tag !== "own" || ownSound;
  const wrong = (t) => t.finding !== "agrees" && t.finding !== "unknown";
  const misfit = (t) => t.code && t.finding === "swapped" && !["either", t.role].includes(view.codes[t.code][1]);
  const settle = s.problems.some((p) => ["reversed", "roles", "close"].includes(p)) || s.settled;
  const longest = (v) => s.turns.filter((t) => t.voice === v).sort((a, b) => b.speech - a.speech)[0];
  host.append(
    h("div", { class: "row", style: "justify-content:space-between" },
      h("h2", {}, tag === "own" ? "Your recording" : `${s.id}, ${s.kind.toLowerCase()}`),
      h("span", { class: "quiet" }, tag === "own" ? clock(s.length) : `${clock(s.length)}, ${s.split === "test" ? "test" : "training"} split, participant ${s.participant}`)),
    h("div", { class: "big" },
      "Transcript says", lane(s, "says", true, go), "Recording says", lane(s, "is", true, go), "Expert codes",
      h("div", { class: "lane marks" }, s.turns.filter((t) => t.code).map((t) =>
        h("span", { class: misfit(t) ? "lost" : "", title: `Turn ${t.n}: ${codeName(t.code)}`, style: `left:${(100 * (t.start + t.end) / 2 / s.length).toFixed(2)}%` })))),
    h("div", { class: "say" + (s.problems.length ? "" : " fine") }, explain(s).map((x) => h("p", {}, x))));
  const lost = s.turns.find(misfit), next = lost && s.turns[lost.n];
  if (lost) host.append(h("div", { class: "heard" }, h("b", {}, tag === "own" ? "As your file has it" : "What a model learns from v7"),
    [lost, next].map((t) => t && h("div", { class: "row line" }, playable && playButton(key, t, tag + "x"), who(t.speaker), h("q", {}, t.text),
      h("span", { class: "quiet" }, t.code ? h("b", { class: misfit(t) ? "bad" : "" }, `coded “${codeName(t.code)}”`) : "no code", t.role && t.role !== t.speaker ? `. The recording says ${t.role}.` : ".")))));
  if (settle) {
    const options = s.separation >= s.enough
      ? [["A", `Voice A (${s.hz[0]} Hz) is the clinician`], ["B", `Voice B (${s.hz[1]} Hz) is the clinician`]]
      : [["labels", "I listened: the transcript is right"]];
    host.append(h("div", { class: "row" },
      s.separation >= s.enough && playable && [0, 1].map((v) => longest(v) && h("span", { class: "row" }, "Hear voice " + "AB"[v], playButton(key, longest(v), tag + "voice" + v))),
      options.map(([v, text]) => h("button", { type: "button", class: "plain" + (s.settled === v ? " on" : ""), "aria-pressed": String(s.settled === v),
        onclick: () => act.settle(s.settled === v ? null : v) }, text))));
  }
  if (s.ways.length) {
    const now = act.decision;
    host.append(h("div", { class: "scroll", style: "margin-top:12px" }, h("table", { class: "cost" + (act.decide ? " act" : "") },
      h("tr", {}, h("th", {}, "Ways out"), h("th", {}, "Rows it can keep"), h("th", {}, "Turns for an expert"), h("th", {}, "Expert minutes"), act.decide && h("th", {})),
      s.ways.map((w) => h("tr", {}, h("td", {}, WAY[w.way]), h("td", {}, w.turns), h("td", {}, w.ask), h("td", {}, w.minutes),
        act.decide && h("td", {}, w.way === "again" ? h("span", { class: "quiet" }, "for comparison") :
          h("button", { type: "button", class: "plain" + (now === w.way ? " on" : ""), "aria-pressed": String(now === w.way), onclick: () => act.decide(now === w.way ? null : w.way) },
            now === w.way ? (w.way === "repair" ? "Repaired (undo)" : "Left out (undo)") : w.way === "repair" ? "Repair" : "Leave out")))))));
    if (act.decide) host.append(h("div", { class: "row quiet" }, h("label", { for: "minutes" }, "Expert minutes per turn (a guess, set your own)"),
      h("input", { id: "minutes", class: "num", type: "number", min: "0.1", max: "30", step: "0.1", value: state.minutes, onchange: (e) => number(e.target, "minutes", 0.1, 30) })));
  }
  host.append(h("div", { class: "turns", tabindex: "0", "aria-label": "Turns" }, h("table", {},
    h("tr", {}, ["", "Hear", "Transcript says", "Recording says", "Words", "Expert code in " + (tag === "own" ? "your file" : "v7")].map((x) => h("th", {}, x))),
    s.turns.map((t) => h("tr", { "data-n": t.n, class: wrong(t) ? "wrong" : "" }, h("td", {}, t.n),
      h("td", {}, playable ? playButton(key, t, tag + "t") : ""), h("td", { "data-says": "Transcript says" }, who(t.speaker)),
      h("td", { "data-says": "Recording says" }, t.finding === "neither" ? who("someone else") : t.finding === "both" ? "two people" : who(t.taken ? null : t.role),
        h("div", { class: "quiet" }, t.why === "short" ? "too short to measure" : t.hz ? `${t.hz} Hz` : "")),
      h("td", { class: "wide" }, t.text), h("td", { class: "wide" }, t.code ? h("span", { class: misfit(t) ? "bad" : "" }, codeName(t.code)) : ""))))));
  return host;
}
function number(input, field, low, high) {
  const v = Number(input.value);
  if (input.value === "" || !(v >= low && v <= high) || (field === "floor" && !Number.isInteger(v))) {
    input.value = state[field];
    return fail(new Error(`Use a ${field === "floor" ? "whole " : ""}number from ${low} to ${high}.`), () => input.focus());
  }
  change((s) => { s[field] = v; });
}

function draw() {
  $("error").hidden = true;
  const bad = view.sessions.filter((s) => s.problems.length);
  const open = view.sessions.filter((s) => s.problems.length && !state.decisions[s.id]);
  const passed = view.checks.every((c) => !c.bad);
  const swapped = view.sessions.reduce((n, s) => n + s.turns.filter((t) => t.finding === "swapped").length, 0);
  const floor = view.blockers.filter((b) => b.kind === "floor");

  $("lead").replaceChildren(
    h("h1", {}, passed ? `Dataset v7 passed all ${view.checks.length} usual pipeline checks. ` : "Dataset v7 fails a usual pipeline check. ",
      `In ${bad.length} of ${view.sessions.length} sessions the recording does not back up who the transcript says is speaking.`),
    h("p", {}, "When speaker labels swap partway through a session, the expert's code stays on the turn and lands on the wrong person. A model then learns that a clinician's question is a patient's disclosure. Put the speakers right, see which codes fall away, and cut a v8 you can train on."));

  const step = open.length ? 2 : floor.length ? 3 : 4;
  const steps = [
    ["1. See the fault", `${many(swapped, "turn")} under the wrong person so far`, "Show S-202", () => { chosen = "S-202"; draw(); $("detail").scrollIntoView({ behavior: "smooth" }); }],
    ["2. Repair the speakers", open.length ? `${many(open.length, "session")} to decide` : "Each session is decided", "Repair all of them", () => change((s) => open.forEach((x) => { s.decisions[x.id] = "repair"; }))],
    ["3. Judge the touched turns", open.length ? "Comes after the repair" : `${view.queue.length} waiting for an expert`, "Go to the questions", () => $("judge").scrollIntoView({ behavior: "smooth" })],
    ["4. Cut v8", version ? "Done" : view.blockers.length ? "Refused for now" : "Nothing stands in the way", "Go to the cut", () => $("cut").scrollIntoView({ behavior: "smooth" })]];
  $("steps").replaceChildren(...steps.map(([name, text, button, act], i) => h("li", { class: i + 1 === step ? "now" : (i + 1 < step || (i === 3 && version)) ? "done" : "" },
    h("b", {}, name), h("span", { class: "quiet" }, text),
    (i + 1 === step || i === 0) && h("button", { type: "button", class: i + 1 === step ? "" : "plain", onclick: act }, button))));

  $("list").replaceChildren(...view.sessions.map((s) => h("li", {}, h("button", { type: "button", class: s.id === chosen ? "sel" : "", "aria-pressed": String(s.id === chosen),
    onclick: () => { chosen = s.id; draw(); if (innerWidth < 900) $("detail").scrollIntoView({ behavior: "smooth" }); } },
    h("span", { class: "name" }, h("b", {}, s.id), h("span", { class: s.problems.length ? "bad" : "ok" }, short(s) + ({ repair: ", repaired", drop: ", left out" }[s.problems.length && state.decisions[s.id]] || ""))),
    lane(s, "says"), lane(s, "is")))));
  const shut = $("checks").open;
  $("checks").replaceChildren(h("summary", {}, `The ${view.checks.length} usual checks: ${passed ? "all pass" : view.checks.filter((c) => c.bad).length + " fail"}`),
    h("ul", {}, view.checks.map((c) => h("li", {}, h("span", { class: c.bad ? "bad" : "ok" }, c.bad ? `${c.bad} fail` : "pass"), `: ${c.name} (${c.seen})`))));
  $("checks").open = shut;

  const s = view.sessions.find((x) => x.id === chosen) || view.sessions[0];
  $("detail").replaceChildren(panel(s, "main", {
    decision: state.decisions[s.id],
    decide: (way) => change((x) => { if (way) x.decisions[s.id] = way; else delete x.decisions[s.id]; }),
    settle: (v) => change((x) => { if (v) x.settled[s.id] = v; else delete x.settled[s.id]; }) }));
  drawJudge(); drawCut(); drawPlant(); paintPlaying();
}

function drawJudge() {
  const waiting = view.sessions.filter((s) => state.decisions[s.id] === "repair" && s.turns.every((t) => t.finding === "unknown"));
  const done = Object.keys(state.answers).filter((r) => view.states[r] && view.states[r].judged === "again");
  const groups = [...new Set([...view.queue.map((q) => q.session), ...done.map((r) => r.split(":")[0])])];
  const opened = new Set([...document.querySelectorAll("#judge details[open]")].map((d) => d.dataset.id));
  const first = !document.querySelector("#judge details") && groups[0];
  $("judge").replaceChildren(
    h("h2", {}, "Judge the touched turns"),
    h("p", {}, groups.length || waiting.length
      ? "Putting the speaker right is not enough. A code given to the wrong person is void. A turn with no code was never read as this person's words, so it is not a negative example either. These turns stay out of v8 until an expert has judged them."
      : "Nothing to judge yet. Repair a session first; its touched turns then appear here."),
    waiting.length ? h("div", { class: "warn" }, h("p", {}, `${waiting.map((s) => s.id).join(" and ")} ${waiting.length === 1 ? "is" : "are"} held back whole, until somebody says who is who.`),
      h("div", { class: "row" }, waiting.map((s) => h("button", { type: "button", class: "plain", onclick: () => { chosen = s.id; draw(); $("detail").scrollIntoView({ behavior: "smooth" }); } }, `Listen to ${s.id}`)))) : "",
    ...groups.map((id) => {
      const items = view.queue.filter((q) => q.session === id), mine = done.filter((r) => r.startsWith(id + ":"));
      return h("details", { "data-id": id, open: opened.has(id) || first === id },
        h("summary", {}, `${id}: ${items.length} to judge` + (mine.length ? `, ${mine.length} judged` : "")),
        items.length ? h("div", { class: "group" }, h("span", { class: "quiet" }, "Press the code that is right, or use the answers written for this sample."),
          h("button", { type: "button", onclick: () => change((s) => items.forEach((q) => { s.answers[q.row] = q.key; })) }, `Fill in the sample answers for ${id}`)) : "",
        items.map(question),
        mine.length ? h("div", { class: "ask" }, h("b", {}, "Judged"), mine.sort((a, b) => parseInt(a.split(":")[1]) - parseInt(b.split(":")[1])).map((r) => h("div", { class: "row" },
          who(view.states[r].speaker), h("span", {}, `${view.states[r].text} `, h("b", {}, view.states[r].state === "out" ? "Left out" : view.states[r].code ? codeName(view.states[r].code) : "No code")),
          h("button", { type: "button", class: "plain", onclick: () => change((s) => { delete s.answers[r]; }) }, "Change")))) : "");
    }));
}
function question(q) {
  const box = h("div", { class: "ask" });
  const codes = (role) => role === "someone else" ? [] : Object.entries(view.codes).filter(([, c]) => c[1] === role || c[1] === "either").map(([k]) => k);
  const paint = (role) => box.replaceChildren(
    h("div", { class: "quiet" }, `Turn ${q.row.split(":")[1]}. ${view.asks[q.ask]}.`, q.was ? ` In v7: “${codeName(q.was)}” on the ${q.shown}.` : ` In v7: ${q.shown}, no code.`),
    h("div", { class: "row" }, playButton(q.session, q, "q"), who(role || null), h("q", {}, q.text)),
    q.role ? "" : h("div", { class: "row" }, h("span", {}, "Who is it?"), ["clinician", "participant"].map((r) => h("button", { type: "button", class: "plain" + (role === r ? " on" : ""), onclick: () => paint(r) }, r)),
      h("button", { type: "button", class: "plain", onclick: () => change((s) => { s.answers[q.row] = { role: "someone else", code: null }; }) }, "someone else, leave out")),
    role ? h("div", { class: "row" }, [...codes(role), null].map((c) => h("button", { type: "button", class: "plain", onclick: () => change((s) => { s.answers[q.row] = { role, code: c }; }) }, c ? codeName(c) : "No code"))) : "");
  paint(q.role);
  return box;
}

function drawCut() {
  const d = view.diff, ready = !view.blockers.length;
  const cell = (x) => [h("td", { class: "n" }, x.before), h("td", { class: "n" + (x.wrong ? " bad" : "") }, x.wrong), h("td", { class: "n" }, x.after)];
  $("cut").replaceChildren(h("h2", {}, "Cut v8"),
    h("p", {}, "What v7 showed, how many of those codes the recording puts on the wrong person, and what v8 would hold with your choices so far."),
    h("div", { class: "two counts" }, [["train", "Training split"], ["test", "Test split"]].map(([split, title]) => h("div", { class: "box" }, h("h3", {}, title), h("table", {},
      h("tr", {}, h("th", {}, "Expert code"), ["v7", "on the wrong person", "v8"].map((x) => h("th", { class: "n" }, x))),
      view.table.map((t) => h("tr", {}, h("td", {}, t.name), cell(t[split]).map((c, i) => { if (split === "train" && i === 2 && t.train.after < state.floor) c.classList.add("bad"); return c; }))))))),
    h("div", { class: "row", style: "margin:10px 0" }, h("label", { for: "floor" }, "Fewest training examples I accept per code"),
      h("input", { id: "floor", class: "num", type: "number", min: "0", max: "50", step: "1", value: state.floor, onchange: (e) => number(e.target, "floor", 0, 50) }),
      h("span", { class: "quiet" }, `${d.before} turns in v7. In v8: ${d.after} rows in, ${d.held} held back, ${d.out} left out${d.wrong ? `, ${d.wrong} still under the wrong person` : ""}${d.extra ? ` (${many(d.extra, "turn")} became two rows)` : ""}.`)),
    ready ? "" : h("div", { class: "stop" }, h("b", {}, "v8 cannot be cut yet"), view.blockers.map((b) => h("p", { style: "margin:6px 0 0" }, b.text)),
      view.blockers.some((b) => b.kind === "floor") ? h("p", { style: "margin:6px 0 0" }, view.queue.length ? `${many(view.queue.length, "turn")} wait for an expert above, most urgent first. Judge some of them, or accept fewer examples.` : "No question is left. Settle or bring back a session, or accept fewer examples.") : ""),
    h("div", { class: "row" }, h("button", { type: "button", id: "docut", disabled: !ready || Boolean(version), onclick: makeCut }, version ? "v8 is cut" : "Cut v8")),
    version ? result() : "");
}
async function makeCut() {
  if (busy) return;
  busy = true; $("docut").disabled = true;
  const at = ticket;
  try {
    const got = await post("api/cut", state);
    if (at !== ticket) return;
    version = got; draw(); $("result").scrollIntoView({ behavior: "smooth", block: "nearest" });
    const words = await post("api/note", state);
    if (at === ticket && version) { note = words; drawCut(); }
  } catch (e) { if (at === ticket) { drawCut(); fail(e, version ? retryNote : makeCut); } } finally { busy = false; }
}
async function retryNote() { try { note = await post("api/note", state); $("error").hidden = true; drawCut(); } catch (e) { fail(e, retryNote); } }
function download(name, text) {
  const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: name });
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function result() {
  const v = version.version, d = version.diff;
  const { rows, ...rest } = v;
  return h("div", { id: "result" }, h("div", { class: "pass" }, h("b", {}, "v8 is cut. "), "Content hash ", h("code", {}, v.id), ", made from v7 ", h("code", {}, v.parent), ".",
    h("p", { style: "margin:6px 0 0" }, `${d.after} rows: ${d.unchanged} as before, ${d.speaker} with a new speaker, ${d.code} with a new code. ${v.held.length} rows are listed as held back and ${v.left_out.length} as left out. The same rows always give the same content hash.${v.unmeasured.length ? ` ${many(v.unmeasured.length, "row")} ${v.unmeasured.length === 1 ? "was" : "were"} too short for the voice check and ${v.unmeasured.length === 1 ? "keeps" : "keep"} the transcript's speaker; the manifest lists ${v.unmeasured.length === 1 ? "it" : "them"}.` : ""}`)),
    v.test_changed.length ? h("div", { class: "warn" }, h("b", {}, "The test split changed. "), `${v.test_changed.join(" and ")} no longer ${v.test_changed.length === 1 ? "reads" : "read"} as in v7${v.test_waiting ? `, and ${many(v.test_waiting, "test row")} still ${v.test_waiting === 1 ? "waits" : "wait"} for an expert` : ""}. A score measured on v7 cannot be compared with one on v8. Score the model you use today on v8 before you compare a new one.`) : "",
    h("h3", {}, "Data note"), note ? [h("p", { class: "quiet" }, note.why), h("div", { class: "note" }, note.text)] : h("p", { class: "quiet" }, "Writing the note…"),
    h("div", { class: "row" },
      h("button", { type: "button", class: "plain", onclick: () => download(`rows-${v.id}.jsonl`, rows.map((r) => JSON.stringify(r)).join("\n") + "\n") }, "Save the rows (JSON lines)"),
      h("button", { type: "button", class: "plain", onclick: () => download(`manifest-${v.id}.json`, JSON.stringify({ ...rest, row_count: rows.length, decisions: state.decisions, settled: state.settled, floor: state.floor, note: note && note.text }, null, 2)) }, "Save the manifest")));
}

function drawPlant() {
  const p = view.planted, form = $("plant");
  const sid = form.elements.sid ? form.elements.sid.value : "S-206";
  const size = (id) => view.sessions.find((s) => s.id === id).turns.length;
  const before = form.elements.first ? [form.elements.first.value, form.elements.last.value] : ["4", "8"];
  let answer = "";
  if (p) {
    const those = p.wrong === 1 ? "The wrong turn is" : `All ${p.wrong} wrong turns are`;
    const text = !p.wrong ? "Every speaker is now right, and the check agrees."
      : p.found === p.wrong ? `${those} found`
      : p.found ? `${p.found} of ${p.wrong} wrong turns are found, ${p.asked} are left for a person to decide`
      : p.missed ? (p.wrong === 1 ? "The wrong turn is" : "The wrong turns are") + " not found" + (p.short === p.missed ? ": too short to measure, so the transcript was believed" : "") : `The check does not decide here: ${short(view.sessions.find((s) => s.id === p.session))}. ${p.wrong === 1 ? "The wrong turn waits" : `All ${p.wrong} wrong turns wait`} for a person`;
    answer = h("div", { class: p.missed || p.false ? "stop" : "pass", role: "status" }, `You swapped ${p.first === p.last ? `turn ${p.first}` : `turns ${p.first} to ${p.last}`} of ${p.session}. `, h("b", {}, text), p.wrong ? `, ${p.missed} missed, ${p.false} right turns flagged by mistake.` : "",
      h("p", { class: "quiet", style: "margin:4px 0 0" }, "Counted against the script the voices read from. The check does not get to see it."));
  }
  form.replaceChildren(h("h3", {}, "Plant a swap"), h("p", {}, "Swap the names over any stretch of a session. The check gets the changed transcript and the same recording."),
    h("div", { class: "row" },
      h("span", {}, h("label", { for: "psid" }, "Session"), h("select", { id: "psid", name: "sid" }, view.sessions.map((s) => h("option", { selected: s.id === sid }, s.id)))),
      h("span", {}, h("label", { for: "pfirst" }, "From turn"), h("input", { id: "pfirst", name: "first", class: "num", type: "number", min: "1", max: "200", required: true, value: before[0] })),
      h("span", {}, h("label", { for: "plast" }, "To turn"), h("input", { id: "plast", name: "last", class: "num", type: "number", min: "1", max: "200", required: true, value: before[1] }))),
    h("div", { class: "row", style: "margin-top:10px" }, h("button", {}, "Swap the names"),
      p && h("button", { type: "button", class: "plain", onclick: () => setPlant(null) }, "Take the swap out"),
      p && h("button", { type: "button", class: "plain", onclick: () => { chosen = p.session; draw(); $("detail").scrollIntoView({ behavior: "smooth" }); } }, `Show ${p.session}`)), answer);
  form.onsubmit = (e) => {
    e.preventDefault();
    const f = form.elements, first = Number(f.first.value), last = Number(f.last.value), n = size(f.sid.value);
    if (!(Number.isInteger(first) && Number.isInteger(last) && first >= 1 && last >= first && last <= n))
      return fail(new Error(`${f.sid.value} has turns 1 to ${n}. Pick a first and a last turn in that order.`), () => f.first.focus());
    setPlant({ session: f.sid.value, first, last });
  };
}
function setPlant(p) {
  return change((s) => {
    for (const id of [s.plant && s.plant.session, p && p.session]) if (id) {
      delete s.settled[id];
      for (const r of Object.keys(s.answers)) if (r.startsWith(id + ":")) delete s.answers[r];
    }
    s.plant = p;
    if (p) chosen = p.session;
  });
}

const quote = (x) => /[",\n]/.test(x) ? `"${x.replaceAll('"', '""')}"` : x;
function csv(s) { return ["start,end,speaker,text,code", ...s.turns.map((t) => [t.start, t.end, t.speaker, quote(t.text), t.code || ""].join(","))].join("\n"); }
function drawOwn() {
  const form = $("own");
  form.replaceChildren(h("h3", {}, "Check your own recording"),
    h("p", {}, "A WAV of up to 5 minutes and 5.5 MB with two people, and its transcript as CSV or JSON. Nothing you send is kept."),
    h("label", { for: "ofile" }, "WAV file"), h("input", { id: "ofile", type: "file", accept: ".wav,audio/wav" }),
    h("label", { for: "osample" }, "Or use a sample recording and edit its transcript"),
    h("select", { id: "osample", onchange: fill }, h("option", { value: "" }, "Choose a sample"), view.sessions.map((s) => h("option", {}, s.id))),
    h("label", { for: "otext" }, "Transcript: start, end, speaker, text and, if you have it, code"),
    h("textarea", { id: "otext", spellcheck: "false", placeholder: "start,end,speaker,text,code\n0.0,2.4,therapist,How did you sleep?,\n2.9,5.1,client,\"Badly, I woke at three.\"," }),
    h("div", { class: "row", style: "margin-top:10px" }, h("button", { id: "osend" }, "Check this recording")));
  function fill() { const s = view.sessions.find((x) => x.id === $("osample").value); if (s) { $("otext").value = csv(s); $("ofile").value = ""; } }
  form.onsubmit = (e) => { e.preventDefault(); ownSettled = ""; checkOwn(); };
}
async function checkOwn() {
  const file = $("ofile").files[0], sample = $("osample").value, button = $("osend");
  if (!file && !sample) return fail(new Error("Choose a WAV file, or one of the sample recordings."), () => $("ofile").focus());
  if (!$("otext").value.trim()) return fail(new Error("Paste the transcript that belongs to this recording."), () => $("otext").focus());
  if (file && file.size > 5.5e6) return fail(new Error("The file is over 5.5 MB. Send a shorter piece, or save it as 8 kHz mono."), () => $("ofile").focus());
  const data = new FormData();
  if (file) data.append("recording", file); else data.append("sample", sample);
  data.append("transcript", $("otext").value); data.append("settled", ownSettled); data.append("minutes", state.minutes);
  button.disabled = true; button.textContent = "Listening…";
  try {
    own = await post("api/check", data);
    $("error").hidden = true; sounds.delete("Yours"); stop();
    ownSound = file || { arrayBuffer: async () => { const r = await fetch("api/recording/" + sample); if (!r.ok) throw new Error(); return r.arrayBuffer(); } };
    showOwn();
  } catch (e) { fail(e, checkOwn); } finally { button.disabled = false; button.textContent = "Check this recording"; }
}
function showOwn() {
  const held = own.corrected.filter((r) => r.state === "held").length;
  $("owndetail").replaceChildren(own.said.length ? h("p", { class: "quiet", style: "margin-top:12px" }, own.said.join(" ")) : "", panel(own.session, "own", { settle: (v) => { ownSettled = v || ""; checkOwn(); } }),
    h("div", { class: "row", style: "margin-top:10px" }, h("button", { type: "button", class: "plain", onclick: () => download("corrected-transcript.csv",
      ["start,end,speaker,text,code,state,reason", ...own.corrected.map((r) => [r.start, r.end, r.speaker, quote(r.text), r.code || "", r.state, quote(r.reason || "")].join(","))].join("\n") + "\n") }, "Save the corrected transcript (CSV)"),
      h("span", { class: "quiet" }, held ? `${many(held, "row")} in it ${held === 1 ? "is" : "are"} marked held: an expert has to judge ${held === 1 ? "it" : "them"} first.` : "No row in it needs an expert.")));
  $("owndetail").scrollIntoView({ behavior: "smooth" });
}

$("reset").addEventListener("click", async () => {
  stop(); state = FRESH(); save(); chosen = "S-202"; version = null; note = null; own = null; ownSettled = "";
  $("owndetail").replaceChildren(); $("plant").replaceChildren(); $("judge").replaceChildren();
  await refresh(); if (view) drawOwn();
  scrollTo({ top: 0, behavior: "smooth" });
});
refresh().then(() => { if (view) drawOwn(); });
