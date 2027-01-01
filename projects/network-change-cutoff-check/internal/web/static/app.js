"use strict";
const $ = (id) => document.getElementById(id);
let state = null;
let busy = false;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function options(select, list, chosen) {
  select.replaceChildren(...list.map((v) => {
    const o = el("option", v.text);
    o.value = v.value;
    return o;
  }));
  if (chosen !== undefined) select.value = chosen;
  if (select.selectedIndex < 0) select.selectedIndex = 0;
}

const target = () => state.choices.find((t) => t.id === $("target").value);
const field = () => target().fields.find((f) => f.id === $("field").value);

function showFields(fieldID, value) {
  options($("field"), target().fields.map((f) => ({ value: f.id, text: f.text })), fieldID);
  showValues(value);
}

function showValues(value) {
  const f = field();
  options($("value"), f.values, value === undefined ? f.current : value);
  const now = f.values.find((v) => v.value === f.current);
  $("now").textContent = now ? "(now " + now.value + ")" : "";
}

function showPicks(pick) {
  const groups = new Map();
  for (const t of state.choices) {
    if (!groups.has(t.group)) groups.set(t.group, el("optgroup"));
    groups.get(t.group).label = t.group;
    const o = el("option", t.text);
    o.value = t.id;
    groups.get(t.group).append(o);
  }
  $("target").replaceChildren(...groups.values());
  $("target").value = pick.target;
  if ($("target").selectedIndex < 0) $("target").selectedIndex = 0;
  showFields(pick.field, pick.value);
}

function flows(list, items, pieces) {
  const shown = (items || []).slice(0, 6).map((f) => el("li", f.from + " → " + f.to + ": " + f.what));
  if (!shown.length) shown.push(el("li", "None."));
  if ((items || []).length > 6) shown.push(el("li", "and " + (items.length - 6) + " more pairs of places"));
  list.replaceChildren(...shown);
}

function showResult(r) {
  $("result").hidden = !r;
  if (!r) return;
  $("result").className = r.verdict;
  $("headline").textContent = r.headline;
  $("summary").textContent = r.summary;
  $("broken").replaceChildren(...(r.broken || []).filter((b) => !r.summary.includes(b.standard)).map((b) => el("p", "Written standard broken: " + b.standard)));
  $("safe").hidden = !(r.kind === "check" && r.verdict === "stopped" && state.pick.target === state.safe.target && state.pick.value === "10.20.16.0/20");
  $("found").replaceChildren(...(r.found || []).map((t) => el("li", t)));

  const short = [];
  for (const [name, label] of [["request", "There"], ["answer", "Back"]]) {
    const legs = ((r.path && r.path.hops) || []).filter((h) => h.way === name);
    if (!legs.length) continue;
    const lost = legs.some((h) => !h.ok);
    const p = el("p", "", lost ? "leg bad" : "leg");
    p.append(el("strong", (lost ? "✗ " : "✓ ") + label + ": "),
      document.createTextNode(legs.filter((h) => h.ok).map((h) => h.name).join(" → ")));
    const stop = legs.find((h) => !h.ok);
    if (stop) p.append(document.createTextNode(" → "), el("strong", stop.name + " stops it"));
    short.push(p);
  }
  $("short").replaceChildren(...short);

  const hops = [];
  let way = "";
  for (const h of (r.path && r.path.hops) || []) {
    if (h.way !== way) {
      way = h.way;
      hops.push(el("li", way === "request" ? "Request, on the way there" : "Answer, on the way back", "way"));
    }
    const li = el("li", "", h.ok ? "" : "bad");
    li.append(el("strong", (h.ok ? "" : "✗ ") + h.name + " "), document.createTextNode(h.note));
    hops.push(li);
  }
  if (!hops.length) hops.push(el("li", "Both ends are on one local network, so no device is crossed."));
  $("path").replaceChildren(...hops);
  $("path-title").textContent = r.path ? r.path.title : "";

  $("change-title").textContent = r.kind === "hand" ? "The change made by hand" : r.verdict === "stopped" ? "The line that does it" : "The line that changes";
  $("change-what").textContent = r.change + ((r.lines || []).length ? " in " + r.lines[0].file + ", line " + r.lines[0].line : "");
  const lines = (r.lines || []).map((l) => el("span", l.op + " " + l.text, l.op === "-" ? "minus" : "plus"));
  $("lines").replaceChildren(...lines);
  $("lines").parentElement.hidden = !lines.length;
  $("plan").textContent = r.plan;

  $("connections").replaceChildren(...(r.connections || []).map((c) => el("li", c.text, c.works ? "" : "off")));
  flows($("lost"), r.lost);
  flows($("opened"), r.opened);
  const s = r.seconds;
  $("counted").textContent = "Compared all traffic in " + r.pieces.toLocaleString("en-US") +
    " pieces (every address, protocol and port): " + r.lost_pieces.toLocaleString("en-US") + (r.lost_pieces === 1 ? " stops working, " : " stop working, ") +
    r.open_pieces.toLocaleString("en-US") + " newly let in. This run: plan " + s.plan.toFixed(1) + " s, comparison " +
    s.check.toFixed(2) + " s" + (s.apply ? ", apply " + s.apply.toFixed(1) + " s." : ".");
}

function enable() {
  const ready = !!(state && state.ready);
  for (const id of ["target", "field", "value", "check", "which", "hand"]) $(id).disabled = busy || !ready;
  $("reset").disabled = $("fill-safe").disabled = busy || !ready;
}

function render(next) {
  state = next;
  if (state.error) {
    $("status").textContent = "The lab could not start on this server, so no change can be checked.";
  } else if (!state.ready) {
    enable();
    setTimeout(load, 1000);
    return;
  } else {
    $("status").textContent = "";
    showPicks(state.pick);
    const which = $("which").value;
    options($("which"), state.hands, which || undefined);
    showResult(state.result);
    $("cardtitle").textContent = state.result && state.result.kind === "check" && state.result.verdict !== "stopped"
      ? "Your change" : "A change waiting to be merged into the network's code";
  }
  enable();
}

async function load() {
  try {
    const res = await fetch("api/state");
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    render(data);
  } catch (e) {
    $("status").textContent = "The server did not answer. Reload the page.";
  }
}

async function send(path, body, waiting) {
  busy = true;
  enable();
  $("status").textContent = waiting;
  let message = "";
  try {
    const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (res.ok) {
      busy = false;
      render(data);
      return true;
    }
    message = data.error || "That did not work.";
  } catch (e) {
    message = "The server did not answer. Try again.";
  }
  busy = false;
  enable();
  $("status").textContent = message;
  return false;
}

$("target").addEventListener("change", () => showFields());
$("field").addEventListener("change", () => showValues());
$("change").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pick = { target: $("target").value, field: $("field").value, value: $("value").value };
  if (await send("api/check", pick, "Running Terraform plan, then comparing all traffic…")) {
    $("headline").scrollIntoView({ block: "nearest" });
  }
});
$("fill-safe").addEventListener("click", () => {
  showPicks(state.safe);
  $("check").scrollIntoView({ block: "center" });
  $("check").focus();
});
$("hand").addEventListener("click", async () => {
  if (await send("api/hand", { which: $("which").value }, "A hand changes a device. Planning, comparing and putting it back…")) {
    $("headline").scrollIntoView({ block: "start" });
  }
});
$("reset").addEventListener("click", () => send("api/reset", {}, "Bringing back the first visit…"));

const tour = [
  ["change", "One change is waiting: a route made tidier. Below it: who it cuts off, and the device that drops the traffic."],
  ["fill-safe", "Press Fill in a tidier route that cuts nobody off, then Check this change. It passes and Terraform applies it. (No such button? Reset sample data first.)"],
  ["handcard", "Now go to the box about a change by hand and press Make this hand change."],
  ["reset", "That is the whole loop. Reset sample data brings back the first visit."],
];
let step = -1;
function showTour(i) {
  document.querySelectorAll(".marked").forEach((n) => n.classList.remove("marked"));
  step = i < tour.length ? i : -1;
  $("tour").hidden = step < 0;
  if (step < 0) return;
  $("tour-step").textContent = "Step " + (step + 1) + " of " + tour.length + ".";
  $("tour-text").textContent = tour[step][1];
  $("tour-next").textContent = step === tour.length - 1 ? "Close" : "Next";
  $(tour[step][0]).classList.add("marked");
  $(tour[step][0]).scrollIntoView({ block: step ? "center" : "nearest" });
}
$("tour-start").addEventListener("click", () => showTour(0));
$("tour-next").addEventListener("click", () => showTour(step + 1));

load();
