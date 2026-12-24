import { findBreaks, overAllotment } from "./check.js";
import { changedCells, replay, targetOf } from "./draft.js";
import { parseEntry } from "./entry.js";
import { MONTHS, QUARTERS, count, cumulative, makePlan, money, monthsOf, nodeAt, periodName, plural, sum } from "./plan.js";
import { proportional, spread } from "./spread.js";
import css from "./widget.css.js";

/**
 * @typedef {import("./plan.js").Plan} Plan
 * @typedef {import("./plan.js").Node} Node
 * @typedef {import("./draft.js").Entry} Entry
 * @typedef {{node: Node, depth: number}} Row
 */

const ROW = 40;
const SPARE = 6;
const ID = "\u001f";

/** @param {string} text */
const safe = (text) => text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] ?? c);
/** @param {number} n */
const signed = (n) => (n < 0 ? "−" : "+") + count(Math.abs(n));

const shell = `
<div class="bar">
  <div class="where"><span id="hint">Selected total</span><b id="where"></b><span id="now"></span></div>
  <label>New total or change<input type="text" id="entry" autocomplete="off" spellcheck="false" placeholder="17.2m or -5%"></label>
  <div class="buttons">
    <button class="main" id="apply">Apply entry</button>
    <button id="lock">Lock</button>
    <button id="undo">Undo</button>
  </div>
</div>
<div class="says">
  <p id="says" aria-live="polite"></p>
  <button id="nearest" hidden></button>
  <div class="views" id="views" role="radiogroup" aria-label="How the entry is spread">
    <label><input type="radio" name="view" value="held" checked>Spread around held money</label>
    <label><input type="radio" name="view" value="plain">Compare: plain proportional spread</label>
  </div>
  <div style="overflow-x:auto"><table class="lines" id="lines"></table></div>
</div>
<div class="scroll grid" id="scroll" tabindex="0" role="treegrid" aria-label="Spend plan">
  <table class="plan" role="presentation"><thead id="head"></thead><tbody id="body"></tbody></table>
</div>
<ul class="legend">
  <li><i style="background:#f0f0ee"></i>Closed month</li>
  <li><i style="border-left:4px solid #d98a00"></i>At its held amount (obligated and committed)</li>
  <li><i style="background:#fbdcdc"></i>Breaks a rule</li>
  <li><span style="color:#14507a">±</span> Change against the published plan</li>
</ul>`;

/** Follows the custom widget contract of analytics planning tools: properties, methods, events, four lifecycle calls. */
export class SpendPlanGrid extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `<style>${css}</style>${shell}`;
    /** @template {HTMLElement} T @param {string} id @returns {T} */
    const get = (id) => /** @type {T} */ (root.getElementById(id));
    this.ui = {
      where: get("where"), now: get("now"), apply: /** @type {HTMLButtonElement} */ (get("apply")),
      entry: /** @type {HTMLInputElement} */ (get("entry")), lock: /** @type {HTMLButtonElement} */ (get("lock")),
      undo: /** @type {HTMLButtonElement} */ (get("undo")), says: get("says"), nearest: get("nearest"), views: get("views"),
      lines: get("lines"), scroll: get("scroll"), head: get("head"), body: get("body"),
    };
    /** @type {Plan | null} */
    this.plan = null;
    /** @type {Entry[]} */
    this.entries = [];
    /** @type {ReturnType<typeof replay>} */
    this.draft = { values: new Float64Array(), locks: new Uint8Array(), outcomes: [] };
    /** @type {string[]} */
    this.path = [];
    this.period = "FY";
    this.view = "held";
    /** @type {Set<string>} */
    this.expanded = new Set([""]);
    this.openQuarters = new Set(["Q3"]);
    /** @type {Row[]} */
    this.rows = [];
    /** @type {Float64Array} */
    this.shown = new Float64Array();
    this.broken = new Uint8Array();
    this.locked = false;
    this.nearest = 0;
    this.listen();
  }

  // Properties
  get planJson() {
    return this.plan ? JSON.stringify({ ...this.plan, root: undefined, held: undefined }) : "";
  }
  set planJson(/** @type {string} */ json) {
    this.plan = json ? makePlan(JSON.parse(json)) : null;
    if (this.plan) {
      const plan = this.plan;
      const known = (/** @type {string[]} */ path) => { try { return !!nodeAt(plan, path); } catch { return false; } };
      if (!known(this.path)) this.path = [];
      this.entries = this.entries.filter((e) => e.kind === "cells" || known(e.path));
    }
    this.recalculate();
  }
  get entriesJson() {
    return JSON.stringify(this.entries);
  }
  set entriesJson(/** @type {string} */ json) {
    this.entries = JSON.parse(json || "[]");
    this.recalculate();
    this.dispatchEvent(new Event("onDraftChange"));
  }
  get readOnly() {
    return this.locked;
  }
  set readOnly(/** @type {boolean} */ value) {
    this.locked = value;
    this.preview();
  }

  // Lifecycle calls made by the host
  onCustomWidgetBeforeUpdate() {}
  /** @param {Record<string, any>} changed */
  onCustomWidgetAfterUpdate(changed) {
    for (const key of ["planJson", "entriesJson", "readOnly"]) if (key in changed) /** @type {any} */ (this)[key] = changed[key];
    if ("height" in changed) this.style.setProperty("--grid-height", `${Math.max(240, changed.height - 260)}px`);
  }
  onCustomWidgetResize() {
    this.drawRows();
  }
  onCustomWidgetDestroy() {
    this.plan = null;
  }

  // Methods
  /** @param {string} row @param {string} period */
  selectCell(row, period) {
    if (!this.plan) return;
    const path = row ? row.split("|") : [];
    nodeAt(this.plan, path);
    path.forEach((_, i) => this.expanded.add(path.slice(0, i).join(ID)));
    this.expanded.add(path.join(ID));
    if (period[0] === "M") this.openQuarters.add(`Q${Math.floor(Number(period.slice(1)) / 3) + 1}`);
    this.drawHead();
    this.select(path, period);
  }
  /** @param {string} text */
  propose(text) {
    this.ui.entry.value = text;
    this.preview();
  }
  applyEntry() {
    const result = this.preview();
    if (!result?.ok || this.locked) return false;
    this.add({ id: this.nextId(), kind: "amount", path: this.path, period: this.period, ...result.entry });
    return true;
  }
  undo() {
    if (!this.entries.length || this.locked) return;
    this.entries = this.entries.slice(0, -1);
    this.changed();
  }
  getChangesJson() {
    return JSON.stringify(this.plan ? changedCells(this.plan, this.draft.values) : []);
  }

  nextId() {
    return Math.max(0, ...this.entries.map((e) => e.id)) + 1;
  }
  /** @param {Entry} entry */
  add(entry) {
    this.entries = [...this.entries, entry];
    this.ui.entry.value = "";
    this.setView("held");
    this.changed();
  }
  changed() {
    this.recalculate();
    this.dispatchEvent(new Event("onDraftChange"));
  }
  recalculate() {
    if (this.plan) this.draft = replay(this.plan, this.entries);
    this.drawHead();
    this.preview();
  }
  /** @param {string} view */
  setView(view) {
    this.view = view;
    for (const radio of /** @type {NodeListOf<HTMLInputElement>} */ (this.ui.views.querySelectorAll("input"))) radio.checked = radio.value === view;
  }
  /** @param {string[]} path @param {string} period */
  select(path, period) {
    const moved = period !== this.period || path.join(ID) !== this.path.join(ID);
    this.path = path;
    this.period = period;
    if (moved) {
      this.ui.entry.value = "";
      this.setView("held");
    }
    this.preview();
    this.reveal();
    if (moved) this.dispatchEvent(new Event("onSelect"));
  }

  /** Works out the typed entry on the draft and shows it. Nothing is stored until it is applied. */
  preview() {
    const { ui, plan } = this;
    ui.views.hidden = ui.nearest.hidden = true;
    ui.entry.disabled = ui.lock.disabled = !plan || this.locked;
    ui.undo.disabled = !this.entries.length || this.locked;
    ui.apply.disabled = true;
    ui.says.className = "";
    if (!plan) {
      ui.where.textContent = "No plan loaded";
      ui.now.textContent = ui.says.textContent = ui.lines.innerHTML = ui.body.innerHTML = "";
      return null;
    }
    const node = nodeAt(plan, this.path);
    const { values, locks } = this.draft;
    const current = sum(values, node, this.period);
    ui.where.textContent = `${this.path.join(", ") || "All offices"}, ${periodName(this.period)}`;
    ui.now.textContent = `Now ${money(current)}`;
    ui.lock.textContent = this.isLocked(node) ? "Unlock" : "Lock";
    this.shown = values;
    let result = null;
    const text = ui.entry.value;
    if (text.trim()) {
      const parsed = parseEntry(text);
      if ("error" in parsed) {
        ui.says.textContent = parsed.error;
        ui.says.className = "bad";
      } else {
        const target = targetOf({ id: 0, kind: "amount", path: this.path, period: this.period, ...parsed }, current);
        const outcome = spread(plan, values, locks, node, this.period, target);
        ui.views.hidden = !outcome.ok;
        ui.now.textContent += outcome.ok ? `, becomes ${money(target)}` : "";
        if (!outcome.ok) this.explainRefusal(outcome, target);
        else {
          result = { ok: true, entry: parsed };
          ui.apply.disabled = this.locked;
          this.shown = this.view === "plain" ? proportional(plan, values, node, this.period, target) : outcome.values;
          ui.says.textContent = this.view === "plain" ? this.explainPlain(plan) : this.explainSpread(outcome);
          ui.says.className = this.view === "plain" && findBreaks(plan, this.shown).length ? "bad" : "";
        }
      }
    } else ui.says.textContent = this.explainCell(plan, node, current);
    this.broken = new Uint8Array(values.length);
    for (const b of findBreaks(plan, this.shown)) if (b.kind !== "allotment") this.broken[b.line * 12 + b.month] = 1;
    this.drawLines(plan);
    this.drawRows();
    return result;
  }

  /** @param {Node} node */
  isLocked(node) {
    const { locks } = this.draft;
    for (let line = node.from; line < node.to; line++)
      for (const m of monthsOf(this.period)) if (!locks[line * 12 + m]) return false;
    return true;
  }

  /** @param {import("./spread.js").Spread} s */
  explainSpread(s) {
    const down = s.target < s.before;
    const parts = [s.changed ? `${plural(s.changed, "cell changes", "cells change")}, none goes below held money.` : "No cell changes."];
    if (s.heldCells) parts.push(`${count(s.heldCells)} stop at what is obligated or committed, so the cells that are still free absorb another ${money(s.movedByHeld)}.`);
    for (const t of s.tight.slice(0, 2)) parts.push(`${t.office} may not pass its allotment through Q${t.quarter + 1}, so ${down ? "earlier months give more" : "later months take more"}.`);
    if (s.against) parts.push(`${plural(s.against, "cell")} ${down ? "rise" : "fall"} because money had to move between quarters.`);
    if (s.stillOver) parts.push("The office is still over an allotment it was over before.");
    return parts.join(" ");
  }
  /** @param {Plan} plan */
  explainPlain(plan) {
    const breaks = findBreaks(plan, this.shown);
    const held = breaks.filter((b) => b.kind === "held");
    const closed = breaks.filter((b) => b.kind === "closed").length;
    const over = overAllotment(plan, this.shown);
    if (!breaks.length && !over.length) return "Here a plain proportional spread breaks no rule.";
    const parts = [];
    if (held.length) parts.push(`puts ${plural(held.length, "cell")} ${money(held.reduce((t, b) => t + b.amount, 0))} below money already obligated or committed`);
    if (closed) parts.push(`rewrites ${plural(closed, "cell")} in closed months`);
    for (const o of over.slice(0, 2)) parts.push(`leaves ${o.office} ${money(o.amount)} over its allotment through Q${o.quarter + 1}`);
    return `The same total spread in plain proportion ${parts.join(", ")}. This view is only a comparison: Apply uses the other one.`;
  }
  /** @param {import("./spread.js").Refusal} r @param {number} target */
  explainRefusal(r, target) {
    const { ui, plan } = this;
    if (!plan) return;
    ui.says.className = "bad";
    if (r.code === "nothing-open") {
      ui.says.textContent = "Every month here is closed or locked, so there is nothing to change.";
      return;
    }
    const top = r.holders.map((h) => `${plan.lines[h.line].slice(1).join(", ")} ${money(h.amount)}`).join("; ");
    ui.says.textContent = r.code === "floor"
      ? `${money(target)} cannot be reached. ${money(r.reachable)} is the lowest: the rest is closed, locked, obligated or committed. The largest: ${top}.`
      : `${money(target)} would pass an allotment. ${money(r.reachable)} is the highest total that fits.`;
    if (r.reachable === r.before) return;
    this.nearest = r.reachable;
    ui.nearest.textContent = `Use ${money(r.reachable)}`;
    ui.nearest.hidden = this.locked;
  }
  /** @param {Plan} plan @param {Node} node @param {number} current */
  explainCell(plan, node, current) {
    const [obligated, committed] = [plan.obligated, plan.committed].map((v) => sum(v, node, this.period));
    let free = 0;
    for (let line = node.from; line < node.to; line++)
      for (const m of monthsOf(this.period)) {
        const c = line * 12 + m;
        if (m >= plan.closed && !this.draft.locks[c]) free += Math.max(0, this.draft.values[c] - plan.held[c]);
      }
    return `Planned ${money(current)}. Obligated ${money(obligated)}, committed ${money(committed)}. ${money(free)} can still move.`;
  }

  /** @param {Plan} plan */
  drawLines(plan) {
    const office = this.path[0];
    const totals = cumulative(plan, this.shown);
    const offices = office ? [office] : Object.keys(plan.allotments);
    const limits = offices.map((o) => plan.allotments[o]);
    if (!limits.length || limits.some((l) => !l)) {
      this.ui.lines.innerHTML = `<tbody><tr><th>No allotment is given for ${safe(office ?? "these offices")}, so quarter totals are not limited.</th></tr></tbody>`;
      return;
    }
    const plannedTo = QUARTERS.map((_, q) => offices.reduce((t, o) => t + (totals.get(o)?.[q] ?? 0), 0));
    const allotted = QUARTERS.map((_, q) => limits.reduce((t, l) => t + l[q], 0));
    const cells = (/** @type {(q: number) => string} */ f) => QUARTERS.map((_, q) => f(q)).join("");
    this.ui.lines.innerHTML = `
      <thead><tr><th scope="col"><span class="full">${safe(office ?? "All offices")}, year to date</span><span class="short">To date</span></th>${cells((q) => `<th scope="col">Through Q${q + 1}</th>`)}</tr></thead>
      <tbody><tr><th scope="row">Planned</th>${cells((q) => `<td>${money(plannedTo[q])}</td>`)}</tr>
      <tr><th scope="row">Allotment</th>${cells((q) => `<td>${money(allotted[q])}</td>`)}</tr>
      <tr><th scope="row">Room</th>${cells((q) => {
        const room = allotted[q] - plannedTo[q];
        return room < 0 ? `<td class="over">${money(-room)} over</td>` : `<td>${money(room)} left</td>`;
      })}</tr></tbody>`;
  }

  periods() {
    return ["FY", ...QUARTERS.flatMap((q) => [q, ...(this.openQuarters.has(q) ? monthsOf(q).map((m) => `M${m}`) : [])])];
  }

  drawHead() {
    const { plan } = this;
    if (!plan) return void (this.ui.head.innerHTML = "");
    const heads = this.periods().map((p) => {
      if (p === "FY") return `<th scope="col">FY${plan.fiscalYear}</th>`;
      if (p[0] === "M") return `<th scope="col">${MONTHS[Number(p.slice(1))]}</th>`;
      const open = this.openQuarters.has(p);
      return `<th scope="col"><button data-quarter="${p}" aria-expanded="${open}" aria-label="${p}, ${open ? "hide" : "show"} months">${p} ${open ? "▾" : "▸"}</button></th>`;
    });
    this.ui.head.innerHTML = `<tr><th scope="col">Office, program, object class</th>${heads.join("")}</tr>`;
    /** @type {Row[]} */
    const rows = [];
    const walk = (/** @type {Node} */ node, /** @type {number} */ depth) => {
      rows.push({ node, depth });
      if (this.expanded.has(node.path.join(ID))) for (const child of node.children) walk(child, depth + 1);
    };
    walk(plan.root, 0);
    this.rows = rows;
  }

  drawRows() {
    const { plan, rows, shown, ui } = this;
    if (!plan) return;
    const periods = this.periods();
    const first = Math.max(0, Math.floor(ui.scroll.scrollTop / ROW) - SPARE);
    const last = Math.min(rows.length, first + Math.ceil((ui.scroll.clientHeight || 600) / ROW) + 2 * SPARE);
    const at = this.path.join(ID);
    const gap = (/** @type {number} */ n) => (n > 0 ? `<tr aria-hidden="true"><td colspan="${periods.length + 1}" style="height:${n * ROW}px;padding:0;border:0"></td></tr>` : "");
    const html = [gap(first)];
    for (let r = first; r < last; r++) {
      const { node, depth } = rows[r];
      const leaf = !node.children.length;
      const key = node.path.join(ID);
      const open = this.expanded.has(key);
      const cells = periods.map((p, i) => this.cell(plan, node, p, shown, leaf, key === at && p === this.period, `c${r}-${i}`));
      const twist = leaf ? "" : `<button class="twist" data-row="${r}" tabindex="-1" aria-label="${open ? "Close" : "Open"} ${safe(node.label)}">${open ? "▾" : "▸"}</button>`;
      html.push(`<tr role="row" class="d${depth}" data-r="${r}" aria-level="${depth + 1}" ${leaf ? "" : `aria-expanded="${open}"`} aria-rowindex="${r + 2}">
        <th role="rowheader" title="${safe(node.label)}"><div class="name">${twist}<span>${safe(node.label)}</span></div></th>${cells.join("")}</tr>`);
    }
    html.push(gap(rows.length - last));
    ui.body.innerHTML = html.join("");
    ui.scroll.setAttribute("aria-rowcount", String(rows.length + 1));
    const on = ui.body.querySelector(".on");
    if (on) ui.scroll.setAttribute("aria-activedescendant", on.id);
    else ui.scroll.removeAttribute("aria-activedescendant");
  }

  /** @param {Plan} plan @param {Node} node @param {string} period @param {Float64Array} shown @param {boolean} leaf @param {boolean} on @param {string} id */
  cell(plan, node, period, shown, leaf, on, id) {
    const months = monthsOf(period);
    const amount = sum(shown, node, period);
    const delta = amount - sum(plan.values, node, period);
    const broken = sum(this.broken, node, period);
    const locked = sum(this.draft.locks, node, period);
    const c = node.from * 12 + months[0];
    const single = leaf && months.length === 1;
    const closed = months.every((m) => m < plan.closed);
    const classes = [
      period[0] !== "M" && "sum", closed && "closed", delta !== 0 && "changed", broken && "broken", on && "on",
      single && !closed && plan.held[c] > 0 && shown[c] === plan.held[c] && "held",
    ].filter(Boolean);
    const notes = [];
    if (broken) notes.push(single ? (closed ? "closed" : "below held") : `${count(broken)} broken`);
    else if (delta) notes.push(signed(delta));
    if (locked) notes.push(locked === months.length * (node.to - node.from) ? "locked" : "part locked");
    const title = single && plan.held[c] ? ` title="Obligated ${money(plan.obligated[c])}, committed ${money(plan.committed[c])}"` : "";
    return `<td role="gridcell" id="${id}" data-p="${period}" class="${classes.join(" ")}" aria-selected="${on}"${title}>${count(amount)}${notes.length ? `<small>${notes.join(", ")}</small>` : ""}</td>`;
  }

  reveal() {
    const { scroll } = this.ui;
    const r = this.rows.findIndex((row) => row.node.path.join(ID) === this.path.join(ID));
    if (r < 0) return;
    const top = r * ROW;
    const room = scroll.clientHeight - ROW * 2;
    if (top < scroll.scrollTop) scroll.scrollTop = top;
    else if (room > 0 && top > scroll.scrollTop + room) scroll.scrollTop = top - room;
    this.drawRows();
    const cell = /** @type {HTMLElement | null} */ (this.ui.body.querySelector(".on"));
    if (!cell || !scroll.clientWidth) return;
    const names = /** @type {HTMLElement} */ (cell.parentElement?.firstElementChild).offsetWidth;
    if (cell.offsetLeft < scroll.scrollLeft + names) scroll.scrollLeft = cell.offsetLeft - names;
    else if (cell.offsetLeft + cell.offsetWidth > scroll.scrollLeft + scroll.clientWidth)
      scroll.scrollLeft = cell.offsetLeft + cell.offsetWidth - scroll.clientWidth;
  }

  /** @param {number} r */
  toggle(r) {
    const key = this.rows[r].node.path.join(ID);
    if (!this.expanded.delete(key)) this.expanded.add(key);
    this.drawHead();
    this.drawRows();
  }

  /** @param {KeyboardEvent} event */
  key(event) {
    if (!this.plan) return;
    if ((event.ctrlKey || event.metaKey) && event.key === "z") {
      event.preventDefault();
      return this.undo();
    }
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (/^[\d+\-−.$]$/.test(event.key) && !this.locked) {
      event.preventDefault();
      this.ui.entry.value = event.key;
      this.ui.entry.focus();
      return void this.preview();
    }
    const periods = this.periods();
    let r = this.rows.findIndex((row) => row.node.path.join(ID) === this.path.join(ID));
    let p = periods.indexOf(this.period);
    if (event.key === " " && r >= 0) {
      event.preventDefault();
      if (this.rows[r].node.children.length) this.toggle(r);
      return;
    }
    if (event.key === "Enter") return this.ui.entry.focus();
    const step = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1], PageUp: [-10, 0], PageDown: [10, 0], Home: [0, -99], End: [0, 99] }[event.key];
    if (!step) return;
    event.preventDefault();
    r = Math.min(this.rows.length - 1, Math.max(0, r + step[0]));
    p = Math.min(periods.length - 1, Math.max(0, p + step[1]));
    this.select(this.rows[r].node.path, periods[p]);
  }

  listen() {
    const { ui } = this;
    let frame = 0;
    const later = (/** @type {() => void} */ work) => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(work);
    };
    ui.entry.addEventListener("input", () => later(() => this.preview()));
    ui.entry.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && this.applyEntry()) ui.scroll.focus();
      if (e.key === "Escape") {
        this.propose("");
        ui.scroll.focus();
      }
    });
    ui.apply.addEventListener("click", () => this.applyEntry());
    ui.undo.addEventListener("click", () => this.undo());
    ui.nearest.addEventListener("click", () => this.propose(String(this.nearest)));
    ui.lock.addEventListener("click", () => {
      if (!this.plan) return;
      const on = !this.isLocked(nodeAt(this.plan, this.path));
      this.add({ id: this.nextId(), kind: "lock", path: this.path, period: this.period, on });
    });
    ui.views.addEventListener("change", (e) => {
      this.view = /** @type {HTMLInputElement} */ (e.target).value;
      this.preview();
    });
    ui.scroll.addEventListener("scroll", () => later(() => this.drawRows()));
    ui.scroll.addEventListener("keydown", (e) => {
      if (e.target === ui.scroll) this.key(e);
    });
    ui.head.addEventListener("click", (e) => {
      const q = /** @type {HTMLElement} */ (e.target).dataset.quarter;
      if (!q) return;
      if (!this.openQuarters.delete(q)) this.openQuarters.add(q);
      if (this.period[0] === "M" && !this.periods().includes(this.period)) this.select(this.path, q);
      this.drawHead();
      this.drawRows();
      /** @type {HTMLElement | null} */ (ui.head.querySelector(`[data-quarter=${q}]`))?.focus();
    });
    ui.body.addEventListener("click", (e) => {
      const target = /** @type {HTMLElement} */ (e.target);
      const row = target.closest("tr")?.dataset.r;
      if (row === undefined) return;
      if (target.dataset.row !== undefined) return this.toggle(Number(row));
      const period = /** @type {HTMLElement | null} */ (target.closest("td"))?.dataset.p;
      this.select(this.rows[Number(row)].node.path, period ?? "FY");
      ui.scroll.focus({ preventScroll: true });
    });
  }
}

if (!customElements.get("spend-plan-grid")) customElements.define("spend-plan-grid", SpendPlanGrid);
