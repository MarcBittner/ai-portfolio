"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
const money = (n) => "$" + (Math.round(n / 1000) * 1000).toLocaleString("en-US");
let setup, P, R;
let order = null, leaveOut = [], shown = null, busy = false, tourStep = 0;

const name = (id) => P[id].name;
const say = (text) => { $("msg").textContent = text; };

function readBudget() {
  const raw = $("budget").value.replace(/[$,\s]/g, "");
  if (!/^\d+$/.test(raw) || Number(raw) > setup.budget_max) {
    say("Enter a budget in whole dollars, from 0 to " + money(setup.budget_max) + ".");
    return null;
  }
  return Number(raw);
}

async function compute(note) {
  const budget = readBudget();
  if (budget === null || busy) return false;
  busy = true;
  say("");
  try {
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ budget, order, leave_out: leaveOut }) });
    if (!res.ok) throw new Error();
    const next = await res.json();
    const before = shown;
    shown = next;
    $("budget").value = budget.toLocaleString("en-US");
    render(before, note);
    return true;
  } catch {
    say("The plan could not be worked out just now. Press the button again.");
    return false;
  } finally {
    busy = false;
  }
}

function yearOf(r, id) {
  const y = r.years.find((y) => y.projects.includes(id));
  return y ? y.year : 0;
}

function render(before, note) {
  const r = shown;
  $("result").hidden = false;
  $("reset").hidden = false;
  const flagged = r.risks.filter((x) => x.to_vp);

  const a = $("answer");
  const big = el("p", r.funded.length + " of " + setup.projects.length + " projects funded. Still expected to be lost: " + money(r.left.mean) + " a year on average.", "big");
  a.replaceChildren(big,
    el("p", "With none of the projects it is " + money(r.today.mean) + " a year."),
    el("p", "The range: in 8 years out of 10 the loss is between " + money(r.left.low) + " and " + money(r.left.high) + "; 1 year in 20 is worse than " + money(r.left.bad) + "."),
    el("p", flagged.length ? flagged.length + (flagged.length === 1 ? " risk goes" : " risks go") + " to the Vice President: " + flagged.map((x) => x.name).join("; ") + "." : "No risk is above the limit, so none goes to the Vice President."));

  renderChange(before, note);

  $("years").replaceChildren(...r.years.map((y, i) => {
    const box = el("div", undefined, "year");
    box.append(el("h3", "Year " + y.year), el("div", money(y.spent) + " of " + money(r.budget) + " · " + y.staff + " of " + setup.staff + " people", "note"));
    const list = el("ul");
    for (const id of y.projects) list.append(el("li", name(id) + " (" + money(P[id].cost) + ")"));
    if (!y.projects.length) list.append(el("li", "Nothing fits this year."));
    box.append(list, el("div", "Expected loss a year after this: " + money(r.after[i].mean)));
    return box;
  }));

  $("out").replaceChildren(...r.out.map((o) => {
    const li = el("li");
    li.append(el("b", name(o.id)), el("div", o.why));
    return li;
  }));
  if (!r.out.length) $("out").append(el("li", "Nothing is left out."));

  $("limit-note").textContent = "Written limit of this made-up company: a risk that still costs more than " + money(r.limit) + " a year on average is not the director's to accept. It goes to the Vice President.";
  const top = Math.max(...r.risks.map((x) => x.today));
  $("risks").replaceChildren(...r.risks.map((x) => {
    const li = el("li", undefined, x.to_vp ? "vp" : "");
    li.append(el("b", x.name));
    if (x.to_vp) li.append(el("span", "goes to the Vice President", "flag"));
    li.append(el("div", money(x.left) + " a year left (with no projects: " + money(x.today) + "). Happens in " + Math.round(x.chance * 100) + " years out of 100."));
    const bar = el("div", undefined, "bar");
    const fill = el("i"), mark = el("b");
    fill.style.width = (100 * x.left / top) + "%";
    mark.style.left = (100 * r.limit / top) + "%";
    bar.append(fill, mark);
    li.append(bar);
    return li;
  }));

  renderOrder();
  renderCurve();
}

function renderChange(before, note) {
  const box = $("change");
  if (!before) { box.hidden = true; return; }
  const r = shown;
  const lines = [el("p", note || "Your change", "big")];
  const gone = before.funded.filter((id) => !r.funded.includes(id));
  const came = r.funded.filter((id) => !before.funded.includes(id));
  if (gone.length) lines.push(el("p", "Falls out: " + gone.map(name).join("; ") + ".", "up"));
  if (came.length) lines.push(el("p", "Comes in: " + came.map(name).join("; ") + ".", "down"));
  const moved = r.funded.filter((id) => before.funded.includes(id) && yearOf(r, id) !== yearOf(before, id));
  if (moved.length) lines.push(el("p", "Changes year: " + moved.map((id) => name(id) + " (year " + yearOf(before, id) + " to " + yearOf(r, id) + ")").join("; ") + "."));
  for (const x of r.risks) {
    const old = before.risks.find((o) => o.id === x.id);
    if (x.left === old.left) continue;
    const up = x.left > old.left;
    const vp = x.to_vp && !old.to_vp ? " It now goes to the Vice President." : !x.to_vp && old.to_vp ? " It no longer goes to the Vice President." : "";
    lines.push(el("p", "Risk " + (up ? "goes up" : "goes down") + ": " + x.name + ", " + money(old.left) + " to " + money(x.left) + " a year." + vp, up ? "up" : "down"));
  }
  if (lines.length === 1) lines.push(el("p", "The same projects are funded and the risk is the same."));
  else lines.push(el("p", "All risks together: " + money(before.left.mean) + " to " + money(r.left.mean) + " a year."));
  box.replaceChildren(...lines);
  box.hidden = false;
}

function currentOrder() { return (order || setup.proposed).slice(); }

function withNeeds(id) {
  const out = [];
  for (const need of P[id].needs) for (const x of withNeeds(need)) if (!out.includes(x)) out.push(x);
  out.push(id);
  return out;
}

async function apply(newOrder, newOut, note) {
  const oldOrder = order, oldOut = leaveOut;
  order = newOrder && newOrder.join() !== setup.proposed.join() ? newOrder : null;
  leaveOut = newOut;
  if (!(await compute(note))) { order = oldOrder; leaveOut = oldOut; }
  else $("change").scrollIntoView({ block: "nearest" });
}

function move(id, step) {
  const o = currentOrder(), i = o.indexOf(id), j = i + step;
  if (j < 0) return say("“" + name(id) + "” is already first.");
  if (j >= o.length) return say("“" + name(id) + "” is already last.");
  const [first, second] = step < 0 ? [o[j], id] : [id, o[j]];
  if (P[second].needs.includes(first)) return say("Cannot move: “" + name(second) + "” needs “" + name(first) + "” first.");
  [o[i], o[j]] = [o[j], o[i]];
  apply(o, leaveOut, "You moved “" + name(id) + "”");
}

function force(id) {
  const chain = withNeeds(id);
  const o = [...chain, ...currentOrder().filter((x) => !chain.includes(x))];
  const out = leaveOut.filter((x) => !chain.includes(x));
  if (o.join() === currentOrder().join() && out.length === leaveOut.length) return say("“" + name(id) + "” is already at the front.");
  apply(o, out, "You forced in “" + name(id) + "”");
}

function renderOrder() {
  const r = shown;
  $("proposed").textContent = r.proposed && !r.leave_out.length ? "This is the proposed order" : "Back to the proposed order";
  $("order").replaceChildren(...r.order.map((id, i) => {
    const p = P[id], li = el("li"), y = yearOf(r, id);
    li.append(el("b", (i + 1) + ". " + p.name), el("span", y ? "funded, year " + y : "not funded", "tag"));
    li.append(el("div", money(p.cost) + " · " + p.staff + (p.staff === 1 ? " person" : " people") + " for a year" + (p.needs.length ? " · needs: " + p.needs.map(name).join(", ") : ""), "note"));
    const acts = el("div", undefined, "acts");
    const off = leaveOut.includes(id);
    const add = (label, act) => {
      const b = el("button", label);
      b.type = "button";
      b.setAttribute("aria-label", label + ": " + p.name);
      b.addEventListener("click", act);
      acts.append(b);
    };
    add("Force in", () => force(id));
    add(off ? "Put back" : "Leave out", () => apply(currentOrder(), off ? leaveOut.filter((x) => x !== id) : [...leaveOut, id], (off ? "You put back “" : "You left out “") + p.name + "”"));
    add("Move up", () => move(id, -1));
    add("Move down", () => move(id, 1));
    li.append(acts);
    return li;
  }));
}

function renderCurve() {
  const c = shown.curve, W = 600, H = 300, L = 62, B = 40, T = 14, Rm = 16;
  let last = c.today.findIndex((v) => v < 0.02);
  if (last < 4) last = c.at.length - 1;
  const x = (v) => L + (W - L - Rm) * v / c.at[last], y = (v) => T + (H - T - B) * (1 - v);
  const ns = "http://www.w3.org/2000/svg";
  const node = (tag, attrs, text) => {
    const n = document.createElementNS(ns, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  };
  const svg = node("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Chance that one year costs more than an amount, with no projects and with the plan" });
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    svg.append(node("line", { x1: L, x2: W - Rm, y1: y(v), y2: y(v), stroke: "#e4e1d8" }), node("text", { x: 2, y: y(v) + 4 }, v * 100 + "%"));
  }
  for (const i of [0, Math.round(last / 2), last]) {
    svg.append(node("text", { x: x(c.at[i]), y: H - 18, "text-anchor": i === 0 ? "start" : i === last ? "end" : "middle" }, i ? "$" + (c.at[i] / 1e6).toFixed(1) + " million" : "$0"));
  }
  const line = (vals, color, dash) => svg.append(node("polyline", { points: vals.slice(0, last + 1).map((v, i) => x(c.at[i]) + "," + y(v)).join(" "), fill: "none", stroke: color, "stroke-width": 3, "stroke-dasharray": dash }));
  line(c.today, "#a32b12", "7 5");
  line(c.left, "#1f4fbf", "none");
  $("curve").replaceChildren(svg);
  const at = c.at.indexOf(2000000);
  $("curve-note").textContent = "Read it like this: the chance that one year costs more than $2,000,000 is " + Math.round(c.today[at] * 100) + "% with no projects (red, dashed) and " + Math.round(c.left[at] * 100) + "% with this plan (blue).";
}

function renderMethod() {
  const body = $("method-body");
  const p = (t) => body.append(el("p", t));
  p("All inputs are made up for this demo: the company, the six risks, their ranges, the ten projects, their prices, people and effects, the budget and the limit. No real company's data is used.");
  p("The method is Open FAIR, a standard of The Open Group for putting security risk in money. For each risk: how often an attack is tried (threat event frequency), what share of tries cause a loss (vulnerability), what one loss costs the company itself (primary loss), how often it also brings outside costs such as claims and fines (secondary loss event frequency), and how large those are (secondary loss magnitude). Each is a range: lowest, most likely, highest.");
  p("The program plays " + setup.runs.toLocaleString("en-US") + " possible years for each risk (a Monte Carlo simulation, in numpy) and counts the loss of each year. The random seed is fixed, so two plans meet the same years and every difference comes from your choice. A funded project multiplies one of the factors down; the sizes of those effects are made up too. A project counts from the end of the year that pays for it, and unspent money does not carry over.");
  const links = el("p");
  [["The Open Group: Open FAIR", "https://www.opengroup.org/open-fair"], ["FAIR Institute: what is FAIR", "https://www.fairinstitute.org/what-is-fair"], ["Factor analysis of information risk", "https://en.wikipedia.org/wiki/Factor_analysis_of_information_risk"]].forEach(([t, h], i) => {
    const link = el("a", t);
    link.href = h;
    link.rel = "noopener";
    links.append(i ? " · " : "Read about it: ", link);
  });
  body.append(links);
  const range = (r, f) => r.map(f).join(" / ");
  const pct = (v) => Math.round(v * 100) + "%";
  for (const risk of setup.risks) {
    body.append(el("h3", risk.name + " (made up)"));
    const t = el("table");
    for (const [label, val] of [["Attacks tried a year", range(risk.tef, String)], ["Share that cause a loss", range(risk.vuln, pct)], ["One loss, own costs", range(risk.primary, money)], ["Share with outside costs", range(risk.slef, pct)], ["Outside costs", range(risk.secondary, money)]]) {
      const tr = el("tr");
      tr.append(el("th", label), el("td", val + " (lowest / most likely / highest)"));
      t.append(tr);
    }
    body.append(t);
  }
  const riskName = Object.fromEntries(setup.risks.map((r) => [r.id, r.name]));
  body.append(el("h3", "What each project does (made up)"));
  for (const project of setup.projects) {
    p(project.name + ": " + project.effects.map(([id, factor, m]) => (factor === "vuln" ? "successful attacks" : "cost of one loss") + " down " + Math.round((1 - m) * 100) + "% for “" + riskName[id] + "”").join("; ") + ".");
  }
}

const TOUR = [
  ["budget", "1 of 4. Set the yearly budget, then press “Work out the plan”. Next does it for you."],
  ["plan-box", "2 of 4. The plan by year. Under it: each project that did not fit, and why."],
  ["cut", "3 of 4. Press “Cut the budget by a fifth”. You see which project falls out and which risk goes up."],
  ["risk-box", "4 of 4. A risk still above the written limit is marked for the Vice President."],
];

function showTour(step) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  tourStep = step;
  $("tour").hidden = step === 0;
  if (!step) return;
  const [id, text] = TOUR[step - 1];
  $("tour-text").textContent = text;
  $("tour-next").textContent = step === TOUR.length ? "Close" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: step === 1 ? "center" : "start" });
}

async function start() {
  setup = await (await fetch("/api/setup")).json();
  P = Object.fromEntries(setup.projects.map((p) => [p.id, p]));
  $("budget").value = setup.budget.toLocaleString("en-US");
  renderMethod();
  $("form").addEventListener("submit", (e) => { e.preventDefault(); compute("You set the budget"); });
  $("cut").addEventListener("click", async () => {
    const budget = readBudget();
    if (budget === null) return;
    if (budget === 0) return say("The budget is already 0: there is nothing left to cut.");
    const old = $("budget").value;
    $("budget").value = String(Math.round(budget * 0.8));
    if (await compute("You cut the budget by a fifth")) $("change").scrollIntoView({ block: "nearest" });
    else $("budget").value = old;
  });
  $("proposed").addEventListener("click", () => {
    if (!order && !leaveOut.length) return say("The list is already in the proposed order.");
    apply(null, [], "Back to the proposed order");
  });
  $("reset").addEventListener("click", () => {
    order = null; leaveOut = []; shown = null;
    $("budget").value = setup.budget.toLocaleString("en-US");
    $("result").hidden = true;
    $("reset").hidden = true;
    $("method").open = false;
    say("");
    showTour(0);
    window.scrollTo(0, 0);
  });
  $("tour-start").addEventListener("click", () => showTour(1));
  $("tour-next").addEventListener("click", async () => {
    if (tourStep === 1 && !shown && !(await compute("You set the budget"))) return;
    showTour(tourStep === TOUR.length ? 0 : tourStep + 1);
  });
}

start().catch(() => say("The page could not load its data. Reload it."));
