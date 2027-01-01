"use strict";
const $ = (id) => document.getElementById(id);
const STAGES = ["Copying data to the new side", "5% of requests to the new side", "25% to the new side",
  "All requests to the new side", "Old copy no longer updated"];
const SHORT = ["Copy data", "5%", "25%", "100%", "Old switched off"];
let moved = [], state = null, running = null, visit = 0;

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function ask(url, options) {
  const answer = await fetch(url, options);
  const body = await answer.json();
  if (!answer.ok) throw new Error(body.error);
  return body;
}

const name = (id) => state.systems.find((s) => s.id === id).name;
const dollars = (n) => "$" + Math.round(n).toLocaleString("en-US");
const times = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function say(text, cls) {
  $("result").textContent = text;
  $("result").className = cls || "";
}

function draw() {
  const next = state.steps[0];
  $("next").textContent = running ? "Moving" : next ? `Move the next one: ${next.name}` : "All eight have moved";
  $("next").disabled = !!running || !next;
  $("break").disabled = !running || running.broken;
  $("why").textContent = running ? `Readers use all eight systems. Only requests for ${running.systems.map(name).join(" and ")} ` +
    "go over to the new place: 5%, 25%, then all. About 10 seconds."
    : next ? 'While a move runs, "Make the new place fail" shows whether readers go back to the old place by themselves.'
      : "Nothing is left to move. Press Start over to begin again.";

  const order = $("order");
  order.replaceChildren();
  const done = state.systems.filter((s) => s.moved);
  if (done.length) {
    const item = element("li", "", "moved");
    item.append(element("b", "Already moved: " + done.map((s) => s.name).join(", ")));
    order.append(item);
  }
  state.steps.forEach((step, i) => {
    const item = element("li", "", i === 0 ? "upnext" : "");
    item.append(element("b", step.name + (i === 0 ? " (next)" : "")), element("p", step.reason));
    const actions = element("div", "", "actions");
    const add = (label, systems) => {
      const button = element("button", label);
      button.disabled = !!running;
      button.dataset.move = systems.join(",");
      button.onclick = () => move(systems);
      actions.append(button);
    };
    if (step.systems.length > 1) step.systems.forEach((s) => add(`Move only ${name(s)}`, [s]));
    else if (i > 0) add("Move it now, before its turn", step.systems);
    item.append(actions);
    order.append(item);
  });

  const body = $("costs");
  body.replaceChildren();
  let today = 0, aws = 0;
  for (const row of state.costs.rows) {
    const line = element("tr", "", moved.includes(row.id) ? "moved" : "");
    line.append(element("td", row.name), element("td", row.today ? dollars(row.today) : "none"),
      element("td", dollars(row.aws)), element("td", row.size));
    body.append(line);
    today += row.today;
    aws += row.aws;
  }
  const total = element("tr", "", "total");
  total.append(element("td", "All eight"), element("td", dollars(today)), element("td", dollars(aws)), element("td"));
  body.append(total);
  const prices = $("prices");
  prices.replaceChildren();
  for (const price of state.costs.prices) {
    const item = element("li", `${price.what}: $${price.usd}, AWS price list opened ${state.costs.date}. `);
    const link = element("a", price.source);
    link.href = price.source;
    item.append(link);
    prices.append(item);
  }
}

function stages(snapshot) {
  const list = $("phases");
  list.replaceChildren();
  const labels = snapshot ? snapshot.phases.map((p) => p.label) : [];
  const back = labels.includes("Back on the old side");
  const live = snapshot && snapshot.outcome === "running";
  STAGES.forEach((label, i) => {
    const cls = live && snapshot.phase === label ? "now" : labels.includes(label) ? "done" : "";
    list.append(element("li", SHORT[i], cls));
  });
  if (back) list.append(element("li", "Went back", "back"));
}

function counts(snapshot) {
  for (const key of ["old", "new", "errors"]) $(key).textContent = snapshot ? snapshot[key] : 0;
  $("errorbox").className = snapshot && snapshot.errors ? "bad" : "";
  stages(snapshot);
}

function subscribers(s) {
  if (!s.subscribed) return "";
  const kept = s.subscribed - s.lost;
  return ` ${times(s.subscribed, "reader")} subscribed during the move; ${kept === s.subscribed ? "all" : kept} can still read.`;
}

function outcome(s, early) {
  const sent = s.old + s.new;
  if (s.outcome === "stopped") return say("The move stopped without a result. Press the button to try again.", "bad");
  if (s.outcome === "moved") {
    const late = s.broken ? " The failure came too late for any request to meet it." : "";
    const ahead = early ? " It went before its turn and nothing broke: the order is caution. Only splitting Reader " +
      "sign-in from Subscriptions blocks readers." : "";
    return say(`${s.name}: moved. No errors in ${sent} requests to all eight systems.${ahead}${subscribers(s)} ` +
      `${times(s.calls_across, "time")}, one system had to ask another that was in the other place. That is instant here; ` +
      `between real sites it is slower.${late}`, "good");
  }
  let cause = s.broken ? "The new place was made to fail on purpose. " : "";
  if (s.paywall && !s.together) {
    const partner = state.systems.find((x) => x.id === s.systems[0]).group.filter((g) => g !== s.systems[0]);
    cause += `${times(s.paywall, "paying reader")} met the paywall (the block for people who have not paid): ${s.name} moved without ${partner.map(name)}, ` +
      "and both write the reader table (the list of who has paid), so one place was reading an out-of-date list. ";
  }
  const back = s.phases[s.phases.length - 1];
  say(`${s.name}: went back by itself. ${cause}${s.errors} of ${sent} requests failed, over ` +
    `${(s.error_ms / 1000).toFixed(2)} seconds. Back on the old place: ${s.last_phase_errors} errors in ` +
    `${back.sent} requests.${subscribers(s)}`, "bad");
}

async function refresh() {
  state = await ask("/api/state?moved=" + moved.join(","));
  draw();
}

async function move(systems) {
  const mine = visit;
  const early = systems.join() !== state.steps[0].systems.join();
  running = { systems, broken: false };
  draw();
  counts(null);
  say(`Moving ${systems.map(name).join(" and ")}.`);
  $("live").scrollIntoView({ behavior: "smooth", block: "nearest" });
  try {
    const { id } = await ask("/api/moves", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ moved, systems }),
    });
    running.id = id;
    let snapshot;
    do {
      await new Promise((r) => setTimeout(r, 250));
      if (mine !== visit) return;
      snapshot = await ask("/api/moves/" + id);
      if (mine !== visit) return;
      counts(snapshot);
    } while (snapshot.outcome === "running");
    if (snapshot.outcome === "moved") moved = moved.concat(snapshot.systems);
    running = null;
    await refresh();
    outcome(snapshot, early);
  } catch (error) {
    if (mine !== visit) return;
    running = null;
    draw();
    say(error.message, "bad");
  }
}

$("next").onclick = () => move(state.steps[0].systems);
$("break").onclick = async () => {
  if (!running || !running.id) return;
  running.broken = true;
  draw();
  try {
    await ask(`/api/moves/${running.id}/break`, { method: "POST" });
  } catch (error) {
    say(error.message, "bad");
  }
};
$("reset").onclick = async () => {
  visit += 1;
  const id = running && running.id;
  running = null;
  moved = [];
  endTour();
  counts(null);
  say("Nothing has moved yet.");
  if (id) await fetch(`/api/moves/${id}/stop`, { method: "POST" });
  await refresh();
  window.scrollTo(0, 0);
};

const TOUR = [
  ["#next", "Press this button. One system moves while readers keep asking for pages. About 10 seconds."],
  ["#live .counters", "Each number is counted from real requests: who answered, and how many failed."],
  ['[data-move="subscriptions"]', 'Now try "Move only Subscriptions". Paying readers get blocked as if they had not paid, and the move goes back by itself.'],
  ["#break", 'Last: start any move and press "Make the new place fail". It goes back by itself.'],
];
let step = -1;
function endTour() {
  step = -1;
  $("tour").hidden = true;
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
}
function showTour(i) {
  endTour();
  if (i >= TOUR.length) return;
  step = i;
  const [selector, text] = TOUR[i];
  const target = document.querySelector(selector);
  if (target) {
    target.classList.add("marked");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  $("tourtext").textContent = `${i + 1} of ${TOUR.length}. ${text}`;
  $("tournext").textContent = i === TOUR.length - 1 ? "Close" : "Next";
  $("tour").hidden = false;
}
$("tourstart").onclick = () => showTour(0);
$("tournext").onclick = () => showTour(step + 1);

counts(null);
refresh().catch((error) => say(error.message, "bad"));
