const KEY = "ai-request-decision-desk-1";
const TEAM = "AI enablement team", STEERING = "IT Steering Committee", GOVERNANCE = "AI Governance Committee";
const DEPARTMENTS = ["Clinical", "HR", "Legal", "Operations", "IT", "Data and Reporting", "Sales", "Growth", "RFPs", "Finance"];
const CALLS = {
  go: ["Start", "g", 0], forced: ["Forced in", "r", 0], scale: ["Roll out", "g", 1], stop_report: ["Stop and report", "r", 1],
  stop: ["Stop", "r", 1], kept: ["Kept", "r", 1], adjust: ["Fix first", "a", 1], measure: ["Keep timing", "n", 1],
  later: ["Later", "n", 2], change_first: ["Not in this form", "a", 3], ask: ["Ask first", "a", 3],
  no_saving: ["No", "r", 4], not_ai: ["No, use a rule", "r", 4], too_small: ["No, too small", "r", 4],
};
const GROUPS = ["Start this cycle, after the committees agree", "Pilots that are running", "Worth doing, no hours left",
  "Goes back to the department", "Say no, with the reason"];
const FACTS = [
  ["volume", "How many a month", 1], ["minutes_now", "Minutes for one today", 1], ["minutes_ai", "Minutes to get a draft", 1],
  ["minutes_check", "Minutes to check a draft", 1], ["redo_share", "Drafts to correct, in %", 100],
  ["minutes_redo", "Minutes per correction", 1], ["build_hours", "Team hours to build", 1], ["run_hours", "Team hours a month to run", 1],
  ["data", "Data it touches", [["none", "Nothing protected"], ["confidential", "Confidential"], ["phi", "Member health data (PHI)"]]],
  ["tool", "Tool", [["general", "General assistant"], ["approved", "Approved platform"]]],
  ["goes_outside", "Leaves the company", [[true, "Yes"], [false, "No"]]],
  ["fixed_rule", "A written rule is always right", [[true, "Yes"], [false, "No"]]],
  ["decides_alone", "Decides about a member alone", [[true, "Yes"], [false, "No"]]],
];
const PILOT_FACTS = [["volume", "How many a month"], ["bar_minutes", "Minutes it has to save"],
  ["support_hours", "Team hours it holds"], ["rollout_hours", "Team hours to roll out"]];
const WHOLE = new Set(["volume", "build_hours", "run_hours", "support_hours", "rollout_hours", "hours"]);
const SAMPLE_MAIL = `Subject: Acknowledgement letters for appeals

Hi, Operations here. We send about 45 acknowledgement letters a week to members who appeal a denied claim. Each one takes 25 minutes because we look up the case and write it by hand.
With the chat assistant a draft took 4 minutes when I tried it on Dana Whitlock's appeal (member ID HX4471902, DOB 03/14/1961).
Checking the draft against the case takes another 7 minutes. About 1 in 10 needed fixing. A person always signs the letter.
Other teams are ahead of us. Can we start on Monday?`;

let state, plan, selected = "", view = "item", notice = null, history = [], mail = { text: "", out: null }, who = STEERING;
let returnNote = "", logText = "", busy = false;
let pushed = !!window.history.state?.detail; // on a phone the detail is a step of its own, so Back leads to the list
const root = document.getElementById("app");

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter(k => k != null && k !== false && k !== ""));
  return el;
}
const n = x => String(Math.round(x * 10) / 10);
const count = (k, one, many) => `${k} ${k === 1 ? one : many || one + "s"}`;
const item = id => state.items.find(i => i.id === id);
const clone = x => JSON.parse(JSON.stringify(x));

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw Object.assign(new Error("The server did not answer. Your work is kept in this browser. Try again in a moment."), { offline: true }); }
  const d = await r.json().catch(() => null);
  if (!r.ok || !d) throw Object.assign(new Error(typeof d?.detail === "string" ? d.detail : "The server could not do that. Try again in a moment."), { offline: r.status >= 500 || r.status === 429 });
  return d;
}
async function act(work) {
  if (busy) return;
  busy = true;
  document.body.setAttribute("aria-busy", "true");
  try { await work(); } catch (e) { notice = { bad: true, lines: [e.message] }; }
  busy = false;
  document.body.removeAttribute("aria-busy");
  render();
}
function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private window: the page still works */ } }

function changes(before, after) {
  const out = [];
  for (const [id, r] of Object.entries(after.items)) {
    const old = before.items[id];
    if (old && old.call !== r.call) out.push(`${item(id).title}: ${CALLS[old.call][0]} → ${CALLS[r.call][0]}.`);
  }
  return out;
}
function accept(next, nextPlan, lead) {
  const before = plan;
  history.push(clone(state)); history = history.slice(-30);
  state = next; plan = nextPlan; save();
  if (!item(selected)) selected = order()[0]?.id || "";
  const moved = changes(before, plan);
  notice = { lines: [lead, ...(moved.length ? moved : [])].filter(Boolean) };
  if (!moved.length && !lead) notice = { lines: ["Saved. No call changed."] };
}
const update = (lead, edit) => act(async () => {
  const next = clone(state);
  edit(next);
  accept(next, await api("/api/plan", next), lead);
});
const step = (id, action, lead, note = "") => act(async () => {
  const out = await api("/api/step", { portfolio: state, id, action, who: action === "approve" || action === "return" ? who : TEAM, note });
  accept(out.portfolio, out.plan, lead);
  if (action === "return") returnNote = "";
});
function order() {
  return [...state.items].sort((a, b) => CALLS[plan.items[a.id].call][2] - CALLS[plan.items[b.id].call][2]);
}
function open(id) {
  if (!item(id)) { notice = { bad: true, lines: ["That request is closed or gone. Press Reset sample data to bring it back."] }; return render(); }
  selected = id; view = "item"; logText = ""; notice = null; render(); toDetail();
}
function toDetail() {
  if (wide()) return;
  if (!pushed) { window.history.pushState({ detail: true }, ""); pushed = true; }
  toList();
}
const toList = () => document.querySelector(".cols")?.scrollIntoView();
function leave() {
  if (pushed) return window.history.back();
  view = "list"; notice = null; render(); toList();
}
addEventListener("popstate", () => {
  pushed = !!window.history.state?.detail;
  if (pushed || wide() || !state || view === "list") return;
  view = "list"; notice = null; render(); toList();
});
function button(label, onclick, cls = "") { return h("button", { type: "button", class: cls, onclick }, label); }

function topPanel() {
  const calls = Object.values(plan.items).map(r => r.call);
  const c = (...k) => calls.filter(x => k.includes(x)).length;
  const parts = [[c("go", "forced"), "start"], [c("scale"), "roll out"], [c("stop", "stop_report"), "stop"],
    [c("no_saving", "not_ai", "too_small"), "say no to"], [c("change_first", "ask"), "send back"], [c("later"), "make wait"]]
    .filter(p => p[0]).map(([k, w]) => `${w} ${k}`);
  const holders = order().filter(i => plan.items[i.id].team_hours > 0);
  const total = Math.max(plan.hours, plan.used, 1), loud = plan.loudest;
  const names = ids => ids.map(id => item(id).title).join(" and ");
  return h("section", { class: "top" },
    h("p", { class: "sum" }, parts.length ? `The call for this cycle: ${parts.join(", ")}.` : "No requests are open."),
    h("div", { class: "bar", role: "group", "aria-label": "Who holds the team's hours" }, holders.map(i => {
      const r = plan.items[i.id];
      const text = `${r.team_hours} h  ${i.title}`;
      return h("button", { type: "button", title: text, "aria-label": text, style: `width:${100 * r.team_hours / total}%`,
        class: ["go", "scale"].includes(r.call) ? "" : ["kept", "forced"].includes(r.call) ? r.call : "held", onclick: () => open(i.id) }, text);
    })),
    h("p", { class: "small soft", style: "margin:6px 0 0" },
      `${plan.used} of ${plan.hours} team hours are taken: green is new work, grey is pilots that keep running. `,
      plan.free < 0 ? h("b", {}, `The team is ${-plan.free} hours over. Nothing else fits.`) : `${plan.free} are free.`,
      plan.freed ? ` Ending pilots gives back ${plan.freed}.` : ""),
    h("div", { class: "settings" },
      h("label", {}, "Team hours this cycle", h("input", { id: "hours", type: "number", min: 0, max: 2000, step: 1, value: state.hours,
        onchange: e => { const v = e.target.value; update(`Team hours are now ${v}.`, s => { s.hours = whole(v, "Team hours"); }); } })),
      h("label", {}, "The executive sponsor puts first", h("select", { id: "focus",
        onchange: e => { const v = e.target.value; update(v ? `Hours saved in ${v} now count one and a half times.` : "All departments count the same.", s => { s.focus = v; }); } },
      [["", "No department"], ...DEPARTMENTS.map(d => [d, d])].map(([v, t]) => h("option", { value: v, selected: v === state.focus }, t))))),
    h("div", { class: "versus" },
      h("div", {}, "This plan saves ", h("b", {}, `${n(plan.net_hours)} hours a month`), " after checking. ",
        loud.ids.length ? ["Giving the same hours to whoever asks most often (", names(loud.ids), ") would ",
          loud.net_hours < 0 ? ["cost ", h("b", {}, `${n(-loud.net_hours)} hours a month`)] : ["save ", h("b", {}, `${n(loud.net_hours)} hours a month`)],
          loud.exposes.length ? [" and start work the rules block: ", h("b", {}, names(loud.exposes))] : "", "."] : ""),
      plan.override_loses.length ? h("div", { style: "margin-top:5px" }, h("b", {}, "Price of going against the advice: "),
        `${names(plan.override_loses)} ${plan.override_loses.length === 1 ? "has" : "have"} to wait, and the plan saves ${n(Math.abs(plan.override_cost))} hours a month ${plan.override_cost < 0 ? "more" : "less"}.`) : ""));
}

function listPanel() {
  const all = order();
  const claimed = i => { const v = plan.items[i.id].verdict; return i.kind === "pilot" ? (v.claimed_minutes || 0) * i.volume / 60 : v.claimed_hours || 0; };
  const max = Math.max(1, ...all.map(claimed));
  const out = [];
  let g = -1;
  for (const i of all) {
    const r = plan.items[i.id], v = r.verdict, [label, tone, group] = CALLS[r.call];
    if (group !== g) {
      out.push(h("div", { class: "group" }, h("span", {}, GROUPS[group]), g === -1 ? h("span", { class: "small soft", style: "font-weight:400" }, "hours a month: claimed, really left") : ""));
      g = group;
    }
    const c = claimed(i), net = v.net_hours;
    out.push(h("button", { type: "button", class: `item${i.id === selected && view === "item" ? " on" : ""}`, onclick: () => open(i.id) },
      h("span", {}, h("b", {}, i.title), h("small", {}, i.department, i.chased ? ` · asked ${i.chased} ${i.chased === 1 ? "time" : "times"}` : "",
        r.team_hours ? ` · ${r.team_hours} team hours` : "", i.sent ? (r.can_start ? " · approved" : " · with the committees") : "")),
      h("span", { class: "amount" }, net == null ? h("span", { class: "figs" }, i.kind === "pilot" ? "nothing timed yet" : "facts are missing") : [
        h("span", { class: "claim", style: "display:block" }, h("i", { class: "c", style: `width:${100 * Math.max(c, 0) / max}%` }),
          h("i", { class: "n", style: `width:${100 * Math.max(net, 0) / max}%` })),
        h("span", { class: "figs" }, `${n(c)} claimed, ${n(net)} left`)]),
      h("span", {}, h("span", { class: `tag ${tone}` }, label))));
  }
  if (!all.length) out.push(h("p", { style: "padding:12px 16px" }, "Nothing is open. Add a request, or press Reset sample data."));
  return h("section", { class: "panel list" }, out);
}

function sumChart(now, draft, check, redo, left = now - draft - check - redo) {
  const used = draft + check + redo, max = Math.max(now, used, .1), w = x => `width:${100 * x / max}%`;
  return h("div", {}, h("h3", {}, "Where the minutes go, for one item"),
    h("div", { class: "stack" }, h("span", {}, "Today"), h("div", { class: "track" }, h("span", { class: "today", style: w(now) }, n(now))),
      h("span", {}, "With AI"), h("div", { class: "track" },
        [["d", draft], ["k", check], ["x", redo], ["l", now - used]].filter(x => x[1] > 0.04).map(([c, x]) => h("span", { class: c, style: w(x) }, n(x))))),
    h("div", { class: "key" }, [["d", "draft", draft], ["k", "checking", check], ["x", "corrections", redo]].map(([c, t, x]) => h("span", {}, h("i", { class: c }), `${t} ${n(x)}`)),
      h("span", {}, left >= 0 ? `left over ${n(left)}` : h("b", {}, `${n(-left)} longer than today`))));
}
const checks = steps => [h("h3", {}, "What the rules checked"), h("ul", { class: "checks" },
  steps.map(s => h("li", { class: s.ok == null ? "na" : s.ok ? "ok" : "no" }, s.text)))];

function whole(text, name) {
  if (String(text).trim() === "" || !Number.isInteger(Number(text)) || Number(text) < 0) throw new Error(`${name}: use a whole number, 0 or more.`);
  return Number(text);
}
function setFact(i, key, label, scale, text) {
  let v = null;
  if (text !== "") {
    v = Number(text);
    if (!Number.isFinite(v) || v < 0) { notice = { bad: true, lines: [`${label}: use a number, 0 or more.`] }; return render(); }
    if (WHOLE.has(key) && !Number.isInteger(v)) { notice = { bad: true, lines: [`${label}: use a whole number.`] }; return render(); }
    v /= scale;
  } else if (i.kind === "pilot") { notice = { bad: true, lines: [`${label}: this cannot be empty.`] }; return render(); }
  update(`${i.title}: ${label.toLowerCase()} is now ${text === "" ? "unknown" : text}.`, s => { s.items.find(x => x.id === i.id)[key] = v; });
}
function factForm(i) {
  return h("div", { class: "facts" }, FACTS.map(([key, label, kind]) => {
    const v = i[key], missing = v == null;
    const field = Array.isArray(kind)
      ? h("select", { id: `f-${key}`, onchange: e => { const o = kind[e.target.selectedIndex - (missing ? 1 : 0)]; if (o) update(`${i.title}: ${label.toLowerCase()} is now "${o[1]}".`, s => { s.items.find(x => x.id === i.id)[key] = o[0]; }); } },
        missing ? h("option", { value: "" }, "Not known") : "", kind.map(([val, t]) => h("option", { value: String(val), selected: val === v }, t)))
      : h("input", { id: `f-${key}`, type: "number", min: 0, step: "any", value: missing ? "" : +(v * kind).toFixed(2), onchange: e => setFact(i, key, label, kind, e.target.value) });
    return h("label", { class: missing ? "missing" : "" }, label, field);
  }));
}

function answerBox(i, r) {
  return [h("h3", {}, "Answer to the department"), h("div", { class: "answer" }, r.reply),
    h("div", { class: "row", style: "margin-top:8px" }, button("Copy the answer", async () => {
      try { await navigator.clipboard.writeText(r.reply); notice = { lines: ["The answer is copied."] }; }
      catch { notice = { bad: true, lines: ["The browser did not allow copying. Select the text instead."] }; }
      render();
    }),
    r.can_close ? button(r.can_close === "Retired" ? "End the pilot and record why" : "Record the no", () => step(i.id, "close", `${i.title}: ${r.can_close.toLowerCase()}, with the reason, in the decision record.`), "main") : "")];
}

function committeeBox(i, r) {
  const v = r.verdict;
  if (["ask", "change_first", "no_saving", "not_ai", "too_small", "later"].includes(r.call) && !i.sent) return "";
  return h("div", { class: "box" }, h("b", {}, "Committees"),
    h("p", { class: "small" }, `${v.committees.join(" and ")} ${v.committees.length > 1 ? "both have" : "has"} to agree. `,
      v.committees.length > 1 ? "Reason: it touches protected data, leaves the company or decides about a member." : "It stays inside and touches nothing protected."),
    i.sent ? h("p", {}, h("b", {}, r.status)) : "",
    h("div", { class: "row" }, r.can_send ? button("Send to the committees", () => step(i.id, "send", `${i.title} is with the committees. It keeps its hours.`), "main") : "",
      button("Start the pilot", () => step(i.id, "start", `${i.title} runs as a pilot. Time ${MIN} items before and with AI, then paste the log.`)),
      i.sent ? button("Download the committee paper", download) : ""),
    i.sent && r.waiting_for.length && !r.void ? h("div", { class: "row", style: "margin-top:10px" },
      h("label", {}, "Deciding as ", h("select", { id: "who", onchange: e => { who = e.target.value; render(); } },
        [TEAM, STEERING, GOVERNANCE].map(w => h("option", { value: w, selected: w === who }, w)))),
      button("Approve", () => step(i.id, "approve", `${who}: approved.`)),
      h("input", { id: "note", placeholder: "What has to change", "aria-label": "What has to change", maxlength: 400, value: returnNote, oninput: e => { returnNote = e.target.value; } }),
      button("Return it", () => step(i.id, "return", `${who}: returned.`, returnNote))) : "");
}
const MIN = 20;
const download = () => act(async () => {
  const { text } = await api("/api/packet", state);
  const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/markdown" })), download: "committee-paper.md" });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  notice = { lines: ["The paper lists each request sent, its route, its figures and the pilot measure."] };
});

function requestDetail(i, r) {
  const v = r.verdict, known = v.net_hours != null;
  return [
    h("p", { class: "why" }, r.why),
    i.problem ? h("p", { class: "soft small" }, "The problem: ", i.problem) : "",
    known ? [sumChart(i.minutes_now, i.minutes_ai, i.minutes_check, i.redo_share * i.minutes_redo),
      h("p", { class: "small" }, `${i.volume} a month × ${n(v.net_minutes)} minutes ÷ 60, less ${i.run_hours} hours of upkeep = `, h("b", {}, `${n(v.net_hours)} hours a month`),
        `. The department sees ${n(v.claimed_hours)}, because it counts the draft only.`),
      v.net_hours > 0 && v.payback_months <= 6 ? h("p", { class: "small" }, v.check_must_be != null ? `It stays worth it while checking one takes ${n(v.check_must_be)} minutes or less.` : "")
        : h("p", { class: "small" }, v.check_must_be != null ? `It would be worth it if checking one took ${n(v.check_must_be)} minutes or less.` : "Shorter checking alone would not make it worth it.")] : "",
    v.questions.length ? [h("h3", {}, "Ask the department and your team"), h("ul", {}, v.questions.map(q => h("li", {}, q.text)))] : checks(v.steps),
    h("h3", {}, "The facts. Change one and the call is worked out again"), factForm(i),
    committeeBox(i, r),
    ["ask", "change_first", "go"].includes(r.call) && !i.force ? "" : h("div", { class: "box" }, h("label", { class: "row" },
      h("input", { id: "force", type: "checkbox", style: "min-height:0;width:18px;height:18px", checked: i.force,
        onchange: e => { const on = e.target.checked; update(on ? `${i.title} is forced into this cycle.` : `${i.title} follows the advice again.`, s => { s.items.find(x => x.id === i.id).force = on; }); } }),
      "Put it in this cycle anyway"), h("div", { class: "small soft" }, "The page then shows what has to wait for it. The data rules still hold.")),
    answerBox(i, r)];
}

function pilotDetail(i, r) {
  const v = r.verdict;
  return [
    h("p", { class: "why" }, r.why),
    v.saving != null ? [sumChart(v.before, v.draft, v.check, v.redo, v.saving),
      h("p", { class: "small" }, `Average of ${v.n_before} items timed before and ${v.n_ai} with AI, rounded to one decimal. `,
        v.low != null ? `With this few items the real saving lies between ${n(v.low)} and ${n(v.high)} minutes (90% range). It has to save ${n(v.bar_minutes)}.` : ""),
      h("p", { class: "small" }, `Errors that got out: ${v.slips_before} of ${v.n_before} before, ${v.slips_ai} of ${v.n_ai} with AI.`)] : "",
    checks(v.steps),
    r.can_close === "Retired" || r.call === "kept" ? r.call !== "stop_report" ? h("div", { class: "box" }, h("label", { class: "row" },
      h("input", { id: "keep", type: "checkbox", style: "min-height:0;width:18px;height:18px", checked: i.keep,
        onchange: e => { const on = e.target.checked; update(on ? `${i.title} is kept for one more cycle.` : `${i.title} ends.`, s => { s.items.find(x => x.id === i.id).keep = on; }); } }),
      "Keep it one more cycle anyway"), h("div", { class: "small soft" }, `It would hold ${i.support_hours} team hours. The page shows what has to wait.`)) : "" : "",
    answerBox(i, r),
    h("h3", {}, "The pilot's terms"),
    h("div", { class: "facts" }, PILOT_FACTS.map(([key, label]) => h("label", {}, label, h("input", { id: `p-${key}`, type: "number", min: 0, step: "any", value: i[key], onchange: e => setFact(i, key, label, 1, e.target.value) })))),
    h("h3", {}, "The timing log"),
    i.log.length ? h("details", {}, h("summary", {}, `Show the ${i.log.length} timed items`), h("div", { class: "scroll" }, h("table", {},
      h("tr", {}, ["When", "Draft", "Check", "Corrections", "Error got out", "Protected data showed up"].map(t => h("th", {}, t))),
      i.log.map(x => h("tr", {}, h("td", {}, x.when === "before" ? "Before" : "With AI"), h("td", { class: "num" }, n(x.draft)), h("td", { class: "num" }, n(x.check)),
        h("td", { class: "num" }, n(x.redo)), h("td", {}, x.slipped ? "Yes" : "No"), h("td", {}, x.exposed ? "Yes" : "No")))))) : h("p", { class: "small" }, "No items timed yet."),
    h("details", { open: logText !== "" }, h("summary", {}, "Paste your own log"),
      h("p", { class: "small soft" }, "First line: when,draft,check,redo,slipped,exposed. Then one line an item, for example with_ai,12,9,0,no,no. Use before or with_ai in the first column. It replaces the log above."),
      h("textarea", { id: "log", rows: 6, "aria-label": "Timing log", value: logText, oninput: e => { logText = e.target.value; } }),
      h("div", { class: "row", style: "margin-top:8px" }, button("Use this log", () => act(async () => {
        const { rows } = await api("/api/log", { csv: logText });
        const next = clone(state);
        next.items.find(x => x.id === i.id).log = rows;
        accept(next, await api("/api/plan", next), `${i.title}: ${count(rows.length, "item")} read.`);
        logText = "";
      })), button("Put the current log in the box", () => {
        logText = ["when,draft,check,redo,slipped,exposed", ...i.log.map(x => [x.when, x.draft, x.check, x.redo, x.slipped ? "yes" : "no", x.exposed ? "yes" : "no"].join(","))].join("\n");
        render();
      })))];
}

function mailPanel() {
  const o = mail.out;
  const marked = o ? o.masked_text.split(/(\[(?:name|member number|date of birth|social security number|phone number|e-mail address)\])/).map((t, k) => k % 2 ? h("mark", {}, t) : t) : [];
  const show = f => {
    const def = FACTS.find(x => x[0] === f.field);
    return Array.isArray(def[2]) ? def[2].find(x => x[0] === f.value)?.[1] ?? "" : f.field === "redo_share" ? `${n(f.value * 100)}%` : String(f.value);
  };
  const found = o ? new Set(o.facts.map(f => f.field)) : new Set();
  return h("section", { class: "panel detail" }, button("Back to the list", leave, "back"),
    h("h2", {}, "Add a request from a mail"),
    h("p", { class: "soft" }, "Paste what the department wrote. The page takes out member details, reads the facts and shows the words each fact comes from. What the mail does not say becomes a question."),
    h("textarea", { id: "mail", rows: 9, maxlength: 8000, "aria-label": "The mail", placeholder: "Paste a mail here", value: mail.text, oninput: e => { mail.text = e.target.value; } }),
    h("div", { class: "row", style: "margin:9px 0" },
      button("Use the sample mail", () => { mail = { text: SAMPLE_MAIL, out: null }; render(); }),
      button("Read the mail", e => act(async () => { e.target.textContent = "Reading the mail…"; mail.out = null; mail.out = await api("/api/mail", { text: mail.text }); notice = null; }), "main")),
    o ? [h("p", {}, h("span", { class: `tag ${o.reader === "model" ? "g" : "n"}` }, o.reader === "model" ? "Language model" : "Fixed rules"), " ", o.label),
      o.masked.length ? h("div", { class: "notice bad" }, h("div", {}, h("b", {}, "This mail had personal details in it: "), `${o.masked.join(", ")}. They were taken out before anything read the mail. Report it as an incident if they went into the general assistant.`)) : "",
      h("p", { class: "small" }, "A name is found only next to a word such as member, patient or \"'s appeal\". Look for others before you pass the mail on."),
      h("details", {}, h("summary", {}, "Show the mail as it was read"), h("div", { class: "answer masked" }, marked)),
      h("h3", {}, o.facts.length ? "Facts, and the words they come from" : "The mail states no fact the page can use"),
      o.facts.length ? h("div", { class: "scroll" }, h("table", {}, o.facts.map(f => h("tr", {}, h("td", {}, FACTS.find(x => x[0] === f.field)[1]), h("td", {}, h("b", {}, show(f))), h("td", { class: "soft" }, `“${f.quote}”`))))) : "",
      o.dropped.length ? [h("h3", {}, "Left out of the model's answer"), h("ul", { class: "small" }, o.dropped.map(d => h("li", {}, d)))] : "",
      h("p", { class: "small", style: "margin-top:10px" }, `Still open: ${FACTS.filter(f => !found.has(f[0])).map(f => f[1].toLowerCase()).join(", ") || "nothing"}.`),
      h("div", { class: "facts" }, h("label", {}, "Name of the request", h("input", { id: "m-title", maxlength: 120, value: o.title, oninput: e => { o.title = e.target.value; } })),
        h("label", {}, "Department", h("select", { id: "m-dep", onchange: e => { o.department = e.target.value; } }, ["", ...DEPARTMENTS].map(d => h("option", { value: d, selected: d === o.department }, d || "Choose one"))))),
      h("div", { class: "row", style: "margin-top:11px" }, button("Add it to the list", addMail, "main"))] : "");
}
const addMail = () => {
  const o = mail.out;
  if (!o.title.trim() || !o.department) { notice = { bad: true, lines: ["Give the request a name and a department first."] }; return render(); }
  act(async () => {
    const next = clone(state), id = `r-${Date.now().toString(36)}`;
    next.items.push({ kind: "request", id, title: o.title.trim(), department: o.department, problem: o.problem || "", chased: 1, ...Object.fromEntries(o.facts.map(f => [f.field, f.value])) });
    const p = await api("/api/plan", next);
    selected = id; view = "item"; mail = { text: "", out: null };
    accept(next, p, `${o.title.trim()} is on the list. Fill in what is still open.`);
  }).then(() => { if (!wide() && view === "item") toList(); });
};

function recordPanel() {
  const rec = state.record;
  return h("section", { class: "panel record" }, h("h2", {}, "Decision record"),
    rec.length ? h("div", { class: "scroll" }, h("table", {}, h("tr", {}, ["Decision", "Request", "Department", "Reason", ""].map(t => h("th", {}, t))),
      rec.map(e => h("tr", {}, h("td", {}, h("span", { class: `tag ${e.decision === "Approved" ? "g" : "r"}` }, e.decision)), h("td", {}, e.title), h("td", {}, e.department), h("td", { style: "min-width:260px" }, e.reason),
        h("td", {}, e.decision === "Approved" ? "" : button("Open again", () => step(e.item.id, "reopen", `${e.title} is open again.`)))))))
      : h("p", { class: "soft", style: "margin:0" }, "Empty so far. Each request you approve, decline or retire is kept here with its reason."));
}

function render() {
  const focus = document.activeElement?.id, y = scrollY;
  const i = item(selected), r = i && plan.items[i.id];
  const guide = [["1. See why a pilot that looks fast should stop", () => open("rfp")], ["2. Fix the data problem in prior authorization", () => open("pa-summaries")],
    ["3. Read a mail with member data in it", () => { view = "mail"; notice = null; mail = { text: SAMPLE_MAIL, out: null }; render(); toDetail(); }], ["4. Take a request to the committees", () => open(Object.keys(plan.items).find(k => plan.items[k].call === "go") || "letters")]];
  root.replaceChildren(
    h("header", {}, h("div", {}, h("h1", {}, "AI requests: yes, no or stop"),
      h("p", {}, "For whoever leads AI enablement. Departments want more AI than one small team can build. This page works out who gets the hours, who gets a no and why, and which pilot should end. The time people spend checking the AI counts. The company and its figures are invented.")),
    h("div", { class: "row" }, button("Add a request from a mail", () => { view = "mail"; notice = null; render(); toDetail(); }, "main"),
      h("button", { type: "button", disabled: !history.length, onclick: undo }, "Undo"), button("Reset sample data", reset))),
    h("nav", { class: "guide", "aria-label": "Guided path" }, h("b", {}, "Try it:"), guide.map(([t, f]) => button(t, f, "link"))),
    topPanel(),
    h("div", { class: "live", "aria-live": "polite" }, notice ? h("div", { class: `notice${notice.bad ? " bad" : ""}` }, h("div", {}, notice.lines.map((l, k) => h("p", {}, k === 0 ? h("b", {}, l) : l))),
      h("button", { type: "button", class: "link", onclick: () => { notice = null; render(); } }, "Close")) : ""),
    h("div", { class: `cols${view === "list" ? "" : " open"}` }, listPanel(),
      view === "mail" ? mailPanel() : i ? h("section", { class: "panel detail" }, button("Back to the list", leave, "back"),
        h("div", { class: "row", style: "justify-content:space-between" }, h("h2", {}, i.title), h("span", { class: `tag ${CALLS[r.call][1]}` }, CALLS[r.call][0])),
        h("p", { class: "soft small" }, i.department, i.kind === "pilot" ? " · running pilot" : " · request"),
        i.kind === "pilot" ? pilotDetail(i, r) : requestDetail(i, r)) : h("section", { class: "panel detail" }, "Pick a request.")),
    recordPanel());
  if (focus) document.getElementById(focus)?.focus({ preventScroll: true });
  scrollTo(0, y);
}
const undo = () => act(async () => {
  const back = history[history.length - 1];
  if (!back) return;
  const p = await api("/api/plan", back), before = plan;
  history.pop(); state = back; plan = p; save();
  if (!item(selected)) selected = order()[0]?.id || "";
  notice = { lines: ["The last change is undone.", ...changes(before, plan)] };
});
const reset = () => act(async () => {
  const s = await api("/api/sample"), p = await api("/api/plan", s);
  state = s; plan = p; history = []; selected = "rfp"; view = wide() ? "item" : "list"; mail = { text: "", out: null }; logText = ""; returnNote = ""; who = STEERING; save();
  notice = { lines: ["The sample data is back as it was."] };
});
const wide = () => !matchMedia("(max-width:940px)").matches;

async function start() {
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start from the sample */ }
  try {
    if (kept) { try { plan = await api("/api/plan", kept); state = kept; } catch (e) { if (e.offline) throw e; kept = null; } }
    if (!kept) { state = await api("/api/sample"); plan = await api("/api/plan", state); }
    selected = item("rfp") ? "rfp" : order()[0]?.id || "";
    view = wide() ? "item" : "list";
    render();
  } catch (e) {
    root.replaceChildren(h("p", {}, e.message), button("Try again", start, "main"));
  }
}
start();
