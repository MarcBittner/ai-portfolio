"use strict";
const $ = (id) => document.getElementById(id);
const WORDS = {
  "-3": "A much better", "-2": "A better", "-1": "A slightly better",
  "1": "B slightly better", "2": "B better", "3": "B much better",
};
const TOUR = [
  "Read the answer: hold or deliver, and the score against the black limit line.",
  "Open one of the 5 below and read why the judges split.",
  "Press “Send these 5 back” and watch the score, the verdict and the number left.",
  "Now drag the limit to about 0.8 and read what it would cost. “Reset sample data” starts over.",
];
let sent = 0;
let step = 0;
let latest = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function meaning(score) {
  if (score < 0.667) return "Weak agreement: too weak to rely on.";
  if (score < 0.8) return "Fair agreement: enough for cautious conclusions only.";
  return "Strong agreement: commonly relied on.";
}

const rename = (text) => text.replace(/@?Response\s*([12])/g, (_, n) => "Answer " + (n === "1" ? "A" : "B"));

function card(item) {
  const li = el("li");
  li.append(el("p", `Comparison ${item.number} · gap ${item.gap}`, "fine"), el("p", item.question, "q"));
  const scale = el("div", undefined, "scale");
  scale.setAttribute("role", "img");
  scale.setAttribute("aria-label", "Judges ticked: " + item.judges.map((j) => WORDS[j.choice]).join(", "));
  // 0, "about the same", is a step of the scale that nobody ticked in this data.
  for (const value of [-3, -2, -1, 0, 1, 2, 3]) {
    scale.append(el("div", "●".repeat(item.judges.filter((j) => j.choice === value).length)));
  }
  const ends = el("div", undefined, "ends");
  ends.append(el("span", "◀ A much better"), el("span", "same"), el("span", "B much better ▶"));
  const more = el("details");
  more.append(el("summary", "Read both answers and every judge's reason"));
  const answers = el("div", undefined, "answers");
  for (const [name, text] of [["Answer A", item.answer_a], ["Answer B", item.answer_b]]) {
    const box = el("div");
    box.append(el("b", name), el("p", text, "text"));
    answers.append(box);
  }
  more.append(answers);
  item.judges.forEach((judge, i) => {
    more.append(el("p", `Judge ${i + 1}: ${WORDS[judge.choice]}`, "q"), el("p", rename(judge.reason), "text"));
  });
  li.append(scale, ends, more);
  return li;
}

function cost(d) {
  const lost = d.sent_back
    ? `Sent back so far: ${d.sent_back} of ${d.total} (${Math.round((100 * d.sent_back) / d.total)}%). You would deliver ${d.kept}.`
    : `Nothing sent back: all ${d.total} are in the batch.`;
  let need;
  if (d.need_to_send_back === null) need = "This limit cannot be reached by sending comparisons back.";
  else if (d.need_to_send_back === 0) need = "This limit is met with all of them, so it costs no comparisons.";
  else if (d.need_to_send_back <= d.sent_back) need = `Meeting this limit took ${d.need_to_send_back} of ${d.total} sent back.`;
  else need = `To meet this limit, ${d.need_to_send_back} of ${d.total} have to be sent back in all.`;
  const low = d.limit < 0.667 ? " A limit below 0.667 promises the client data that is usually discarded." : "";
  const now = d.verdict === "deliver" ? "Deliver" : "Hold";
  return `${now} at ${d.score.toFixed(3)}. ${lost} ${need}${low}`;
}

function show(d, redraw) {
  $("result").hidden = false;
  $("verdict").classList.toggle("deliver", d.verdict === "deliver");
  $("word").textContent = d.verdict === "deliver" ? "Deliver" : "Hold";
  $("score").textContent = d.score.toFixed(3);
  $("meaning").textContent = `${meaning(d.score)} The limit is ${d.limit.toFixed(3)}.`;
  $("fill").style.width = `${Math.max(0, d.score) * 100}%`;
  $("mark").style.left = `${d.limit * 100}%`;
  $("limit-value").textContent = d.limit.toFixed(3);
  $("cost").textContent = cost(d);
  $("send").disabled = !d.can_send_back;
  $("send").textContent = d.can_send_back
    ? "Send these 5 back to be judged again"
    : `No more can be sent back: ${d.kept} is the smallest batch this page counts`;
  if (redraw) $("list").replaceChildren(...d.furthest.map(card));
}

async function load(redraw) {
  const mine = ++latest;
  try {
    const response = await fetch(`/api/check?limit=${$("limit").value}&sent=${sent}`);
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (mine !== latest) return false;
    $("error").hidden = true;
    show(data, redraw);
    return true;
  } catch {
    $("error").textContent = "The check did not answer. Press the button again.";
    $("error").hidden = false;
    return false;
  }
}

function tour() {
  $("tour").hidden = step >= TOUR.length;
  if ($("tour").hidden) return;
  $("tour-step").textContent = `Step ${step + 1} of ${TOUR.length}.`;
  $("tour-text").textContent = TOUR[step];
  $("tour-next").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
}

function start() {
  latest += 1; // drop an answer still on its way
  sent = 0;
  step = 0;
  $("limit").value = "0.667";
  $("go").hidden = false;
  $("result").hidden = true;
  window.scrollTo(0, 0);
}

$("go").addEventListener("click", async () => {
  if (await load(true)) {
    $("go").hidden = true;
    tour();
  }
});
$("limit").addEventListener("input", () => load(false));
$("send").addEventListener("click", async () => {
  $("send").disabled = true;
  sent += 5;
  if (await load(true)) {
    $($("tour").hidden ? "verdict" : "tour").scrollIntoView({ block: "start" });
  } else {
    sent -= 5;
    $("send").disabled = false;
  }
});
$("reset").addEventListener("click", start);
$("tour-next").addEventListener("click", () => {
  step += 1;
  tour();
});
// Some browsers keep form values across a reload.
$("limit").value = "0.667";
