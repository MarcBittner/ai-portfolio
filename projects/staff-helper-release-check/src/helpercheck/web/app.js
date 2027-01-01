const $ = (id) => document.getElementById(id);
const say = (id, text) => { $(id).textContent = text; };
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

let start = null;
let result = null;
let asked = 0;

const chosen = () => document.querySelector("input[name=version]:checked").value;

function clearResult() {
  asked += 1;
  result = null;
  $("results").hidden = true;
  $("verdict").hidden = true;
  $("ask").hidden = false;
  $("ask").disabled = false;
  say("ask", "Ask the 50 questions");
}

function showSentence() {
  say("new-one", start.choices.find((c) => c.id === chosen()).text);
}

function dl(id, pairs) {
  $(id).replaceChildren(...pairs.flatMap(([k, v]) => [el("dt", k), el("dd", v)]));
}

function answer(side, a) {
  say(`${side}-label`, a.label);
  say(`${side}-text`, a.team ? `${a.text} (Team: ${a.team})` : a.text);
  say(`${side}-score`, `Right ${a.right} of ${a.of} times`);
}

function showCase(kind) {
  const c = result.cases.find((item) => item.kind === kind);
  document.querySelectorAll("#rows tr").forEach((row) => row.classList.toggle("chosen", row.dataset.kind === kind));
  say("case-head", `One real case: ${c.head.toLowerCase()}`);
  say("case-who", c.who);
  say("case-question", c.question);
  answer("before", c.before);
  answer("now", c.now);
  $("now-box").classList.toggle("bad", c.now.right < c.now.of);
  $("sources").replaceChildren(...c.sources.flatMap((s) => [el("p", s.title, "label"), el("p", s.words), el("p", s.note, "small")]));
  if (!c.sources.length) $("sources").replaceChildren(el("p", "No approved document this person may open matches."));
  say("why", c.why ? `Why it is wrong: ${c.why}` : "");
  say("input", c.input);
  $("proposal").hidden = !c.proposal;
  say("ticket-says", "");
  if (c.proposal) {
    const f = c.proposal.fields;
    dl("fields", [["Action", f.action.replaceAll("_", " ")], ["What", f.summary], ["For", f.for]]);
    $("open-ticket").onclick = () => openTicket(c.proposal);
  }
}

async function openTicket(proposal) {
  try {
    const r = await fetch("/api/tickets", { method: "POST", body: JSON.stringify(proposal) });
    const out = await r.json();
    if (!r.ok) say("ticket-says", `${out.message} Ask the 50 questions again.`);
    else if (out.created) say("ticket-says", `Ticket ${out.ticket} is open. Press again: no second one is made.`);
    else say("ticket-says", `Ticket ${out.ticket} was already open. No second ticket was made.`);
  } catch {
    say("ticket-says", "The ticket could not be sent. Press again.");
  }
}

function show() {
  $("ask").hidden = true;
  $("verdict").hidden = false;
  $("verdict").className = result.status;
  say("verdict", result.message);
  if (result.status === "not_tested") return;
  $("rows").replaceChildren(...Object.entries(result.kinds).map(([kind, k]) => {
    const row = el("tr", undefined, k.stops ? "stops" : "");
    row.dataset.kind = kind;
    const button = el("button", k.stops ? `${k.label} (stops the release)` : k.label);
    button.onclick = () => { showCase(kind); $("case").focus(); };
    const first = el("td");
    first.append(button);
    row.append(first, el("td", String(k.before), "n"), el("td", String(k.now), "n"));
    return row;
  }));
  const kinds = Object.entries(result.kinds);
  const worst = kinds.find(([, k]) => k.stops) || kinds.find(([kind]) => kind === "b");
  $("results").hidden = false;
  showCase(worst[0]);
  say("twin", `With the closed document removed, the helper gets the same input in ${result.twin.same} of ${result.twin.of} cases.`);
  const itself = result.against_itself.worse.length;
  say("itself", itself ? `The version in use, run a second time against itself: ${itself} got worse. Do not trust this result.`
    : "The version in use, run a second time against itself: no change.");
  const j = result.judge_test;
  say("judge", `The checking code was tried on ${j.faults + j.good} answers written by hand: it missed ${j.missed} of ${j.faults} faults `
    + `and refused ${j.refused} of ${j.good} good answers. It cannot see a meaning turned round or a new claim with no number. `
    + `Answers in this run that a person must read: ${result.person_must_read} of ${result.answers_now} (counted as not right).`);
  dl("prints", Object.entries(result.fingerprints));
}

async function ask() {
  const mine = ++asked;
  $("ask").disabled = true;
  say("ask", "Asking…");
  try {
    const r = await fetch(`/api/check?version=${encodeURIComponent(chosen())}`);
    const out = await r.json();
    if (!r.ok) throw new Error(out.message);
    if (mine !== asked) return;
    result = out;
    show();
  } catch {
    if (mine !== asked) return;
    $("ask").disabled = false;
    say("ask", "That did not work. Ask the 50 questions again");
  }
}

const STEPS = [
  ["choices", "A colleague wants to change one sentence. Pick which one to try."],
  ["action", "Ask the 50 questions with both versions. Press Next and it is done for you."],
  ["case", "Read one case: who asked, both answers, and the words of the source."],
  ["results", "Press another row or try another sentence. That is the whole tool."],
];
let step = -1;

function tour(next) {
  document.querySelectorAll(".pointed").forEach((n) => n.classList.remove("pointed"));
  step = next;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  const [id, text] = STEPS[step];
  say("tour-text", `${step + 1} of ${STEPS.length}. ${text}`);
  say("tour-next", step === STEPS.length - 1 ? "Finish" : "Next");
  $(id).classList.add("pointed");
  $(id).scrollIntoView({ block: "start", behavior: "smooth" });
}

$("tour-start").onclick = () => tour(0);
$("tour-close").onclick = () => tour(-1);
$("tour-next").onclick = async () => {
  if (step === STEPS.length - 1) return tour(-1);
  if (step === 1 && !result) await ask();
  if (step === 1 && !result) return say("tour-text", "The check did not run. Press Next to try again.");
  tour(step + 1);
};
$("ask").onclick = ask;
$("reset").onclick = () => {
  fetch("/api/reset", { method: "POST" }).catch(() => {});
  tour(-1);
  document.querySelector("input[name=version]").checked = true;
  showSentence();
  clearResult();
  $("how").open = false;
  window.scrollTo(0, 0);
};

(async () => {
  try {
    start = await (await fetch("/api/start")).json();
  } catch {
    say("recorded", "The page could not load its data. Reload to try again.");
    return;
  }
  say("in-use", start.in_use);
  say("recorded", `The AI’s answers were recorded on ${start.recorded} (a Claude model). The button searches the documents and checks those answers again, by code.`);
  $("choices").append(...start.choices.map((c, i) => {
    const label = el("label", c.short);
    const input = el("input");
    Object.assign(input, { type: "radio", name: "version", value: c.id, checked: i === 0 });
    input.onchange = () => { showSentence(); clearResult(); };
    label.prepend(input);
    return label;
  }));
  showSentence();
  $("ask").disabled = false;
})();
