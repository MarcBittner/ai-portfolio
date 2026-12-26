const $ = (id) => document.getElementById(id);
const KEY = "event-night-cover-1";
const DAY = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const ROLE = { desk: "service desk", "second desk": "second desk seat", network: "network engineer", lead: "lead" };
const SHIFT = {
  "Los Angeles": { noon: "12:00 to 21:00 Pacific", late: "16:00 to 01:00 Pacific", later: "17:00 to 02:00 Pacific", on_call: "day shift, then on call to 02:00 Pacific", rest: "day off" },
  London: { early: "05:00 to 14:00 London", late: "15:00 to 00:00 London", on_call: "day shift, then on call to 02:00 London", rest: "day off" },
};
const num = (n) => Math.round(n).toLocaleString("en-US");
const usd = (n) => "$" + num(n);
const plural = (n, one, many = one + "s") => `${num(n)} ${n === 1 ? one : many}`;

let st = null; // everything a visitor has; the server keeps nothing
let busy = false;
let pressed = null; // the button that started the work, so that it can say what is going on
for (const kind of ["click", "change"]) document.addEventListener(kind, (e) => { if (!busy) pressed = kind === "click" ? e.target.closest?.("button") : null; }, true);

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(st)); } catch { /* a private window may refuse; the page works on without it */ }
}

function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style") e.style.cssText = v;
    else if (k.includes("-")) e.setAttribute(k, v);
    else e[k] = v;
  }
  e.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return e;
}

async function call(path, body) {
  let r;
  try {
    r = await fetch("/api/" + path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(120000) } : undefined);
  } catch (e) {
    if (e.name === "TimeoutError") throw new Error("The search took more than two minutes. Press the button again, or try fewer people or events.");
    throw new Error("The server does not answer. Check the connection and press the button again.");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || "The server could not do this. Press the button again.");
  return data;
}

async function run(what, work, { errorBox = "error", stay = false } = {}) {
  if (busy) return;
  busy = true;
  $(errorBox).hidden = true;
  document.querySelectorAll("button, #week, .fields input").forEach((b) => (b.disabled = true));
  $("verdict").querySelector(".busy")?.remove();
  const line = el("p", { className: "busy" }, what);
  $("verdict").append(line);
  const button = pressed;
  const label = button?.textContent;
  if (button) button.textContent = what;
  const slow = setTimeout(() => {
    line.textContent = `${what} The server makes one plan at a time, so another visitor may be ahead of you.`;
    if (button) button.textContent = "Still working…";
  }, 10000);
  let ok = true;
  try {
    await work();
    save();
  } catch (e) {
    ok = false;
    $(errorBox).textContent = e.message;
    $(errorBox).hidden = false;
    $(errorBox).scrollIntoView({ block: "nearest" });
  }
  clearTimeout(slow);
  if (button) button.textContent = label;
  busy = false;
  if (st) render();
  else {
    line.remove();
    document.querySelectorAll("button, #week").forEach((b) => (b.disabled = false));
    $("verdict").replaceChildren(el("button", { onclick: () => run("Loading the sample…", () => fresh()) }, "Load the sample again"));
  }
  if (ok && !stay && $("verdict").getBoundingClientRect().top < 0) $("verdict").scrollIntoView();
}

const person = (id) => st.s.people.find((p) => p.id === id);
const planNow = () => st.plan?.moves ?? st.agreed ?? [];
const shown = () => (st.view === "plan" ? st.plan?.result ?? st.hurt ?? st.agreedEval ?? st.base : st.base);
const coveredIn = (r) => r.events.filter((e) => e.covered).length;
const shiftText = (m) => SHIFT[person(m.person)?.city ?? "Los Angeles"][m.shift];

function gapText(g) {
  const show = g.events.length ? ` for ${g.events.join(" and ")}` : "";
  const where = g.role === "network" ? ` in ${g.city}` : "";
  return `${DAY[g.day]} ${g.pt_from} to ${g.pt_to} Pacific: no ${ROLE[g.role]}${where}${show}`;
}

// actions

async function fresh(keepWeek) {
  const s = keepWeek ?? (await call("sample"));
  const base = await call("evaluate", { scenario: s });
  st = { s, base, plan: null, agreed: null, agreedEval: null, hurt: null, view: "base", closers: null, replay: null, diff: null };
  st.tables = await call("tables", { scenario: s });
}

const clearProof = () => { st.closers = null; st.replay = null; };

async function makePlan() {
  const p = await call("plan", { scenario: st.s, adopted: st.agreed && st.s.absences.length ? st.agreed : null });
  st.plan = p;
  st.view = "plan";
  clearProof();
}

async function change(label, edit) {
  const old = st.plan ?? (st.agreed ? { moves: st.agreed, result: st.agreedEval } : null);
  const s = structuredClone(st.s);
  edit(s);
  const hadAbsence = s.absences.length > 0;
  s.absences = [];
  const base = await call("evaluate", { scenario: s });
  const plan = old ? await call("plan", { scenario: s }) : null;
  st = { ...st, s, base, plan, agreed: null, agreedEval: null, hurt: null, view: old ? "plan" : "base", diff: null };
  clearProof();
  st.tables = await call("tables", { scenario: s });
  if (old) {
    const gaps = (r) => new Set(r.gaps.map(gapText));
    const was = gaps(old.result);
    const now = gaps(plan.result);
    st.diff = {
      label: label + (hadAbsence ? " The absence was cleared." : ""),
      riskWas: old.result.at_risk, coveredWas: coveredIn(old.result),
      closed: [...was].filter((g) => !now.has(g)), opened: [...now].filter((g) => !was.has(g)),
    };
  }
}

async function agree() {
  st.agreed = st.plan.moves;
  st.agreedEval = st.plan.result;
  st.plan = null;
  st.hurt = null;
  st.diff = null;
}

async function report(who, day, days) {
  const s = structuredClone(st.s);
  s.absences = [...s.absences.filter((a) => !(a.person === who && a.day === day)), { person: who, day, days }];
  const hurt = await call("evaluate", { scenario: s, moves: st.agreed });
  const base = await call("evaluate", { scenario: s });
  st = { ...st, s, hurt, base, view: "plan" };
  clearProof();
}

// drawing

function verdict() {
  const box = $("verdict");
  const r = shown0();
  const total = r.events.length;
  const covered = coveredIn(r);
  const worst = r.gaps.find((g) => g.events.length);
  box.className = !worst ? "ok" : "";
  const lines = [];
  const buttons = [];
  if (st.hurt && !st.plan) {
    const a = st.s.absences.at(-1);
    lines.push(el("p", { className: "big" }, `${a.person} is out from ${DAY[a.day]}. The agreed plan now leaves ${num(st.hurt.at_risk)} people-hours at risk, up from ${num(st.agreedEval.at_risk)}.`));
    if (worst) lines.push(el("p", {}, `Largest gap: ${gapText(worst)}.`));
    buttons.push(el("button", { onclick: () => run("Looking for the smallest repair…", makePlan) }, "Repair the plan"));
  } else if (st.plan) {
    const before = st.plan.before;
    lines.push(el("p", { className: "big" }, st.plan.changes
      ? st.plan.changes.length
        ? `${plural(st.plan.changes.length, "changed shift")} bring${st.plan.changes.length === 1 ? "s" : ""} the risk back from ${num(before.at_risk)} to ${num(r.at_risk)} people-hours.`
        : "No change is worth a call. Every possible change saves less than the smallest gain you set."
      : st.plan.moves.length
        ? `${plural(st.plan.moves.length, "moved shift")} for ${usd(r.cost)} take${st.plan.moves.length === 1 ? "s" : ""} the week from ${num(before.at_risk)} to ${num(r.at_risk)} people-hours at risk.`
        : "No move within this budget and these rules makes the week safer."));
    lines.push(el("p", {}, `${covered} of ${plural(total, "event")} fully covered. `, worst ? `Largest gap left: ${gapText(worst)}.` : "No gap is left during an event."));
    if (!st.plan.proven) lines.push(el("p", { className: "busy" }, "The search stopped at its time limit. This is the best plan found, a better one may exist."));
    buttons.push(el("button", { onclick: () => run("Saving…", agree) }, "Agree this plan"));
  } else if (st.agreed) {
    lines.push(el("p", { className: "big" }, `Plan agreed: ${plural(st.agreed.length, "moved shift")}, ${covered} of ${plural(total, "event")} fully covered.`));
    lines.push(el("p", {}, "Now test it. Report somebody out below, or run last month's incidents through it."));
  } else {
    lines.push(el("p", { className: "big" }, worst
      ? `${DAY[worst.day]} ${worst.pt_from} to ${worst.pt_to} Pacific: no ${ROLE[worst.role]} ${worst.role === "network" ? `in ${worst.city}` : "on shift in either city"}. ${worst.events.join(" and ")} ${worst.events.length > 1 ? "fall" : "falls"} in this gap.`
      : total ? "Each event has a service desk, a network engineer in its city and a lead." : "No events this week."));
    if (total) lines.push(el("p", {}, `${covered} of ${plural(total, "event")} ${total === 1 ? "has" : "have"} a service desk, a network engineer in the city and a lead from two hours before doors to one hour after the end. Counted as people who depend on an empty seat times the hours it is empty, that is ${num(r.at_risk)} people-hours at risk this week.`));
    buttons.push(el("button", { onclick: () => run("Searching the shift moves…", makePlan) }, "Plan the cover"));
  }
  box.replaceChildren(...lines, el("div", { className: "row" }, buttons));
}
const shown0 = () => st.plan?.result ?? st.hurt ?? st.agreedEval ?? st.base;

function chart() {
  const r = shown();
  const pct = (n) => (n / 48) * 100 + "%";
  const out = [];
  let lastAxis = "";
  for (const row of r.lanes) {
    const shift = row.hours[0].join();
    if (shift !== lastAxis || row.slots !== 48) {
      lastAxis = row.slots === 48 ? shift : "";
      const marks = row.hours.map((h, i) => [h, i]).filter(([, i]) => i % 3 === 0 && i > 0 && i < row.hours.length - 1);
      out.push(el("div", { className: "axis" }, el("div", {}, el("span", { className: "wide" }, "Los Angeles"), el("span", { className: "narrow" }, "LA"), el("br"), el("span", { className: "wide" }, "London"), el("span", { className: "narrow" }, "LON")),
        el("div", { className: "track" }, marks.map(([h, i]) => el("span", { style: `left:${pct(i * 2)}`, className: i % 6 ? "odd" : "" }, el("b", {}, h[0] + ":00"), h[1] + ":00")))));
    }
    const track = el("div", { className: "track" });
    for (const e of r.events.filter((x) => x.row === row.day)) {
      const at = (x) => Math.max(0, Math.min(row.slots, x - row.first));
      const box = el("div", { className: "ev", title: `${e.name}, ${e.site}, ${num(e.people)} people. Doors ${e.doors}, ends ${e.end} ${e.city} time.` });
      const text = () => [e.name, el("span", { className: "crowd" }, `, ${num(e.people)}`)];
      box.append(el("i", { style: `left:${pct(at(e.window_from))};width:${pct(at(e.window_to) - at(e.window_from))}` }),
        el("i", { className: "on", style: `left:${pct(at(e.doors_slot))};width:${pct(at(e.end_slot) - at(e.doors_slot))}` }),
        at(e.window_from) >= 18
          ? el("span", { style: `right:${pct(48 - at(e.window_from))};max-width:${pct(at(e.window_from))}` }, text())
          : el("span", { style: `left:${pct(at(e.window_to))};max-width:${pct(48 - at(e.window_to))}` }, text()));
      track.append(box);
    }
    if (!track.childElementCount) track.append(el("div", { className: "ev" }));
    for (const role of ["desk", "network", "lead"]) {
      const lane = el("div", { className: "lane" }, el("em", {}, role[0].toUpperCase() + role.slice(1)));
      for (const x of row.lanes[role]) {
        const place = `left:${pct(x.from)};width:${pct(x.to - x.from)};`;
        const bands = [["la", x.la], ["ldn", x.london], ["call", x.call]].filter(([, n]) => n);
        const full = bands.length + (x.empty ? 1 : 0);
        bands.forEach(([c, n], i) => lane.append(el("i", { className: c, title: `${n} ${c === "la" ? "in Los Angeles" : c === "ldn" ? "in London" : "on call"}`, style: `${place}top:${(i * 100) / full}%;height:${100 / full}%` })));
        if (x.empty) {
          lane.append(el("i", { className: "none", title: `Nobody for ${plural(x.empty, "seat")}: ${ROLE[role]}`, style: `${place}${full > 1 ? `top:${((full - 1) * 100) / full}%` : ""}` }, x.to - x.from >= 8 && full === 1 ? "nobody" : ""));
        }
      }
      track.append(lane);
    }
    out.push(el("div", { className: "night" },
      el("div", {}, DAY[row.day].slice(0, 3), " ", el("small", {}, new Date(row.date + "T12:00Z").toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }))), track));
  }
  $("chart").replaceChildren(...out);
  const has = st.plan || st.agreed;
  $("tabs").replaceChildren(...(has ? [["base", "Roster today"], ["plan", st.hurt && !st.plan ? "Plan without " + st.s.absences.at(-1).person : "With the plan"]].map(([v, t]) =>
    el("button", { "aria-pressed": st.view === v, onclick: () => { st.view = v; save(); render(); } }, t)) : []));
}

function decide() {
  const box = $("decide");
  const set = st.s.settings;
  const wrong = el("p", { className: "bad", hidden: true, role: "alert" });
  const field = (label, key, min, max, step, say) => el("label", {}, label, el("input", {
    type: "number", value: set[key], min, max, step,
    onchange: (e) => {
      const v = Number(e.target.value);
      if (e.target.value === "" || !(v >= min && v <= max)) {
        wrong.textContent = `${label.replace(/, (\$|people-hours)$/, "")}: enter a number from ${num(min)} to ${num(max)}. It stays at ${say(set[key])}.`;
        wrong.hidden = false;
        e.target.value = set[key];
        return;
      }
      const was = set[key];
      run("Planning again…", () => change(`${label}: ${say(was)} changed to ${say(v)}.`, (s) => { s.settings[key] = v; }));
    },
  }));
  const parts = [el("h2", {}, st.agreed && !st.plan ? "Test the agreed plan" : "Your limits")];
  if (st.agreed && !st.plan) {
    const who = el("select", { id: "who" }, st.s.people.map((p) => el("option", { value: p.id }, p.id)));
    const moved = [...st.agreed].filter((m) => m.shift !== "rest" && m.day >= 3 && !st.s.absences.some((a) => a.person === m.person)).sort((a, b) => a.day - b.day);
    const pick = moved.find((m) => person(m.person)?.team === "desk") ?? moved[0];
    const day = el("select", { id: "outday" }, DAY.map((d, i) => el("option", { value: i }, d)));
    if (pick) { who.value = pick.person; day.value = pick.day; }
    const days = el("select", { id: "outdays" }, [1, 2, 3, 4, 5, 6, 7].map((n) => el("option", { value: n }, plural(n, "day"))));
    days.value = 2;
    parts.push(el("div", { className: "fields" }, el("label", {}, "Who is out", who), el("label", {}, "From", day), el("label", {}, "For", days),
      el("button", { onclick: () => run("Checking the plan without them…", () => report(who.value, Number(day.value), Number(days.value))) }, "Report the absence")));
    parts.push(el("p", { className: "busy" }, "Days before the absence stay as they were. A changed limit below starts a new plan."));
  }
  parts.push(el("div", { className: "fields" },
    field("Extra pay budget for the week, $", "budget", 0, 1000000, 100, usd),
    field("Late nights per person", "max_late_nights", 0, 7, 1, String),
    field("Hours of rest between shifts", "min_rest", 0, 16, 1, String),
    field("A change after agreeing must save, people-hours", "change_worth", 0, 10000000, 1000, num)), wrong);
  box.replaceChildren(...parts);
}

function reasonText(r) {
  if (r.kind === "rest") return `Without it, ${r.why}`;
  if (r.kind === "kept") return "Stays as agreed. Going back would not make the week safer.";
  const g = r.opens[0];
  const cold = "The desk would hand over with nobody who saw both shifts.";
  if (!g) return `Without it: ${cold} ${num(r.people_hours)} people-hours.`;
  const more = r.opens.length - 1;
  return `Without it, ${gapText(g).replace(/: no /, " has no ")}${more ? ` (and ${plural(more, "shorter gap")})` : ""}. Saves ${num(r.people_hours)} people-hours.`;
}

function result() {
  const box = $("result");
  if (!st.plan) return box.replaceChildren();
  const p = st.plan;
  const parts = [];
  if (st.diff) {
    const d = st.diff;
    parts.push(el("h2", {}, "What your change did"),
      el("p", {}, `${d.label} People-hours at risk: ${num(d.riskWas)} before, ${num(p.result.at_risk)} now. Events fully covered: ${d.coveredWas} before, ${coveredIn(p.result)} now.`),
d.closed.length ? el("p", {}, el("b", {}, "Gaps that are gone: "), d.closed.join("; ") + ".") : null,
      d.opened.length ? el("p", {}, el("b", {}, "Gaps that are new: "), d.opened.join("; ") + ".") : null);
  }
  if (p.changes?.length) {
    parts.push(el("h2", {}, "Who to call"), el("ul", {}, p.changes.map((c) => {
      const as = (x) => (x ? SHIFT[person(c.person).city][x] : person(c.person).days.includes(c.day) ? "the usual shift" : "off");
      return el("li", {}, el("b", {}, `${c.person}, ${DAY[c.day]}: `), `${as(c.now)}, was ${as(c.was)}.`);
    })));
  }
  const list = el("div", {}, el("div", { className: "move head" }, ["Who", "New shift", "Extra pay", "Why"].map((x) => el("div", {}, x))));
  for (const r of p.reasons) {
    const isNew = p.changes?.some((c) => c.person === r.person && c.day === r.day);
    list.append(el("div", { className: "move" },
      el("div", {}, el("b", {}, DAY[r.day].slice(0, 3)), ` ${r.person}`, isNew ? el("span", { className: "tag" }, "new") : null),
      el("div", { className: "shift" }, shiftText(r)), el("div", { className: "cost" }, r.cost ? usd(r.cost) : "none"), el("div", { className: "why" }, reasonText(r))));
  }
  if (p.reasons.length) parts.push(el("h2", {}, "The moves, and why each one"), list);
  const open = p.result.gaps;
  parts.push(el("h3", {}, "What stays open"), open.length
    ? el("ul", {}, open.map((g) => el("li", {}, `${gapText(g)}. ${num(g.people_hours)} people-hours.`)))
    : el("p", {}, "Nothing. Each seat is filled all week."));
  if (p.result.cold_handovers.length) parts.push(el("p", {}, "The desk hands over without an overlap: " + p.result.cold_handovers.map((h) => `${DAY[h.day]} night at ${h.pt} Pacific`).join(", ") + "."));
  if (p.given_up.length) parts.push(el("h3", {}, "What the moves take away"), el("ul", {}, p.given_up.map((g) => el("li", {}, `${gapText(g)}. Filled today, empty with the plan. ${num(g.people_hours)} people-hours.`))));
  box.replaceChildren(...parts.filter(Boolean));
}

function table(heads, rows) {
  // on a phone each row becomes a small card and data-h names its values
  for (const r of rows) [...r.children].forEach((c, i) => c.setAttribute("data-h", heads[i]));
  return el("table", {}, el("tr", {}, heads.map((h) => el("th", {}, h))), rows);
}

function closers() {
  const box = $("closers");
  if (!st.plan && !(st.agreed && !st.hurt)) return box.replaceChildren();
  if (!shown0().gaps.length && !st.closers) return box.replaceChildren();
  const parts = [el("h2", {}, "What would close the rest?")];
  if (!st.closers) {
    parts.push(el("p", {}, "Plans the same week again with more money, one more late night, or one more person."),
      el("button", { className: "quiet", onclick: () => run("Planning the week several more times…", async () => { st.closers = (await call("closers", { scenario: st.s, moves: planNow(), adopted: st.agreed && st.s.absences.length ? st.agreed : null })).options; }, { stay: true }) }, "Compare the ways"));
  } else {
    const now = st.closers[0];
    const total = st.s.events.length;
    const name = (k) => k === "now" ? "The plan as it is" : k === "money" ? "More extra pay, no budget limit" : k === "nights" ? "One more late night per person"
      : `One more ${ROLE[k.split("-")[1]]} in ${k.split("-")[2]}, Tuesday to Saturday, evenings`;
    const pay = (o) => o.cost + (o.pay ?? 0);
    const better = st.closers.slice(1).filter((o) => now.at_risk - o.at_risk > 1 && o.pay !== null);
    const full = better.filter((o) => o.covered === total).sort((a, b) => pay(a) - pay(b))[0];
    const best = [...better].sort((a, b) => (now.at_risk - b.at_risk) / Math.max(1, pay(b) - pay(now)) - (now.at_risk - a.at_risk) / Math.max(1, pay(a) - pay(now)))[0];
    const useless = st.closers.slice(1).filter((o) => now.at_risk - o.at_risk <= 1).map((o) => name(o.key));
    const say = [];
    if (best) say.push(`Most risk removed per extra dollar: ${name(best.key).toLowerCase().replace("los angeles", "Los Angeles").replace("london", "London").replace("tuesday to saturday", "Tuesday to Saturday")}. ${num(now.at_risk - best.at_risk)} people-hours for ${usd(pay(best) - pay(now))} more a week.`);
    say.push(full ? `Cheapest way here to cover all ${total} events: ${usd(pay(full))} a week.` : "None of these alone covers every event.");
    if (useless.length) say.push(`Changes nothing: ${useless.join("; ")}.`);
    parts.push(el("p", {}, el("b", {}, say.join(" "))), table(["Way", "People-hours at risk", "Events covered", "Extra pay a week", "New salary a week"],
      st.closers.map((o) => el("tr", {}, el("td", {}, name(o.key), o.proven === false ? " (best found in the time allowed)" : ""), el("td", {}, num(o.at_risk)), el("td", {}, `${o.covered} of ${total}`), el("td", {}, usd(o.cost)), el("td", {}, o.pay === null ? "no rate in the roster" : o.pay ? usd(o.pay) : "none")))));
  }
  box.replaceChildren(...parts);
}

function replayView() {
  const box = $("replay");
  if ((!st.plan && !st.agreed) || !st.s.incidents.length) return box.replaceChildren();
  const parts = [el("h2", {}, "Last month's incidents against the plan")];
  if (!st.replay) {
    parts.push(el("p", {}, `Runs ${plural(st.s.incidents.length, "past incident")} through the roster and through the plan, at the same weekday and hour. The planner has never seen them.`),
      el("button", { className: "quiet", onclick: () => run("Replaying…", async () => { st.replay = await call("replay", { scenario: st.s, moves: planNow() }); }, { stay: true }) }, "Replay the incidents"));
  } else {
    const { before: b, after: a } = st.replay;
    const hours = (m) => (m === null ? "not in 2 days" : m === 0 ? "at once" : m < 90 ? `${m} min` : `${(m / 60).toFixed(1)} h`);
    const fixed = (r) => (r.fixed_pt ? `${r.fixed_day} ${r.fixed_pt}` : "not in 2 days");
    parts.push(el("div", { className: "compare" },
      el("div", {}, el("b", {}, `${b.in_time} of ${b.during}, now ${a.in_time}`), "event incidents fixed before the event ended"),
      el("div", {}, el("b", {}, `${num(b.idle / 60)} h, now ${num(a.idle / 60)} h`), "in which nobody could work on an open incident"),
      b.never + a.never ? el("div", {}, el("b", {}, `${b.never}, now ${a.never}`), "not fixed within 2 days") : null),
      table(["Incident", "When", "Nobody on it, roster", "Nobody on it, plan", "Fixed, roster (Pacific)", "Fixed, plan (Pacific)"],
        b.rows.map((r, i) => [r, a.rows[i]]).sort((x, y) => (y[0].idle ?? 1e6) - (y[1].idle ?? 1e6) - (x[0].idle ?? 1e6) + (x[1].idle ?? 1e6)).map(([r, q]) => el("tr", {},
          el("td", {}, r.title, r.event ? el("small", {}, ` (${r.event})`) : ""), el("td", {}, `${DAY[r.day].slice(0, 3)} ${r.time} ${r.city}`),
          el("td", {}, hours(r.idle)), el("td", {}, hours(q.idle)),
          el("td", { className: r.before_end === false ? "bad" : "" }, fixed(r)), el("td", { className: q.before_end === false ? "bad" : q.before_end ? "good" : "" }, fixed(q))))),
      el("p", { className: "busy" }, "Red: fixed only after the event ended. Work counts only while everyone the incident needs is there. A lead on call joins after 30 minutes."));
  }
  box.replaceChildren(...parts);
}

function noteText() {
  const r = shown0();
  const moves = planNow();
  const out = [`Event night cover, week of ${st.s.week}`, "",
    `${coveredIn(r)} of ${plural(r.events.length, "event")} fully covered (${coveredIn(st.base)} with the roster as it is). ${num(r.at_risk)} people-hours at risk, ${usd(r.cost)} extra pay.`, "", "Please arrange:"];
  for (const m of moves) out.push(`- ${DAY[m.day]}: ${m.person}, ${shiftText(m)}`);
  if (!moves.length) out.push("- no moves");
  const open = r.gaps.filter((g) => g.events.length);
  out.push("", open.length ? "Open risk I accept unless you see a way:" : "No gap is left during an event.");
  for (const g of open) out.push(`- ${gapText(g)}`);
  return out.join("\n");
}

function note() {
  const box = $("note");
  if (!st.plan && !(st.agreed && !st.hurt)) return box.replaceChildren();
  const text = el("textarea", { rows: 14, readOnly: true, value: noteText(), ariaLabel: "Note" });
  text.style.whiteSpace = "pre-wrap";
  const done = el("span", { className: "busy" });
  box.replaceChildren(el("h2", {}, "Note for the director of operations"), text, el("div", { className: "row" }, el("button", {
    className: "quiet",
    onclick: async () => {
      try { await navigator.clipboard.writeText(text.value); done.textContent = "Copied."; } catch { text.select(); done.textContent = "The note is selected. Copy it with your keyboard."; }
    },
  }, "Copy the note"), done));
}

function rules() {
  const s = st.s.settings;
  $("rules").replaceChildren(...[
    "An event needs one person on the service desk, one lead, and one network engineer in the same city, from two hours before doors to one hour after the end. Two events at once in one city need two network engineers.",
    `Outside events the desk needs one person at all hours, and two in Los Angeles office hours (weekdays 08:00 to 17:00).`,
    `People-hours at risk = people who depend on an empty seat x hours it is empty. The event crowd counts for its own seats. The desk also carries ${num(s.overnight_staff)} staff at night, ${num(s.office_staff_la)} in Los Angeles office hours and ${num(s.office_staff_london)} in London office hours. Half of the Los Angeles office staff depend on the second desk seat.`,
    "A desk handover with nobody on both sides counts as half an hour with an empty desk.",
    `Moved evening hours (18:00 to 08:00) cost ${s.evening_premium}% on top of the rate. An extra shift costs ${s.overtime_rate}% of the rate, at most one a week each. A night on call costs ${usd(s.call_fee)}. Only leads can cover from home on call. The rest rule does not count a night on call.`,
    "Late nights are moved shifts that start at 05:00 or end at midnight or later, and nights on call.",
    "The plan with the least risk wins. Among equally safe plans it takes a cheap one, not always the cheapest.",
    "After an absence, days that are over stay as agreed. London's shift on the first day of the absence counts as over.",
  ].map((x) => el("li", {}, x)));
}

function render() {
  if (!st) return;
  $("week").value = st.s.week;
  verdict(); chart(); decide(); result(); closers(); replayView(); note(); rules();
  for (const k of ["events", "people", "incidents"]) if (document.activeElement !== $("t-" + k) && !$("t-" + k).dataset.dirty) $("t-" + k).value = st.tables[k];
  document.querySelectorAll("button, #week").forEach((b) => (b.disabled = busy));
}

for (const k of ["events", "people", "incidents"]) $("t-" + k).oninput = (e) => { e.target.dataset.dirty = "1"; };
const clean = () => ["events", "people", "incidents"].forEach((k) => delete $("t-" + k).dataset.dirty);

$("reset").onclick = () => { clean(); $("own-error").hidden = true; run("Loading the sample…", () => fresh()); };
const monday = (v) => {
  const d = new Date(v + "T12:00Z");
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
};
const setWeek = (v) => run("Reading the clocks for that week…", () => change(`Week moved to ${v}.`, (s) => { s.week = v; }));
$("week").onchange = (e) => {
  const v = e.target.value;
  if (v >= "2000-01-03" && v <= "2099-12-31") setWeek(monday(v)); // a year that is still being typed is left alone
};
$("week").onblur = () => { if (st && !busy) $("week").value = st.s.week; };
$("clock").onclick = () => setWeek("2027-03-15");
$("use").onclick = () => run("Reading your tables…", async () => {
  const s = await call("read", { scenario: st.s, events: $("t-events").value, people: $("t-people").value, incidents: $("t-incidents").value });
  clean();
  await fresh(s);
}, { errorBox: "own-error" });

try { st = JSON.parse(localStorage.getItem(KEY)); if (!st?.s?.people || !st.tables) st = null; } catch { st = null; }
if (st) render();
else run("Loading the sample…", () => fresh());
