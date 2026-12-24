const $ = (id) => document.getElementById(id);
const dayNames = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const say = (iso) => {
  const d = new Date(`${iso}T00:00:00Z`);
  return `${dayNames[d.getUTCDay()]} ${d.getUTCDate()} ${months[d.getUTCMonth()]}`;
};
const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const names = (list) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`);

/** el("p", {class: "x"}, "text", node): text is always set as text, never as HTML. */
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (value === true) node.setAttribute(key, "");
    else if (value !== false && value != null) node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c != null && c !== false));
  return node;
}

let desk;               // last answer of GET /api/desk
let chosen;             // id of the open request
let draft;              // that request as it would be with the day and hours in the form
let answer;             // { good, lines, override } shown above the form
let shown;              // ID number and reason, after an approver asked for them
let busy = false;
let again = false;      // a day or an hour was changed while an earlier check was under way

const who = () => Number($("who").value || localStorage.getItem("who") || 1);
const me = () => desk.people.find((p) => p.id === who());

async function call(method, path, body) {
  let response;
  try {
    response = await fetch(path, { method, signal: AbortSignal.timeout(20000), headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
  } catch {
    throw Object.assign(new Error("The desk did not answer. Check the connection and press the button again."), { kind: "offline" });
  }
  const data = await response.json().catch(() => ({ message: "The desk gave no readable answer. Press the button again." }));
  if (!response.ok) throw Object.assign(new Error(data.message), { kind: data.kind });
  return data;
}

async function load() {
  desk = await call("GET", "/api/desk");
  if (!desk.requests.some((r) => r.id === chosen)) {
    chosen = (desk.requests.find((r) => r.verdict === "costs") ?? desk.requests[0])?.id;
    draft = null;
  }
}

/** Runs one action at a time, then reads the desk again so the page never shows a stale list. */
async function act(work, onRefusal) {
  if (busy) return;
  busy = true;
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  try {
    await work();
  } catch (error) {
    onRefusal(error);
  }
  try {
    await load();
    await recheck();
  } catch (error) {
    answer = { lines: [error.message] };
    if (!desk) { busy = false; $("reset").disabled = false; noDesk(error); return; }
  }
  busy = false;
  draw();
  if (again) { again = false; refresh(); }
}

/** Reads and checks again without changing anything. A second call during the first is run after it. */
function refresh() {
  if (busy) again = true;
  else act(async () => {}, () => {});
}

const complete = (r) => Boolean(r.day && r.starts && r.ends);

/** Checks the day and hours in the form against the desk as it is now. Nothing is saved. */
async function recheck() {
  const current = desk.requests.find((r) => r.id === chosen);
  if (!current) return;
  if (current.status !== "Open" || !draft || draft.id !== chosen) { draft = current; return; }
  if (draft.day === current.day && draft.starts === current.starts && draft.ends === current.ends) { draft = current; return; }
  if (!complete(draft)) return;
  const asked = draft;
  const checked = await call("POST", `/api/requests/${chosen}/check`, { day: draft.day, starts: draft.starts, ends: draft.ends });
  if (draft === asked) draft = checked;
}

function open(id, scroll) {
  chosen = id; draft = null; answer = null; shown = null;
  refresh();
  if (scroll) toDecision();
}

/** On a phone the decision is below the list. */
function toDecision() {
  if (matchMedia("(max-width: 820px)").matches) setTimeout(() => $("decision").scrollIntoView({ behavior: "smooth" }), 250);
}

const tags = {
  ready: () => "Ready to approve",
  costs: (r) => `Takes the last day of ${names(r.losers)}`,
  change: (r) => (r.suggested === r.day ? "Hours too short" : `Move to ${say(r.suggested)}`),
  short: () => "Seats are short",
  noday: () => "No day left",
  never: () => "Cannot be made up",
  decided: (r) => (r.status === "Approved" ? `Approved, ${say(r.day)}` : "Returned"),
};

function drawHeadline() {
  const lost = desk.noDay;
  const short = desk.seatsShort;
  const costly = desk.requests.find((r) => r.verdict === "costs");
  const first = desk.requests.find((r) => r.verdict === "noday");
  const problems = [
    lost.length > 0 && `${names(lost)} ${lost.length === 1 ? "has" : "have"} no day left.`,
    short.length > 0 && `${count(short.length, "seat")} too few: if the earliest deadlines go first, ${names(short)} would miss out.`,
  ].filter(Boolean);
  const title = desk.open === 0 ? "Every request is decided."
    : `${count(desk.open, "request")} to make up a missed drill. ${problems.join(" ") || "Everyone who may make up a drill still has a day."}`;
  $("headline").replaceChildren(
    el("p", { class: "status" }, title),
    el("p", {}, `Today is ${say(desk.today)} ${desk.today.slice(0, 4)}. The fiscal year closes in ${desk.daysLeft} days, on ${say(desk.yearEnd)}. A drill period not made up in time is lost pay and a lost retirement point.`),
    el("div", { class: "row" },
      costly && el("button", { onclick: () => { chosen = costly.id; draft = costly; shown = null; approve(); } }, `Try to approve ${costly.member}`),
      first && el("button", { class: "quiet", onclick: () => open(first.id, true) }, "Show who has no day left")));
}

function drawList() {
  $("list").replaceChildren(...desk.requests.map((r) =>
    el("button", { class: "item", "aria-current": String(r.id === chosen), onclick: () => open(r.id, true) },
      el("b", {}, r.member),
      el("small", {}, `Missed ${say(r.missed)}, ${count(r.periods, "period")}. Wants ${say(r.day)}.`),
      el("span", { class: `tag ${r.verdict}` }, tags[r.verdict](r)))));
}

function advice(r) {
  if (r.verdict === "ready") return `Every rule passes on ${say(r.day)}, and nobody else loses a day.`;
  if (r.verdict === "costs") return `Every rule passes on ${say(r.day)}. But the seat is the last chance for ${names(r.losers)}.${r.suggested ? ` ${say(r.suggested)} passes too and takes nobody's last day.` : " No other day avoids this."}`;
  if (r.verdict === "change") return r.suggested === r.day ? (r.suggestedEnd ? `The day works, the hours do not. Ask for ${r.starts} to ${r.suggestedEnd}.` : `The day works, but the hours do not fit after ${r.starts}. Ask for an earlier start.`) : `${say(r.day)} fails a rule. The nearest day that passes and takes nobody's last seat is ${say(r.suggested)}.`;
  if (r.verdict === "short") return `${say(r.day)} fails a rule. ${say(r.suggested)} passes, but the seat is the last chance for ${names(r.losers)}. Add a seat or another make-up day.`;
  if (r.verdict === "noday") return `The last possible day is ${say(r.lastDay)}, and no make-up day before it works.${r.addDay ? ` A supervisor on ${say(r.addDay)} would fix it.` : " No weekend day would fix it either."}`;
  if (r.verdict === "never") return r.checks.find((c) => c.rule === "excused").passed ? `The last possible day was ${say(r.lastDay)}. Return the request to the member.` : "An unexcused absence cannot be made up. Return the request to the member.";
  return `${r.decidedBy} ${r.status === "Approved" ? `approved this for ${say(r.day)}, ${r.starts} to ${r.ends}` : "returned this"}.${r.note ? ` Reason given: ${r.note}` : ""}`;
}

const body = () => ({ version: draft.version, day: draft.day || null, starts: draft.starts || null, ends: draft.ends || null });
const refuse = (error) => { answer = { lines: [error.message, error.kind === "stale" ? "The page now shows the newest state." : null], override: error.kind === "costs" || error.kind === "note" }; };

function approve(extra = {}) {
  const { member, day } = draft;
  act(async () => {
    await call("POST", `/api/requests/${chosen}/approve`, { as: who(), ...body(), ...extra });
    answer = { good: true, lines: [`Saved. ${member} works the make-up on ${say(day)}.`] };
    draft = null;
  }, refuse);
  toDecision();
}

/** Nobody approves their own request, so the test needs two others. */
const approversFor = (r) => desk.people.filter((p) => p.role === "Approver" && p.id !== r.memberId).slice(0, 2);

/** Two real requests in flight at once, both holding the version this page read. The database decides which is first. */
function approveTwice() {
  const [first, second] = approversFor(draft);
  act(async () => {
    const sent = body();
    const results = await Promise.allSettled([first, second].map((p) => call("POST", `/api/requests/${chosen}/approve`, { as: p.id, ...sent })));
    const saved = results.filter((r) => r.status === "fulfilled").length;
    answer = {
      good: saved === 1,
      lines: [`Two approvals were sent in the same moment. ${saved} saved, ${2 - saved} turned away.`,
        ...results.map((r, i) => `${[first, second][i].name}: ${r.status === "fulfilled" ? "saved." : r.reason.message}`)],
    };
    if (saved) draft = null;
  }, refuse);
}

function use(day, ends) {
  answer = null;
  draft = { ...draft, day, ends: ends ?? draft.ends };
  refresh();
}

function drawDecision() {
  const box = $("decision");
  const r = draft;
  if (!r) { box.replaceChildren(el("p", {}, "No request on the desk. Paste one below or reset the sample data.")); return; }
  const isOpen = r.status === "Open";
  const edit = (key) => (event) => { draft = { ...draft, [key]: event.target.value }; answer = null; refresh(); };
  const ok = complete(r);
  const noteField = (label) => el("label", { class: "wide" }, label, el("input", { id: "note", maxlength: 300 }));

  if (!$("top")) box.replaceChildren(el("div", { id: "top" }), el("div", { id: "hours", class: "row" }), el("div", { id: "rest" }));
  const fill = (id, parts) => $(id).replaceChildren(...parts.filter(Boolean));
  fill("top", [
    el("h3", {}, r.member),
    el("p", { class: "advice" }, ...(ok ? [el("span", { class: r.verdict }, `${tags[r.verdict](r)}. `), advice(r)] : ["Fill in the day and both times to check this request."])),
    answer && el("div", { class: `answer ${answer.good ? "good" : "bad"}`, role: "status" },
      ...answer.lines.filter(Boolean).map((l) => el("p", {}, l)),
      answer.override && isOpen && el("div", { class: "row" }, noteField("Why this member goes first"),
        el("button", { class: "quiet", onclick: () => approve({ acceptLoss: true, note: $("note").value }) }, "Approve anyway"))),
    isOpen && ok && ["noday", "short"].includes(r.verdict) && r.addDay && el("form", { class: "row", onsubmit: (e) => {
      e.preventDefault();
      const supervisor = new FormData(e.target).get("supervisor");
      const day = r.addDay;
      act(async () => {
        await call("PUT", `/api/days/${day}`, { as: who(), seats: 1, supervisor });
        answer = { good: true, lines: [`${say(day)} is now a make-up day with 1 seat.`] };
        draft = { ...draft, day };
      }, refuse);
    } }, el("label", {}, "Supervisor", el("input", { name: "supervisor", value: "MSgt. Iyer", maxlength: 60, required: true })), el("button", {}, `Add ${say(r.addDay)} as a make-up day`)),
  ]);
  drawHours(r, isOpen, edit);
  fill("rest", [
    el("ul", { class: "checks" }, ...(isOpen && ok ? r.checks : []).map((c) =>
      el("li", { class: c.passed ? "" : "no" }, el("span", { class: "mark", "aria-label": c.passed ? "passes" : "fails" }, c.passed ? "✓" : "✗"), el("span", {}, c.asks), el("span", {}, c.fact)))),
    isOpen && ok && el("div", { class: "row" },
      r.suggested && (r.suggested !== r.day || r.suggestedEnd) && el("button", { onclick: () => use(r.suggested, r.suggestedEnd) }, r.suggested === r.day ? `Set the hours to ${r.starts} to ${r.suggestedEnd}` : `Use ${say(r.suggested)} instead`),
      el("button", { class: r.verdict === "ready" ? "" : "quiet", onclick: () => approve() }, `Approve for ${say(r.day)}`),
      approversFor(r).length === 2 && r.verdict === "ready" && el("button", { class: "quiet", onclick: approveTwice }, "Test: two approvers press Approve at once")),
    isOpen && el("form", { class: "row", onsubmit: (e) => {
      e.preventDefault();
      const note = new FormData(e.target).get("note");
      act(async () => {
        await call("POST", `/api/requests/${chosen}/return`, { as: who(), version: r.version, note });
        answer = { good: true, lines: [`Returned. ${r.member} can send a new request.`] };
      }, (error) => { refuse(error); answer.override = false; });
    } }, el("label", { class: "wide" }, "What the member has to change", el("input", { name: "note", maxlength: 300 })), el("button", { class: "quiet" }, "Return to member")),
    !isOpen && el("div", { class: "row" }, el("button", { class: "quiet", onclick: () => act(async () => {
      await call("POST", `/api/requests/${chosen}/reopen`, { as: who(), version: r.version });
      answer = { good: true, lines: ["Open again."] };
    }, refuse) }, "Reopen this request")),
    shown
      ? el("p", {}, `ID number ${shown.idNumber}. Reason for the absence: ${shown.reason}. This look was logged.`)
      : el("div", { class: "row" }, el("button", { class: "quiet", onclick: () => act(async () => {
        shown = await call("POST", `/api/requests/${chosen}/reveal`, { as: who() });
      }, refuse) }, "Show ID number and reason")),
  ]);
}

/** The three fields stay on the page while the rest is redrawn, so typing a date is not cut off after the month. */
function drawHours(r, isOpen, edit) {
  const row = $("hours");
  row.hidden = !isOpen;
  if (row.dataset.id !== String(r.id)) {
    row.dataset.id = r.id;
    row.replaceChildren(...[["Day", "date", "day"], ["From", "time", "starts"], ["To", "time", "ends"]].map(([text, type, key]) =>
      el("label", {}, text, el("input", { type, name: key, onchange: edit(key) }))));
  }
  for (const input of row.querySelectorAll("input")) if (input !== document.activeElement && input.value !== r[input.name]) input.value = r[input.name];
}

function drawDays() {
  const seat = (d, by) => act(async () => {
    $("daysAnswer").hidden = true;
    await call("PUT", `/api/days/${d.day}`, { as: who(), seats: d.seats + by });
  }, daysRefuse);
  $("days").replaceChildren(
    el("thead", {}, el("tr", {}, ...["Day", "Seats", "Free"].map((t) => el("th", { scope: "col" }, t)))),
    el("tbody", {}, ...desk.days.map((d) => el("tr", {},
      el("td", {}, say(d.day), el("small", {}, `${d.supervisor} supervises. Approved: ${names(d.taken) || "nobody yet"}.`)),
      el("td", { class: "nowrap" },
        el("button", { class: "quiet", "aria-label": `One seat less on ${say(d.day)}`, onclick: () => seat(d, -1) }, "−"), ` ${d.seats} `,
        el("button", { class: "quiet", "aria-label": `One seat more on ${say(d.day)}`, onclick: () => seat(d, 1) }, "+")),
      el("td", {}, String(d.seats - d.taken.length))))));
  const form = $("rules");
  if (!form.contains(document.activeElement)) {
    form.windowDays.value = desk.rules.windowDays;
    form.hoursPerPeriod.value = desk.rules.hoursPerPeriod;
  }
}

const tell = (id, text, good) => { const p = $(id); p.textContent = text; p.className = `answer ${good ? "good" : "bad"}`; p.hidden = false; };
const daysRefuse = (error) => tell("daysAnswer", error.message, false);

function draw() {
  $("who").replaceChildren(...desk.people.map((p) => el("option", { value: p.id, selected: p.id === who() }, `${p.name} (${p.role.toLowerCase()})`)));
  drawHeadline(); drawList(); drawDecision(); drawDays();
  $("log").replaceChildren(el("tbody", {}, ...(desk.audit.length ? desk.audit.map((a) =>
    el("tr", {}, el("td", { class: "nowrap" }, a.at.slice(11, 16)), el("td", { class: "nowrap" }, a.who), el("td", {}, a.what)))
    : [el("tr", {}, el("td", {}, "Nothing yet."))])));
  $("foot").textContent = `The rules are examples: check yours against your regulation. Names in "Working as" are a picker, not a sign-in. Database: ${desk.store}.`;
  document.querySelectorAll("button").forEach((b) => { b.disabled = false; });
}

$("who").addEventListener("change", () => { localStorage.setItem("who", $("who").value); shown = null; answer = null; draw(); });
$("reset").addEventListener("click", () => act(async () => {
  await call("POST", "/api/reset");
  chosen = undefined; draft = null; answer = null; shown = null;
  for (const id of ["daysAnswer", "pasteAnswer"]) $(id).hidden = true;
}, refuse));
$("addDay").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  act(async () => {
    await call("PUT", `/api/days/${f.day}`, { as: who(), seats: Number(f.seats), supervisor: f.supervisor });
    e.target.reset();
    tell("daysAnswer", `${say(f.day)} is saved with ${count(Number(f.seats), "seat")}.`, true);
  }, daysRefuse);
});
$("rules").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  act(async () => {
    await call("PUT", "/api/rules", { as: who(), windowDays: Number(f.get("windowDays")), hoursPerPeriod: Number(f.get("hoursPerPeriod")) });
    tell("daysAnswer", "Unit rules saved. Every request was checked again.", true);
  }, daysRefuse);
});
$("paste").addEventListener("submit", (e) => {
  e.preventDefault();
  act(async () => {
    const { added } = await call("POST", "/api/import", { as: who(), text: new FormData(e.target).get("text") });
    tell("pasteAnswer", `Added ${count(added, "request")} to the list above.`, true);
  }, (error) => tell("pasteAnswer", error.message, false));
});
document.addEventListener("visibilitychange", () => { if (!document.hidden && desk && !document.activeElement?.matches("input, textarea")) refresh(); });

load().then(recheck).then(() => { draw(); }).catch(noDesk);

function noDesk(error) {
  $("headline").replaceChildren(el("p", { class: "status" }, "The desk could not be read."), el("p", {}, error.message), el("button", { onclick: () => location.reload() }, "Try again"));
}
