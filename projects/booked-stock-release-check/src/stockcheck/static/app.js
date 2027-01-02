"use strict";
const $ = (id) => document.getElementById(id);
const BADGE = { held: "HOLD", go: "MAY GO", with: "WAITS", out: "STAYS OUT", hand: "BY HAND", "needs-hand": "NEEDS A HAND TEST" };


function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter(Boolean));
  return node;
}

function messageBox(opened) {
  const row = (term, text) => el("div", {}, el("dt", { textContent: term }), el("dd", { textContent: text }));
  return el("div", { className: "message", hidden: true },
    el("p", { className: "sentence", textContent: opened.sentence }),
    el("dl", {},
      row("The shop floor sent", opened.sent),
      row("The system books today", opened.today),
      row("After Saturday it would book", opened.after)),
    el("details", {},
      el("summary", { textContent: "The message as sent (JSON)" }),
      el("pre", { textContent: opened.json, tabIndex: 0 })));
}

function card(change) {
  const node = el("li", { className: `change ${change.status}` },
    el("h4", { textContent: `Change ${change.no}: ${change.title}` }),
    el("p", {}, el("span", { className: "badge", textContent: BADGE[change.status] }), change.line),
    el("p", { className: "muted", textContent:
      `${change.plain} Owner: ${change.owner}, ${change.team}. Own test ${change.own_test ? "passed" : "failed"}.` }));
  const back = change.way_back;
  if (back) {
    node.append(el("p", { className: "muted", textContent: `Way back: ${back.text}` }));
    if (back.note) {
      node.append(el("p", { className: "muted" }, `${back.note} `,
        el("a", { href: back.source, textContent: "Source: Microsoft's page on restoring a database" })));
    }
    if (back.wrong_list && back.wrong_list.length) {
      node.append(el("details", {},
        el("summary", { textContent: `The ${back.wrong_list.length} messages of last week it would book wrong` }),
        el("p", { className: "muted", textContent: `Message numbers: ${back.wrong_list.join(", ")}` })));
    }
  }
  if (change.opened) {
    const box = messageBox(change.opened);
    const button = el("button", { type: "button", className: "open", textContent: "Show one message" });
    button.setAttribute("aria-expanded", "false");
    button.addEventListener("click", () => {
      box.hidden = !box.hidden;
      button.setAttribute("aria-expanded", String(!box.hidden));
      button.textContent = box.hidden ? "Show one message" : "Hide the message";
    });
    node.append(button, box);
  }
  return node;
}

function show(result) {

  $("result").hidden = false;
  $("verdict").textContent = result.verdict;
  $("also").textContent = result.also;
  $("order").hidden = !result.order.length;
  $("order").querySelector("ol").replaceChildren(...result.order.map((text) => el("li", { textContent: text })));
  $("changes").replaceChildren(...result.changes.map(card));
}

async function run(choice) {
  const buttons = [$("run"), $("again")];
  buttons.forEach((b) => (b.disabled = true));
  $("error").hidden = true;
  try {
    const response = await fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ choice }),
    });
    if (!response.ok) throw new Error(String(response.status));
    show(await response.json());
    $("verdict").focus({ preventScroll: true });
    $("result").scrollIntoView({ block: "start" });
  } catch {
    $("error").textContent = "The run did not finish. Press the button again.";
    $("error").hidden = false;
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}

function countView({ first, second }) {
  const figures = (way) => el("li", { className: "way" },
    el("h4", { textContent: way.name }),
    el("p", { textContent: `Faulty releases let through: ${way.faulty_let_through} of ${first.faulty}` }),
    el("p", { textContent: `Good releases stopped: ${way.good_stopped} of ${first.good}` }));
  const line = (text, className = "muted") => el("p", { className, textContent: text });
  const nodes = [
    el("ul", { className: "ways" }, ...first.ways.map(figures)),
    line(`${first.unseen.faulty} of the faults are in something last week never sent. This page cannot find them. ` +
      `It asked for a test by hand in ${first.unseen.asked_for_hand_test}, so those releases are neither ` +
      "counted as found nor as let through.", ""),
    line(`Good releases in which this page also asked for a test by hand: ` +
      `${first.good_asked_for_hand_test} of ${first.good}.`, ""),
    line("In these releases each change passed its own test, as on release day, so the first way lets every " +
      "fault through by design. The same hand wrote the releases and the check. The figures do not show what " +
      "real releases look like."),
  ];
  if (second) {
    const parts = second.ways.map((w) => `${w.name.replace(" (this page)", "")} (${w.faulty_let_through} through, ${w.good_stopped} stopped)`);
    nodes.push(line(`A second 60, other items and amounts, run once: ${parts.join("; ")}. ` +
      `${second.unseen.faulty} unseen faults, ${second.unseen.asked_for_hand_test} sent to a hand test.`));
  }
  return nodes;
}

let counted = false;
$("count").addEventListener("toggle", async () => {
  if (!$("count").open || counted) return;
  try {
    const response = await fetch("/api/count");
    if (!response.ok) throw new Error(String(response.status));
    $("count-body").replaceChildren(...countView(await response.json()));
    counted = true;
  } catch {
    $("count-body").textContent = "The count did not load. Close this line and open it again.";
  }
});

const TOUR = [
  ["Step 1 of 4. Every change passed its own test. Next books last week twice.", () => run("go")],
  ["Step 2 of 4. One change holds the release. Next opens one of its messages.", () => {
    const button = document.querySelector(".change.held .open");
    if (button && button.getAttribute("aria-expanded") === "false") button.click();
    if (button) button.closest("li").scrollIntoView({ block: "start" });
  }],
  ["Step 3 of 4. This message shows the wrong amount. Next lets the shop floor send the unit first, and books again.", () => {
    $("choice").value = "units";
    return run("units");
  }],
  ["Step 4 of 4. All six may go. The order of Saturday night stands under the verdict.", closeTour],
];
let step = 0;

function tourStep(n) {
  step = n;
  $("tour").hidden = false;
  $("tour-text").textContent = TOUR[n][0];
  $("tour-next").textContent = n === TOUR.length - 1 ? "Close tour" : "Next";
  $("tour-close").hidden = n === TOUR.length - 1;
}

function closeTour() {
  $("tour").hidden = true;
  $("tour-start").focus({ preventScroll: true });
}

$("run").addEventListener("click", () => {
  $("choice").value = "go";
  run("go");
});
$("again").addEventListener("click", () => run($("choice").value));
$("tour-start").addEventListener("click", () => {
  tourStep(0);
  $("tour-next").focus();
});
$("tour-close").addEventListener("click", closeTour);
$("tour-next").addEventListener("click", async () => {
  const action = TOUR[step][1];
  if (step === TOUR.length - 1) return closeTour();
  $("tour-next").disabled = true;
  await action();
  $("tour-next").disabled = false;
  tourStep(step + 1);
  $("tour-next").focus({ preventScroll: true });
});
$("reset").addEventListener("click", () => {

  $("choice").value = "go";
  $("result").hidden = true;
  $("error").hidden = true;
  $("tour").hidden = true;
  document.querySelectorAll("details").forEach((d) => (d.open = false));
  window.scrollTo(0, 0);
});
