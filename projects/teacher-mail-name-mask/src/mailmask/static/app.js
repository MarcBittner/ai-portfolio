"use strict";
const $ = (id) => document.getElementById(id);
const make = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};

let samples = [];
let hide = new Set();
let keep = new Set();
let started = false;
let timer = null;
let asked = 0;

const start = { ai: $("ai").textContent, reply: $("reply").textContent };

function counter() {
  $("counter").textContent = `${$("text").value.length} of 1,000 characters`;
}

function fill(box, parts) {
  box.classList.remove("muted");
  box.replaceChildren(...parts.map((p) => (p.kind === "text" ? document.createTextNode(p.text)
    : make("span", p.text, p.kind))));
}

function clearOutput() {
  $("ai").textContent = start.ai;
  $("reply").textContent = start.reply;
  $("ai").classList.add("muted");
  $("reply").classList.add("muted");
  $("state").textContent = "";
  $("source").textContent = "";
  $("doubts").replaceChildren();
  $("choices").replaceChildren();
  $("tagbox").hidden = true;
}

// On a narrow screen the result is below the mail, out of sight.
function reveal() {
  const top = $("h-ai").getBoundingClientRect().top;
  if (top > window.innerHeight * 0.4) $("h-ai").scrollIntoView({ behavior: "smooth" });
}

function choose(sample) {
  $("text").value = sample.text;
  hide = new Set();
  keep = new Set();
  counter();
  if (started) run().then(() => { if (!$("tour").hidden) reveal(); });
}

function decide(set, word) {
  set.add(word);
  run();
}

function showDoubts(doubts) {
  const seen = new Map(doubts.map((d) => [d.word, d.why]));
  $("doubts").replaceChildren(...[...seen].map(([word, why]) => {
    const box = make("div", undefined, "hold");
    const line = make("p");
    line.append(make("span", word, "doubt"), document.createTextNode(`: ${why}.`));
    const row = make("div", undefined, "row");
    const yes = make("button", "It is a name: hide it");
    const no = make("button", "Not a name");
    yes.type = no.type = "button";
    yes.addEventListener("click", () => decide(hide, word));
    no.addEventListener("click", () => decide(keep, word));
    row.append(yes, no);
    box.append(line, row);
    return box;
  }));
  if (seen.size) {
    $("doubts").prepend(make("p", "Read the whole mail before you release it: a name can be missed.", "muted"));
  }
}

function showChoices() {
  const said = [...[...hide].map((w) => `“${w}” is a name`), ...[...keep].map((w) => `“${w}” is not a name`)];
  if (!said.length) return $("choices").replaceChildren();
  const undo = make("button", "Undo my choices", "link");
  undo.type = "button";
  undo.addEventListener("click", () => {
    hide = new Set();
    keep = new Set();
    run();
  });
  $("choices").replaceChildren(make("p", `You said: ${said.join(", ")}.`), undo);
}

function show(got) {
  const held = got.status === "held";
  const state = $("state");
  state.className = `state ${got.status}`;
  state.textContent = held ? "Held for a person to check. Not sent to the AI."
    : got.status === "ready" ? "Ready: no doubtful word left." : "";
  if (got.status === "empty") {
    clearOutput();
    $("reply").textContent = got.why_no_reply;
    return;
  }
  fill($("ai"), got.ai);
  showDoubts(got.doubts);
  showChoices();
  $("tagbox").hidden = got.tags.length === 0;
  $("tags").replaceChildren(...got.tags.map((t) => {
    const row = make("tr");
    row.append(make("td", t.tag), make("td", t.value));
    return row;
  }));
  const source = $("source");
  source.textContent = !got.reply ? ""
    : got.reply.source === "recorded" ? "Recorded answer of a Claude model"
      : "Plain rule-based answer: the recorded one failed the check";
  if (got.reply) {
    fill($("reply"), got.reply.parts);
  } else {
    $("reply").textContent = got.why_no_reply;
    $("reply").classList.add("muted");
  }
}

async function run() {
  started = true;
  const mine = ++asked;
  let got;
  try {
    const res = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: $("text").value, hide: [...hide], keep: [...keep] }),
    });
    if (!res.ok) throw new Error(String(res.status));
    got = await res.json();
  } catch {
    if (mine !== asked) return;
    clearOutput();
    $("state").className = "state held";
    $("state").textContent = "The check did not run, so nothing is sent. Press “Hide the names” to try again.";
    return;
  }
  if (mine === asked) show(got);
}

const steps = [
  "Press “Hide the names”. The middle box shows what an AI would get; the reply has the names put back.",
  "In the mail, change “Maya” to another first name, in both places. The AI's text stays the same; the reply uses the new name.",
  "Under “Sample”, pick “A name that is also a word”. The mail is held and the word “Will” is marked.",
  "Press “It is a name: hide it”. The word becomes a tag and the reply appears.",
];
let step = 0;

function tour(n) {
  step = n;
  const open = n >= 0 && n < steps.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  $("tour-step").textContent = `Step ${n + 1} of ${steps.length}.`;
  $("tour-text").textContent = steps[n];
  $("tour-next").textContent = n === steps.length - 1 ? "Close the tour" : "Next step";
  $("tour-close").hidden = n === steps.length - 1;
}

function reset() {
  clearTimeout(timer);
  asked++;
  started = false;
  tour(-1);
  $("sample").selectedIndex = 0;
  choose(samples[0]);
  clearOutput();
  window.scrollTo(0, 0);
}

async function score() {
  try {
    const s = await (await fetch("/api/score")).json();
    $("score").textContent =
      `Counted on ${s.mails} made-up mails written after the name-finding rules were finished, so no rule was `
      + `fitted to them. They hold ${s.names} names of people: ${s.hidden} replaced automatically, ${s.marked} `
      + `left visible but marked, so a support person decides before any AI sees the mail, ${s.missed} missed. ${s.mails_held} mails waited for that `
      + `decision; for ${s.held_with_no_name_left} of them the wait was not needed. `
      + `Mails that would go through to an AI with a name still in them: ${s.ready_with_a_name_left}.`;
    $("missed").replaceChildren(...s.missed_examples.map((m) => make("li",
      `Missed: “${m.name}” in mail ${m.mail}; that mail was ${m.sent ? "passed on to the AI" : "held anyway, for other words"}.`)));
  } catch {
    $("score").textContent = "The count could not be loaded. Reload the page to try again.";
  }
}

async function init() {
  $("go").disabled = true;
  samples = await (await fetch("/api/samples")).json();
  $("sample").replaceChildren(...samples.map((s) => make("option", s.title)));
  choose(samples[0]);
  $("go").disabled = false;
  $("sample").addEventListener("change", () => choose(samples[$("sample").selectedIndex]));
  $("go").addEventListener("click", async () => {
    await run();
    reveal();
  });
  $("text").addEventListener("input", () => {
    counter();
    if (!started) return;
    clearTimeout(timer);
    timer = setTimeout(run, 250);
  });
  $("reset").addEventListener("click", reset);
  $("tour-start").addEventListener("click", () => {
    reset();
    tour(0);
  });
  $("tour-next").addEventListener("click", () => tour(step + 1));
  $("tour-close").addEventListener("click", () => tour(-1));
  score();
}

init();
