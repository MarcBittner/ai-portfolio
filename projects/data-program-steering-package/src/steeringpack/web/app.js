const KEY = "steering-package-2";
const $ = (id) => document.getElementById(id);
const CAUSE = { client: "The client caused it", "new request": "Not in the contract", us: "Our own mistake" };
let sample = null, state = null, board = null, busy = false, refused = false;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in node && k !== "list" ? (node[k] = v) : node.setAttribute(k, v);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== ""));
  return node;
}
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const money = (n) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
const utc = (iso) => new Date(`${iso}T00:00:00Z`);
const day = (iso) => utc(iso).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).replace(",", "");
const weekday = (iso) => utc(iso).toLocaleDateString("en-GB", { weekday: "long", timeZone: "UTC" });
const upper = (s) => s[0].toUpperCase() + s.slice(1);

async function call(path, body) {
  let answer;
  try {
    answer = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(60000) } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(60000),
    });
  } catch { throw new Error("The server does not answer. Your answers are kept here, so try again in a moment."); }
  const data = await answer.json().catch(() => null);
  if (!answer.ok || !data) throw Object.assign(new Error(typeof data?.detail === "string" ? data.detail : "The server could not work this out. Try again."), { status: answer.status });
  return data;
}

function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* works without it */ } }
function restore() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    if (s?.program?.events && Array.isArray(s.weeks) && typeof s.text === "string") return s;
  } catch { /* start from the sample */ }
  return null;
}
const fresh = () => ({ program: structuredClone(sample.program), picks: null, prefer: "margin", weeks: [], text: sample.text });

/** The state changes only when the server could work it out, so an error never loses what was there. */
async function move(change, said = "") {
  if (busy || !state) return false;
  busy = true;
  const focus = document.activeElement?.id;
  document.querySelectorAll("button, input, select").forEach((n) => { n.disabled = true; });
  try {
    const next = structuredClone(state);
    await change(next);
    board = await call("api/board", { program: next.program, picks: next.picks, prefer: next.prefer });
    next.picks = board.mine.picks;
    state = next;
    save();
    $("error").hidden = true;
    $("said").textContent = said;
    return true;
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "nearest" });
    refused = e.status === 422;
    return false;
  } finally {
    busy = false;
    document.querySelectorAll("button, input, select").forEach((n) => { n.disabled = !board; });
    if (board) draw();
    if (focus) $(focus)?.focus({ preventScroll: true });
  }
}

const same = (a, b) => Object.keys(a).every((e) => a[e] === b[e]);

function figure(name, value, under, bad) {
  return el("div", { className: bad ? "bad" : "" }, el("dt", {}, name), el("dd", {}, value, el("small", {}, under)));
}

const spare = (x) => x.late ? "" : x.spare ? `, ${plural(x.spare, "working day")} to spare` : ", no day to spare";

function drawVerdict() {
  const m = board.mine, l = board.limits, n = m.broken.length;
  const isBest = same(m.picks, board.suggested.picks), isFirst = same(m.picks, board.first.picks);
  $("title").textContent = `What do you take to ${weekday(board.meeting)}'s steering committee?`;
  $("verdict").className = n ? "" : "ok";
  const free = isFirst && state.text === sample.text && Object.keys(m.asks).length === 0;
  $("big").textContent = n
    ? `${free ? "Say yes to everything for free, and" : "This package breaks"} ${plural(n, "limit")}${free ? (n === 1 ? " breaks" : " break") : ""}`
    : "This package keeps every limit";
  $("why").replaceChildren(...m.why.map((t) => el("li", {}, t)));
  $("todo").textContent = board.todo.join(" ");
  $("figures").replaceChildren(
    ...Object.entries(l.milestones).map(([id, x]) => figure(upper(x.name), day(m.milestones[id].date), `agreed ${day(x.due)}${spare(m.milestones[id])}`, m.milestones[id].late > 0)),
    figure("Our margin", `${m.margin.toFixed(1)}%`, `floor ${l.margin_floor}%, profit ${money(m.profit)}`, m.broken.includes("margin")),
    figure("Asked of the client", money(m.ask), `it can sign for ${money(l.client_reserve)}`, m.broken.includes("reserve")),
  );
  $("use").textContent = board.good ? (board.suggested.broken.length === 0 && isBest ? "This is the suggested package" : `Use the best of the ${board.good === 1 ? "one package" : `${board.good} packages`} that ${board.good === 1 ? "works" : "work"}`) : isBest ? "This is the closest package" : "Use the closest package";
  $("use").disabled = isBest;
  $("back").hidden = state.weeks.length === 0;
  $("ways").hidden = board.good > 0;
  $("way-list").replaceChildren(...board.way_out.map((w) => el("button", { onclick: () => takeWay(w) }, w.text)));
  $("ways-help").textContent = board.way_out.length ? "One of these changes alone would let a package through. Press one to try it."
    : "No single change to a date, the margin floor or the client's reserve is enough. Change more than one below, or the team.";
}

/** The whole program with this one answer changed. What breaks a limit is red. */
function effect(o) {
  const l = board.limits, parts = [];
  const part = (text, bad) => parts.push(el("span", { className: bad ? "breaks" : "" }, text));
  Object.entries(o.milestones).forEach(([id, m], n) => {
    if (n === 0 || m.late) part(`${l.milestones[id].name.replace(/^the /, "")} ${day(m.date)}${m.late ? `, ${plural(m.late, "day")} late` : ""}`, m.late);
  });
  part(`margin ${o.margin.toFixed(1)}%${o.broken.includes("margin") ? `, floor ${l.margin_floor}%` : ""}`, o.broken.includes("margin"));
  if (o.price) part(`price ${money(o.price)}`);
  if (o.broken.includes("reserve")) part(`client pays ${money(o.ask)} in all, can sign for ${money(l.client_reserve)}`, true);
  if (o.lost) part("the claim is gone, the notice is overdue", true);
  else if (o.charge !== "nothing" && !o.price) part("nothing to charge, other work fills the gap");
  if (o.gives_up) part(o.gives_up.replace(/\.$/, ""));
  return parts.flatMap((x, i) => i ? [" · ", x] : [x]);
}

function drawEvents() {
  $("events").replaceChildren(...board.events.map((e) => el("div", { className: "event", role: "radiogroup", "aria-label": e.name },
    el("h3", {}, e.name),
    el("p", {}, el("span", { className: "tag" }, CAUSE[e.cause]),
      e.notice ? el("span", { className: `tag${e.lapsed ? " late" : ""}` }, e.lapsed ? `Notice was due ${day(e.notice)}` : `Written notice by ${day(e.notice)}`) : "", e.detail),
    ...e.options.map((o) => {
      const on = board.mine.picks[e.id] === o.id;
      return el("label", { className: `option${on ? " on" : ""}` },
        el("input", { type: "radio", id: `o-${e.id}-${o.id}`, name: e.id, checked: on, onchange: () => move((s) => { s.picks[e.id] = o.id; }) }),
        el("span", { className: "what" }, o.name, board.suggested.picks[e.id] === o.id ? el("span", { className: "star" }, "suggested") : ""),
        el("span", { className: "effect" }, ...effect(o), o.broken.length ? "" : el("span", { className: "fits" }, " · keeps every limit")));
    }))));
}

function drawLimits() {
  const p = state.program, c = p.contract;
  const number = (id, name, value, min, max, step, set) => el("label", {}, name,
    el("input", { id, type: "number", value, min, max, step, onchange: (ev) => {
      if (ev.target.value === "" || !ev.target.checkValidity()) {
        $("error").textContent = `${name}: enter a number from ${min.toLocaleString("en-US")} to ${max.toLocaleString("en-US")}${step === 1 ? " without decimals" : ""}.`;
        $("error").hidden = false; ev.target.value = value; return;
      }
      const v = Number(ev.target.value);
      move((s) => set(s.program, v));
    } }));
  $("limits").replaceChildren(
    number("l-margin", "Margin floor in %", c.margin_floor, 0, 90, 0.1, (q, v) => { q.contract.margin_floor = v; }),
    number("l-reserve", "The client can sign for, in $", c.client_reserve, 0, 100000000, 100, (q, v) => { q.contract.client_reserve = v; }),
    ...Object.entries(p.milestones).map(([id, m]) => el("label", {}, `${upper(m.name)} is due`,
      el("input", { id: `l-${id}`, type: "date", value: m.due, required: true, onchange: (ev) => {
        const v = ev.target.value;
        if (v && v < "2000") return; // a year that is still being typed
        if (!v) { ev.target.value = m.due; return; }
        move((s) => { s.program.milestones[id].due = v; });
      } }))),
    ...Object.entries(p.roles).map(([id, r]) => number(`l-r-${id}`, `${r.name}: people`, r.people, 0, 40, 1, (q, v) => { q.roles[id].people = v; })),
    el("label", {}, "When several packages work, prefer",
      el("select", { id: "l-prefer", onchange: (ev) => { const v = ev.target.value; move((s) => { s.prefer = v; }); } },
        el("option", { value: "margin", selected: state.prefer === "margin" }, "the best profit for us"),
        el("option", { value: "client", selected: state.prefer === "client" }, "the smallest bill for the client"))));
}

function drawBars() {
  const last = Math.max(...board.bars.map((b) => b.end + 1), ...Object.values(board.due).map((d) => d + 2), 5);
  const weeks = Math.ceil(last / 5), all = weeks * 5;
  const monday = utc(board.today);
  const at = (n) => `${(100 * Math.max(0, n)) / all}%`;
  const limits = () => Object.values(board.due).filter((d) => d >= 0).map((d) => el("b", { style: `left:${at(d + 1)}` }));
  const every = Math.ceil(weeks / 8);
  const rows = [el("div", { className: "bar-row head" }, el("span", {}, "Red lines: the agreed dates"), el("div", { className: "track" },
    ...Array.from({ length: Math.ceil(weeks / every) }, (_, i) => {
      const d = new Date(monday); d.setUTCDate(d.getUTCDate() + i * every * 7);
      return el("span", { style: `left:${at(i * every * 5)}` }, day(d.toISOString().slice(0, 10)).replace(/^\w+ /, ""));
    })))];
  let layer = "";
  for (const b of board.bars) {
    if (b.layer !== layer) rows.push(el("div", { className: "layer" }, layer = b.layer));
    const track = el("div", { className: "track", style: `--weeks:${weeks}` });
    if (b.end >= 0) track.append(el("i", { className: b.new ? "new" : "", style: `left:${at(b.start)};width:${at(b.end - b.start + 1)}`, title: `${b.effort} person-days, ${b.role}` }));
    track.append(...limits());
    rows.push(el("div", { className: "bar-row" }, el("span", {}, b.end < 0 ? `${b.name} (finished)` : b.name), track));
  }
  $("bars").replaceChildren(...rows);
}

function draw() {
  drawVerdict(); drawEvents(); drawLimits(); drawBars();
  $("note").textContent = board.note;
}

function takeWay(w) {
  move((s) => {
    if (w.kind === "date") s.program.milestones[w.id].due = w.value;
    if (w.kind === "margin") s.program.contract.margin_floor = w.value;
    if (w.kind === "reserve") s.program.contract.client_reserve = w.value;
  }, `${w.text}: done. See below what is suggested now.`);
}

$("use").onclick = () => move((s) => { s.picks = { ...board.suggested.picks }; });
$("week").onclick = () => move(async (s) => {
  const before = { program: s.program, picks: s.picks };
  s.program = await call("api/week", s.program);
  s.weeks.push(before);
}).then((ok) => {
  if (!ok) return;
  const lost = board.events.filter((e) => e.lapsed && e.options.some((o) => o.charge !== "nothing"));
  $("said").textContent = `It is ${day(board.today)}. The team went on with what was not waiting, and the week cost ${money(state.program.contract.spent - state.weeks.at(-1).program.contract.spent)}.`
    + (lost.length ? ` The notice for "${lost[0].name}" is overdue, so that claim is gone.` : "");
});
$("back").onclick = () => move((s) => { Object.assign(s, s.weeks.pop()); }, "The week is taken back.");
$("reset").onclick = () => move((s) => { Object.assign(s, fresh()); }, "The sample is back.").then((ok) => { if (ok) { $("text").value = state.text; scrollTo({ top: 0 }); } });
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText(board.note); $("copy").textContent = "Copied"; } catch {
    getSelection().selectAllChildren($("note")); $("copy").textContent = "Selected, now copy it";
  }
  setTimeout(() => { $("copy").textContent = "Copy the note"; }, 2500);
};
$("read").onclick = () => {
  const text = $("text").value;
  move(async (s) => {
    s.program = await call("api/read", { text });
    s.picks = null; s.weeks = []; s.text = text;
  }, "Your program is read.").then((ok) => { if (ok) scrollTo({ top: 0, behavior: "smooth" }); });
};

(async () => {
  try {
    sample = await call("api/sample");
  } catch (e) { $("error").textContent = e.message; $("error").hidden = false; $("big").textContent = "Reload the page to try again."; return; }
  state = restore() ?? fresh();
  // Kept answers are given up only when the server says they do not fit, not when it fails to answer.
  if (!(await move(() => {})) && refused) { state = fresh(); await move(() => {}); }
  if (!board) $("big").textContent = "Reload the page to try again.";
  $("text").value = state.text;
})();
