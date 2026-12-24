import "./widget.js";
import { findBreaks } from "./check.js";
import { parseCsv, toCsv } from "./csv.js";
import { changedCells, describeEntry, replay } from "./draft.js";
import { options } from "./merge.js";
import { MONTHS, count, makePlan, money, nodeAt, plural, sum } from "./plan.js";
import { problem, situation } from "./situation.js";
import { act, publish, publishLocally, readPlan } from "./server.js";

/** @typedef {import("./plan.js").Plan} Plan @typedef {import("./check.js").Break} Break */

/** @template {HTMLElement} T @param {string} id @returns {T} */
const get = (id) => /** @type {T} */ (document.getElementById(id));
const grid = /** @type {import("./widget.js").SpendPlanGrid} */ (get("grid"));
const publishButton = /** @type {HTMLButtonElement} */ (get("publish"));
const otherButton = /** @type {HTMLButtonElement} */ (get("other"));
const dialog = /** @type {HTMLDialogElement} */ (get("import"));

const query = new URLSearchParams(location.search);
const linked = query.get("plan") ?? "";
const planId = /^[A-Za-z0-9-]{8,40}$/.test(linked) ? linked : newId();
const analyst = query.get("as") === "second" ? "Second analyst" : "Budget analyst";
query.set("plan", planId);
history.replaceState(null, "", `?${query}`);
const SAVED = `draft:${planId}:${analyst}`;

let draftId = newId();
let busy = false;
/** A publish was sent and no answer came back. Until it is known, the draft must not change. */
let unknown = false;
let own = false;
/** @type {Plan | null} the newer version a draft has to be brought onto */
let latest = null;

/** crypto.randomUUID needs https; this does not. */
function newId() {
  return Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** @param {string} tag @param {string} text @param {string} [className] */
function el(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

/** @param {string} text @param {boolean} [bad] */
function say(text, bad = false) {
  get("status").textContent = text;
  get("status").className = bad ? "bad" : "";
}

/** @param {string | null} text @param {() => void} [again] */
function warn(text, again) {
  const box = get("alert");
  box.hidden = !text;
  box.replaceChildren();
  if (!text) return;
  box.append(el("p", text));
  if (again) {
    const button = el("button", "Try again");
    button.onclick = again;
    box.append(button);
  }
}

/** @param {Break[]} breaks @param {Plan} plan */
function describeBreaks(breaks, plan) {
  const parts = [];
  const held = breaks.flatMap((b) => (b.kind === "held" ? [b] : []));
  if (held.length) {
    const where = held.length === 1 ? ` (${plan.lines[held[0].line].slice(1).join(", ")}, ${MONTHS[held[0].month]})` : "";
    parts.push(`${plural(held.length, "cell")}${where} ${money(held.reduce((t, b) => t + b.amount, 0))} below obligated or committed money`);
  }
  const closed = breaks.filter((b) => b.kind === "closed").length;
  if (closed) parts.push(`${plural(closed, "cell")} changed in closed months`);
  for (const b of breaks) if (b.kind === "allotment") parts.push(`${b.office} ${money(b.amount)} over its allotment through Q${b.quarter + 1}`);
  return `${parts.slice(0, 3).join("; ")}${parts.length > 3 ? `; and ${parts.length - 3} more` : ""}`;
}

function save() {
  const { plan, entries } = grid;
  if (!plan) return;
  try {
    if (!entries.length && !own) sessionStorage.removeItem(SAVED);
    else sessionStorage.setItem(SAVED, JSON.stringify({ plan: grid.planJson, entries, draftId, unknown, own }));
  } catch {
    // Storage is full or switched off. The draft then lasts until the tab is closed or reloaded.
  }
}

function draw() {
  const { plan, entries } = grid;
  const { values, outcomes } = grid.draft;
  get("second").hidden = own;
  grid.readOnly = busy || unknown || !!latest;
  otherButton.disabled = busy || unknown || !!latest || !plan;
  if (!plan) {
    publishButton.disabled = true;
    return;
  }
  const over = problem(plan, plan.values);
  get("version").textContent = `FY${plan.fiscalYear}, ${plan.closed ? `closed through ${MONTHS[plan.closed - 1]}` : "no month closed"}, version ${plan.revision}. You are the ${own ? "only editor" : analyst.toLowerCase()}.`;
  get("situation").textContent = situation(plan, values);
  get("jump").hidden = !entries.length || !!latest;

  get("entries").replaceChildren(...entries.map((entry, i) => {
    const outcome = outcomes[i];
    const item = el("li", describeEntry(entry), outcome.ok ? "" : "bad");
    item.append(el("small", !outcome.ok
      ? outcome.code === "nothing-open" ? "Skipped: every month is closed or locked." : `Skipped: ${money(outcome.reachable)} is the ${outcome.code === "floor" ? "lowest" : "highest"} total that fits. Remove it, or enter that total.`
      : "note" in outcome ? outcome.note : `${plural(outcome.changed, "cell")} changed`));
    const remove = /** @type {HTMLButtonElement} */ (el("button", "Remove", "link"));
    remove.setAttribute("aria-label", `Remove ${describeEntry(entry)}`);
    remove.disabled = grid.readOnly;
    remove.onclick = () => (grid.entriesJson = JSON.stringify(entries.filter((e) => e !== entry)));
    item.append(remove);
    return item;
  }));

  const changes = changedCells(plan, values).length;
  const skipped = outcomes.some((o) => !o.ok);
  const breaks = findBreaks(plan, values);
  publishButton.disabled = busy || !!latest || !changes || skipped;
  publishButton.textContent = unknown ? "Try publishing again" : "Publish";
  get("next").textContent = latest ? `Choose above how to bring the draft onto version ${latest.revision}.`
    : unknown ? "No answer came back. The draft is kept as it was sent, and sending it again cannot publish it twice."
    : skipped ? "An entry no longer fits. Remove it or replace it before you publish."
    : breaks.length ? `The server would refuse this: ${describeBreaks(breaks, plan)}.`
    : changes ? `${plural(changes, "cell")} ready to publish.${own || plan.revision > 1 ? "" : " To see a version conflict, let the contracts analyst publish first."}`
    : over ? `${over.quarter === 3 ? `Enter a cut of ${money(over.amount)} on` : "Enter the same total again on"} ${over.office}, full year. Compare the two ways to spread it, then press Apply entry.`
    : "Nothing changed yet.";

  get("history").replaceChildren(...plan.history.toReversed().map((h) => {
    const item = el("li", `Version ${h.revision}, ${h.analyst}`);
    item.append(el("small", h.note + (h.cells ? ` (${plural(h.cells, "cell")})` : "")));
    return item;
  }));
  drawConflict();
}

function drawConflict() {
  const box = get("conflict");
  const { plan, entries } = grid;
  box.hidden = !latest;
  if (!latest || !plan) return;
  const newer = latest;
  const list = options(plan, newer, entries);
  const [again] = list;
  const restarted = newer.epoch !== plan.epoch;
  const news = newer.history.filter((h) => h.revision > plan.revision);
  const moved = changedCells(plan, newer.values);
  const heading = el("h2", restarted ? "The plan went back to version 1 while you were working" : `Version ${newer.revision} was published while you were working`);
  heading.id = "conflict-title";
  const facts = restarted
    ? "The server restarted or the sample was reset. Your draft is still here."
    : `${news.map((h) => `${h.analyst}: ${h.note}.`).join(" ")} ${plural(moved.length, "cell")} changed there, ${count(again.contested)} of them also in your draft. Nothing of yours has been published.`;

  const table = document.createElement("table");
  table.innerHTML = `<thead><tr><th scope="col">What you can do</th><th scope="col">Result on version ${newer.revision}</th><th></th></tr></thead>`;
  const body = table.createTBody();
  const names = {
    replay: ["Replay my entries", `Spread what you typed again, on version ${newer.revision}.`],
    merge: ["Merge cell by cell", "Keep my cells, and theirs where both changed."],
    mine: ["Keep all my cells", "Write my amounts over theirs."],
  };
  for (const o of list) {
    const row = body.insertRow();
    const name = el("td", "");
    name.append(el("strong", names[o.key][0]), document.createElement("br"), names[o.key][1]);
    const problems = [];
    if (o.breaks.length) problems.push(`The server would refuse it: ${describeBreaks(o.breaks, newer)}.`);
    else if (o.refused) problems.push(`${plural(o.refused, "entry", "entries")} no longer fits. The rest is applied.`);
    if (o.key !== "replay" && o.lost) problems.push(`The total misses what you asked for by ${money(Math.abs(o.lost))}.`);
    const worst = o.open.filter((x) => !again.open.some((a) => a.office === x.office)).at(-1);
    if (worst && !o.breaks.some((b) => b.kind === "allotment")) problems.push(`${worst.office} stays ${money(worst.amount)} over its allotment.`);
    const result = el("td", problems.join(" ") || (o.open.length ? "Your entries fit. An office stays over an allotment it was already over." : "Your entries fit, and no rule is broken."), problems.length ? "bad" : "good");
    const action = el("td", "", "act");
    const button = /** @type {HTMLButtonElement} */ (el("button", names[o.key][0], o.key === "replay" ? "main" : ""));
    button.disabled = o.breaks.length > 0;
    button.onclick = () => adopt(o.entries, `Your draft is now based on version ${newer.revision}. Check it, then publish.`);
    action.append(button);
    row.append(name, result, action);
  }
  const wrap = el("div", "", "table");
  wrap.append(table);
  const drop = el("button", "Discard my draft", "link");
  drop.onclick = () => adopt([], "Draft discarded.");
  box.replaceChildren(heading, el("p", facts), wrap, drop);
}

/** Continue from the newer version. @param {import("./draft.js").Entry[]} entries @param {string} text */
function adopt(entries, text) {
  const next = latest;
  if (!next) return;
  latest = null;
  show(next, entries);
  say(text);
  grid.scrollIntoView({ block: "nearest" });
}

/** @param {Plan} plan @param {import("./draft.js").Entry[]} entries */
function show(plan, entries) {
  grid.readOnly = false;
  grid.entries = [];
  grid.planJson = JSON.stringify({ ...plan, root: undefined, held: undefined });
  grid.entriesJson = JSON.stringify(entries);
}

/** After a reload: the draft again, with its last entry selected. @param {Plan} plan @param {import("./draft.js").Entry[]} entries */
function restore(plan, entries) {
  show(plan, entries);
  const last = entries.findLast((e) => e.kind !== "cells");
  if (last) grid.selectCell(last.path.join("|"), last.period);
}

/** Put the reader in front of the office that is over its allotment, with the cut typed in. */
function openOnProblem() {
  const { plan } = grid;
  if (!plan) return;
  const over = problem(plan, grid.draft.values);
  const office = over?.office ?? plan.root.children[0].label;
  const [program] = plan.root.children.find((o) => o.label === office)?.children ?? [];
  if (program) grid.selectCell(`${office}|${program.label}`, "FY");
  grid.selectCell(office, "FY");
  // Over in a quarter only: the same total again, spread later in the year.
  if (over) grid.propose(over.quarter === 3 ? `-${count(over.amount)}` : count(sum(plan.values, nodeAt(plan, [office]), "FY")));
  grid.ui.scroll.scrollTop = 0;
}

/** @param {() => Promise<void>} work */
async function whileBusy(work) {
  if (busy) return;
  busy = true;
  draw();
  try {
    await work();
  } finally {
    busy = false;
    draw();
    save();
  }
}

async function start() {
  warn(null);
  /** @type {any} */
  let saved = null;
  try {
    saved = JSON.parse(sessionStorage.getItem(SAVED) ?? "null");
  } catch {
    sessionStorage.removeItem(SAVED);
  }
  if (saved?.own) {
    own = true;
    return restore(makePlan(JSON.parse(saved.plan)), saved.entries);
  }
  try {
    const plan = await readPlan(planId);
    own = false;
    if (saved?.entries.length) {
      const old = makePlan(JSON.parse(saved.plan));
      restore(old, saved.entries);
      draftId = saved.draftId;
      unknown = saved.unknown;
      if (old.epoch !== plan.epoch || old.revision !== plan.revision) await settle(plan);
      draw();
      return;
    }
    show(plan, []);
    openOnProblem();
  } catch (error) {
    warn(`${error instanceof Error ? error.message : error} Entries are switched off, because a cut made without knowing what is committed could go too far.`, start);
    draw();
  }
}

/** A newer version is there: either it already holds this draft, or the planner has to choose. @param {Plan} plan */
async function settle(plan) {
  unknown = false;
  if (plan.history.some((/** @type {any} */ h) => h.draft === draftId)) {
    show(plan, []);
    say("Your draft had already been published.");
  } else latest = plan;
}

function publishDraft() {
  const { plan, entries } = grid;
  if (!plan) return;
  const { values } = replay(plan, entries);
  const cells = changedCells(plan, values);
  const note = entries.map(describeEntry).join("; ").slice(0, 2000);
  if (own) {
    const result = publishLocally(plan, values, note, cells.length);
    if (result.breaks.length) return say(`Refused: ${describeBreaks(result.breaks, plan)}.`, true);
    show(result.plan, []);
    return say(`Version ${result.plan.revision} is your new baseline, in this tab only.`);
  }
  whileBusy(async () => {
    say("Publishing");
    const answer = await publish(planId, plan, { analyst, note, draft: draftId, cells });
    unknown = answer.kind === "unknown";
    if (answer.kind === "unknown") return say("The server gave no answer.", true);
    if (answer.kind === "failed") return say(answer.why, true);
    if (answer.kind === "refused") return say(`Refused by the server: ${describeBreaks(answer.breaks, plan)}.`, true);
    let next;
    try {
      next = await readPlan(planId);
    } catch {
      unknown = true;
      return say("The server answered, but the new version did not load.", true);
    }
    if (answer.kind === "published") {
      show(next, []);
      return say(`Published ${plural(cells.length, "cell")} as version ${next.revision}.`);
    }
    say("Not published: the plan has changed.", true);
    latest = next;
    draw();
    get("conflict").focus();
    get("conflict").scrollIntoView({ block: "start" });
  });
}

grid.addEventListener("onDraftChange", () => {
  if (!unknown) draftId = newId();
  if (!busy) say("");
  draw();
  save();
});
publishButton.onclick = publishDraft;
otherButton.onclick = () => whileBusy(async () => {
  try {
    await act(planId, "second-analyst");
    if (grid.entries.length) return say("The contracts analyst has published. Your draft is still based on the version before. Press Publish to see what happens.");
    show(await readPlan(planId), []);
    openOnProblem();
    say("The contracts analyst has published, and you are on the new version.");
  } catch (error) {
    say(error instanceof Error ? error.message : String(error), true);
  }
});
get("reset").onclick = () => whileBusy(async () => {
  try {
    await act(planId, "reset");
    const plan = await readPlan(planId);
    own = unknown = false;
    latest = null;
    warn(null);
    show(plan, []);
    openOnProblem();
    say("The sample is back to version 1.");
  } catch (error) {
    say(`Not reset. ${error instanceof Error ? error.message : error}`, true);
  }
});
get("download").onclick = () => {
  if (!grid.plan) return;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([toCsv(grid.plan, grid.draft.values)], { type: "text/csv" }));
  link.download = `spend-plan-v${grid.plan.revision}${grid.entries.length ? "-draft" : ""}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
/** @type {HTMLAnchorElement} */ (get("window")).href = `?${new URLSearchParams({ plan: planId, as: analyst === "Second analyst" ? "first" : "second" })}`;

const text = /** @type {HTMLTextAreaElement} */ (get("text"));
const closed = /** @type {HTMLSelectElement} */ (get("closed"));
closed.append(...["None", ...MONTHS.map((m) => `Through ${m}`)].map((label, i) => new Option(label, String(i), i === 3, i === 3)));
get("own").onclick = () => {
  get("errors").replaceChildren();
  dialog.showModal();
};
// The browser's own insert takes seconds for a few thousand rows; setting the text does not.
text.onpaste = (/** @type {ClipboardEvent} */ event) => {
  const pasted = event.clipboardData?.getData("text/plain") ?? "";
  if (pasted.length < 20_000) return;
  event.preventDefault();
  text.setRangeText(pasted, text.selectionStart, text.selectionEnd, "end");
};
get("file").onchange = async (event) => {
  const [file] = /** @type {HTMLInputElement} */ (event.target).files ?? [];
  if (!file) return;
  if (file.size > 5_000_000) return get("errors").replaceChildren(el("li", "The file is larger than 5 MB."));
  text.value = await file.text();
};
get("example").onclick = () => {
  closed.value = "3";
  text.value = `Office,Program,Object class,Measure,${MONTHS.join(",")}
Parks,Trails,Contract services,Plan,40000,40000,40000,60000,60000,90000,90000,80000,60000,40000,40000,40000
Parks,Trails,Contract services,Obligated,40000,40000,40000,60000,0,0,0,0,0,0,0,0
Parks,Trails,Contract services,Committed,0,0,0,0,0,90000,0,0,0,0,0,0
Parks,Trails,Supplies,Plan,5000,5000,5000,5000,5000,10000,10000,10000,5000,5000,5000,5000
Parks,Trails,Supplies,Obligated,5000,5000,5000,0,0,0,0,0,0,0,0,0
Parks,,,Allotment,135000,0,0,240000,0,0,220000,0,0,105000,0,0
`;
};
get("load").onclick = () => {
  const { plan, errors } = parseCsv(text.value, Number(closed.value));
  const shown = errors.slice(0, 5);
  if (errors.length > 5) shown.push(`And ${errors.length - 5} more.`);
  get("errors").replaceChildren(...shown.map((e) => el("li", e)));
  if (!plan) return;
  dialog.close();
  own = true;
  latest = null;
  unknown = false;
  warn(null);
  show(plan, []);
  openOnProblem();
  say(`${plural(plan.lines.length, "line")} loaded in this tab. Reset sample data brings the sample back.`);
};

start().finally(save);
