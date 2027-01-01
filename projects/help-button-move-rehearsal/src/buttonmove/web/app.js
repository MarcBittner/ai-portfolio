const $ = (s) => document.querySelector(s);
let current = null;
let shown = null;

const STEPS = [
  ["#answer", "The answer for tonight, from the day just played."],
  ["#story", "The silent button. No message arrives, so there is nothing to compare: only the 24 hours tell."],
  ["#setting", "The one thing you can change. Pick another line and the day is played again."],
  ["#back", "The way back was tried at every quarter hour. Open the worst one to have it played again."],
];
let step = -1;

async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error("The server did not answer. Please try again.");
  return r.json();
}

function markers(row, story, side) {
  const track = $(row + " .track");
  track.replaceChildren();
  const add = (cls, left) => {
    if (left === null) return;
    const i = document.createElement("i");
    i.className = cls;
    i.style.left = left + "%";
    track.append(i);
  };
  add("bar", story.move);
  add("dot", story.last);
  add("ring", story[side].rang);
  $(row + " .said").textContent = story[side].short;
}

function draw(d) {
  $("#intro").hidden = true;
  $("#result").hidden = false;
  document.body.classList.add("played");
  $("#answer h2").textContent = d.answer.head;
  $("#answer p").textContent = d.answer.then;
  $("#answer").className = d.answer.may_move ? "yes" : "no";
  $("#story h3").textContent = d.story.name;
  $("#story .text").textContent = d.story.text;
  markers("#row-old", d.story, "old");
  markers("#row-new", d.story, "new");
  $("#earlier").textContent = shown && shown.choice !== d.choice
    ? `Before, with choice ${shown.choice}: ${shown.answer.head} Now, with choice ${d.choice}: ${d.answer.head}`
    : "";
  $("#others .all").textContent = d.others;
  const n = d.calls_for_nothing;
  $("#others .price").textContent =
    `Choice 3 has a price: the list of last reports is copied ${d.copied_at}, ten minutes before the move. ` +
    `${d.replayed} signals that came in between are played in again. Without that, ${n["3_without_replay"]} calls would go out for nothing.`;
  $("#others .nothing").textContent =
    `Calls made for nothing by the new system: choice 1: ${n["1"]}, choice 2: ${n["2"]}, choice 3: ${n["3"]}.`;
  const w = d.way_back;
  $("#back .sum").textContent =
    `Way back tried at ${w.moments} moments: ${w.left_alone} alarms left alone, ` +
    `${w.twice} moments with an alarm rung twice, ${w.late} with one rung more than a minute late.`;
  $("#turn").hidden = true;
  const f = d.figures;
  $("#proof p").textContent =
    `Checked on written days kept aside from building: ${f.found} of ${f.planted} planted losses or delays found, ` +
    `${f.refused} of ${f.harmless} harmless days refused. Comparing only what each system answers to each message ` +
    `finds ${f.found_by_answers} of the same ${f.planted}, because silence is no message.`;
  $("#message").textContent = d.message;
  shown = d;
}

async function play(choice) {
  current = choice;
  $("#status").textContent = "Playing the day through both systems…";
  document.querySelector(`input[value="${choice}"]`).checked = true;
  try {
    const d = await get(`api/play?choice=${choice}`);
    if (current !== choice) return;
    draw(d);
    history.replaceState(null, "", `?choice=${choice}`);
    $("#status").textContent = "";
  } catch (e) {
    $("#status").textContent = e.message;
  }
}

async function openWorst() {
  const box = $("#turn");
  try {
    const t = await get(`api/turn?choice=${shown.choice}&k=${shown.way_back.worst}`);
    const head = document.createElement("p");
    head.textContent =
      `Played again, handing group 3 back ${t.at}: ${t.left_alone} alarms left alone, ` +
      `${t.twice} rung twice, ${t.late} late. The old desk rang ${t.rung_by_old_after} alarms from then on.`;
    const list = document.createElement("ul");
    for (const note of t.notes) {
      const li = document.createElement("li");
      li.textContent = note;
      list.append(li);
    }
    box.replaceChildren(head, list);
  } catch (e) {
    box.textContent = e.message;
  }
  box.hidden = false;
}

function tour(n) {
  document.querySelectorAll(".lit").forEach((el) => el.classList.remove("lit"));
  step = n;
  if (n < 0 || n >= STEPS.length) {
    $("#coach").hidden = true;
    step = -1;
    return;
  }
  const [sel, text] = STEPS[n];
  $(sel).classList.add("lit");
  $(sel).scrollIntoView({ block: "start", behavior: "smooth" });
  $("#coach p").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("#next").textContent = n === STEPS.length - 1 ? "Close the tour" : "Next";
  $("#coach").hidden = false;
}

function reset() {
  current = null;
  shown = null;
  tour(-1);
  document.querySelector('input[value="1"]').checked = true;
  $("#result").hidden = true;
  $("#intro").hidden = false;
  $("#status").textContent = "";
  document.querySelector("details").open = false;
  document.body.classList.remove("played");
  history.replaceState(null, "", location.pathname);
  window.scrollTo(0, 0);
}

$("#play").addEventListener("click", () => play(1));
$("#setting").addEventListener("change", (e) => play(Number(e.target.value)));
$("#open").addEventListener("click", openWorst);
$("#tour").addEventListener("click", () => tour(0));
$("#next").addEventListener("click", () => tour(step + 1));
$("#reset").addEventListener("click", reset);

const linked = new URLSearchParams(location.search).get("choice");
if (["1", "2", "3"].includes(linked)) play(Number(linked));
