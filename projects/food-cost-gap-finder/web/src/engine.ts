/**
 * Actual use against recipe use, and the reason for each gap.
 * Order of proof: errors two papers agree on come out first. Only what is left is tested against
 * guesses, and a guess stays a question until a note or the store settles it.
 */
import type { Invoice, Item, Pack, Week } from "./week";

export type Settings = { pct: number; floor: number };
export const DEFAULTS: Settings = { pct: 3, floor: 25 };

export type Patch =
  | { kind: "pack"; code: string; item: string; warehouse: string; units: number; from: string }
  | { kind: "void_invoice"; store: string; invoice: string; rows: number[] }
  | { kind: "post_transfer"; transfer: string; side: "sent" | "received" }
  | { kind: "recipe_as"; sold_as: string; like: string }
  | { kind: "add_transfer"; from: string; to: string; item: string; qty: number }
  | { kind: "count_unit"; store: string; item: string; which: "opening" | "closing"; unit: string }
  | { kind: "accrue"; store: string; order: string; code: string }
  | { kind: "add_waste"; store: string; item: string; qty: number };

export type Claim = {
  note: string; store: string; kind: "transfer" | "waste" | "delivery" | "count"; item: string;
  qty: number; unit: string; from_store: string; to_store: string; quote: string;
};
export type Proof = { patch: Patch; title: string; evidence: string[]; basis: "paper" | "note"; note?: string; claim?: string };
export type Question = { patch: Patch; title: string; ask: string; remaining: number };
export type NoteResult = { claim: Claim; accepted: boolean; why: string };
export type Verdict = "ok" | "paperwork" | "ask" | "real";
export type Finding = {
  store: string; item: string; unit: string; gap: number; dollars: number; remaining: number; remainingDollars: number;
  verdict: Verdict; hidden: boolean; docs: Proof[]; questions: Question[]; ruledOut: string[]; notes: NoteResult[];
  portion: { dish: string; recipe: string; would: string; plausible: boolean } | null;
};

export const tidy = (n: number) => { const r = Math.round(n * 10) / 10; return r === 0 ? 0 : r; };
export const amount = (n: number, unit: string) => tidy(n).toLocaleString("en-US") + (unit === "each" ? "" : ` ${unit}`);
export const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(n).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
export const signed = (n: number, unit: string) => (tidy(n) === 0 ? "no gap" : `${amount(Math.abs(n), unit)} ${n > 0 ? "missing" : "too much"}`);
const cents = (n: number) => `$${n.toFixed(2)}`;
export const day = (iso: string) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

// Tables are never changed in place, so an index stays right for as long as its table exists.
const indexes = new WeakMap<object, Map<string, unknown[]>>();
function rowsOf<T extends object>(table: T[], key: (r: T) => string, value: string): T[] {
  let index = indexes.get(table);
  if (!index) {
    index = new Map();
    for (const r of table) {
      const k = key(r);
      const list = index.get(k);
      if (list) list.push(r); else index.set(k, [r]);
    }
    indexes.set(table, index);
  }
  return (index.get(value) as T[] | undefined) ?? [];
}
const itemOf = (w: Week, item: string): Item => rowsOf(w.items, (i) => i.item, item)[0];
const warehouseOf = (w: Week, store: string) => rowsOf(w.stores, (s) => s.store, store)[0]?.warehouse ?? "";

/** The pack rule for one delivery: store before warehouse before all, then the latest start date. */
export function packFor(w: Week, store: string, code: string, date: string): Pack | undefined {
  const wh = warehouseOf(w, store);
  const rank = (p: Pack) => (p.warehouse === `store:${store}` ? 3 : p.warehouse === wh ? 2 : p.warehouse === "all" ? 1 : 0);
  return rowsOf(w.packs, (p) => p.code, code)
    .filter((p) => rank(p) > 0 && p.from <= date)
    .reduce<Pack | undefined>((best, p) => (!best || rank(p) > rank(best) || (rank(p) === rank(best) && p.from >= best.from) ? p : best), undefined);
}

/** "4/5LB" is 20 lb. "80/20" and "6-8CT" are not pack sizes of something stocked in lb. */
export function packFromText(text: string, unit: string): number | null {
  const toUnit = (n: number, u: string): number | null => {
    const lb = /^(LBS?|#)$/i.test(u) ? n : /^OZ$/i.test(u) ? n / 16 : null;
    if (unit === "lb") return lb;
    return unit === "each" && /^(CT|EA)$/i.test(u) ? n : null;
  };
  for (const m of text.matchAll(/(\d+)\s*[/xX]\s*(\d+(?:\.\d+)?)\s*(LBS?|#|OZ|CT|EA)(?![A-Za-z])/gi)) {
    const v = toUnit(Number(m[1]) * Number(m[2]), m[3]);
    if (v) return v;
  }
  for (const m of text.matchAll(/(?<![\d/.xX-])(\d+(?:\.\d+)?)\s*(LBS?|#|CT|EA)(?![A-Za-z])/gi)) {
    const v = toUnit(Number(m[1]), m[2]);
    if (v) return v;
  }
  return null;
}

export type Line = { label: string; qty: number; detail: string };
export type Ledger = {
  opening: number; received: number; sentIn: number; sentOut: number; closing: number; used: number; recipes: number; waste: number; gap: number;
  openingText: string; closingText: string; deliveries: Line[]; dishes: Line[]; transfers: Line[]; wasteLines: Line[];
};
const ledgers = new WeakMap<Week, Map<string, Ledger>>();
export function ledger(w: Week, store: string, item: string): Ledger {
  let done = ledgers.get(w);
  if (!done) ledgers.set(w, (done = new Map()));
  const key = `${store}|${item}`;
  const known = done.get(key);
  if (known) return known;
  const l = work(w, store, item);
  done.set(key, l);
  return l;
}
function work(w: Week, store: string, item: string): Ledger {
  const it = itemOf(w, item);
  const key = `${store}|${item}`;
  const sum = (l: Line[]) => l.reduce((t, x) => t + x.qty, 0);
  const inUnits = (qty: number, unit: string) => (unit === "case" ? qty * it.case_size : qty);
  const countText = (qty: number, unit: string) => (unit === "case" ? `${qty} case, ${it.case_size} ${it.unit} each` : `written as ${qty} ${unit}`);
  const count = rowsOf(w.counts, (c) => `${c.store}|${c.item}`, key)[0];
  const opening = count ? inUnits(count.opening_qty, count.opening_unit) : 0;
  const closing = count ? inUnits(count.closing_qty, count.closing_unit) : 0;
  const deliveries: Line[] = [];
  for (const v of rowsOf(w.invoices, (i) => i.store, store)) {
    const pack = packFor(w, store, v.code, v.date);
    if (pack?.item !== item) continue;
    deliveries.push({ label: `${day(v.date)}, invoice ${v.invoice}`, qty: v.cases * pack.units_per_case, detail: `${v.description || v.code}: ${v.cases} × ${tidy(pack.units_per_case)} ${it.unit}` });
  }
  const transfers: Line[] = [];
  for (const t of w.transfers) {
    if (t.item !== item) continue;
    if (t.from_store === store && t.sent_posted === "yes") transfers.push({ label: `Sent to ${t.to_store}`, qty: -t.qty, detail: t.transfer });
    if (t.to_store === store && t.received_posted === "yes") transfers.push({ label: `Received from ${t.from_store}`, qty: t.qty, detail: t.transfer });
  }
  const dishes: Line[] = [];
  for (const s of rowsOf(w.sales, (x) => x.store, store)) {
    for (const r of rowsOf(w.recipes, (x) => x.menu_item, s.menu_item)) {
      if (r.item === item) dishes.push({ label: s.menu_item, qty: s.sold * r.qty, detail: `${s.sold} sold × ${r.qty} ${it.unit}` });
    }
  }
  const wasteLines = rowsOf(w.waste, (x) => `${x.store}|${x.item}`, key).map((x) => ({ label: "Logged waste", qty: x.qty, detail: `${day(x.date)}, ${x.reason || "no reason given"}` }));
  const received = sum(deliveries), recipes = sum(dishes), waste = sum(wasteLines);
  const sentIn = sum(transfers.filter((t) => t.qty > 0)), sentOut = -sum(transfers.filter((t) => t.qty < 0));
  const used = opening + received + sentIn - sentOut - closing;
  return {
    opening, received, sentIn, sentOut, closing, used, recipes, waste, gap: tidy(used - recipes - waste),
    openingText: count ? countText(count.opening_qty, count.opening_unit) : "no count", closingText: count ? countText(count.closing_qty, count.closing_unit) : "no count",
    deliveries, dishes, transfers, wasteLines,
  };
}

const within = (w: Week, item: string, gap: number, recipes: number, s: Settings) =>
  Math.abs(gap) <= (s.pct / 100) * recipes + 1e-9 || Math.abs(gap) * itemOf(w, item).cost < s.floor;
const fits = (w: Week, store: string, item: string, s: Settings) => {
  const l = ledger(w, store, item);
  return { gap: l.gap, ok: within(w, item, l.gap, l.recipes, s) };
};

/** A corrected copy of the week. The files the reader loaded are never changed. */
export function apply(w: Week, p: Patch): Week {
  switch (p.kind) {
    case "pack": return { ...w, packs: [...w.packs, { code: p.code, item: p.item, warehouse: p.warehouse, units_per_case: p.units, from: p.from }] };
    case "void_invoice": return { ...w, invoices: w.invoices.filter((v) => !p.rows.includes(v.row)) };
    case "post_transfer": return { ...w, transfers: w.transfers.map((t) => (t.transfer === p.transfer ? { ...t, [`${p.side}_posted`]: "yes" } : t)) };
    case "recipe_as": return { ...w, recipes: [...w.recipes, ...w.recipes.filter((r) => r.menu_item === p.like).map((r) => ({ ...r, menu_item: p.sold_as }))] };
    case "add_transfer": return { ...w, transfers: [...w.transfers, { transfer: "added here", date: "", item: p.item, qty: p.qty, from_store: p.from, to_store: p.to, sent_posted: "yes", received_posted: "yes" }] };
    case "count_unit": return { ...w, counts: w.counts.map((c) => (c.store === p.store && c.item === p.item ? { ...c, [`${p.which}_unit`]: p.unit } : c)) };
    case "accrue": {
      const o = w.orders.find((x) => x.store === p.store && x.order === p.order && x.code === p.code);
      if (!o) return w;
      const row = -1 - w.invoices.length;
      return { ...w, orders: w.orders.map((x) => (x === o ? { ...x, invoice: "to come" } : x)), invoices: [...w.invoices, { row, store: o.store, invoice: `to come for ${o.order}`, date: o.date, code: o.code, description: "", cases: o.cases, price_per_case: 0 }] };
    }
    case "add_waste": return { ...w, waste: [...w.waste, { store: p.store, date: w.counts.length ? lastDay(w) : "", item: p.item, qty: p.qty, reason: "from the store notes" }] };
  }
}
export const applyAll = (w: Week, patches: Patch[]) => patches.reduce(apply, w);
const lastDay = (w: Week) => w.invoices.reduce((d, v) => (v.date > d ? v.date : d), "2000-01-01");

/** The store and item pairs a correction can move. */
function touched(w: Week, p: Patch): { store: string; item: string }[] {
  switch (p.kind) {
    case "pack": return w.stores.filter((s) => rowsOf(w.invoices, (i) => i.store, s.store).some((v) => v.code === p.code && v.date >= p.from)).map((s) => ({ store: s.store, item: p.item }));
    case "void_invoice": {
      const items = w.invoices.filter((v) => p.rows.includes(v.row)).map((v) => packFor(w, v.store, v.code, v.date)?.item);
      return [...new Set(items)].filter((i): i is string => !!i).map((item) => ({ store: p.store, item }));
    }
    case "post_transfer": { const t = w.transfers.find((x) => x.transfer === p.transfer); return t ? [{ store: p.side === "sent" ? t.from_store : t.to_store, item: t.item }] : []; }
    case "recipe_as": return w.sales.filter((s) => s.menu_item === p.sold_as).flatMap((s) => w.recipes.filter((r) => r.menu_item === p.like).map((r) => ({ store: s.store, item: r.item })));
    case "add_transfer": return [{ store: p.from, item: p.item }, { store: p.to, item: p.item }];
    case "accrue": { const item = w.packs.find((x) => x.code === p.code)?.item; return item ? [{ store: p.store, item }] : []; }
    default: return [{ store: p.store, item: p.item }];
  }
}

const sameNumber = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "").replace(/^0+/, "");
const near = (a: number, b: number) => Math.abs(a / b - 1) <= 0.2;

/** Pack sizes on invoices that differ from the shared list. Two proofs make it a fact, one makes it a question. */
function packErrors(w: Week): { proof: Proof; sure: boolean }[] {
  const groups = new Map<string, { lines: Invoice[]; units: number; old: Pack; warehouse: string }>();
  const agreeing = new Map<string, string>();
  for (const v of w.invoices) {
    const old = packFor(w, v.store, v.code, v.date);
    const units = old && packFromText(v.description, itemOf(w, old.item).unit);
    if (!old || !units) continue;
    const warehouse = warehouseOf(w, v.store);
    if (units === old.units_per_case) {
      const k = `${v.code}|${warehouse}`;
      if (v.date > (agreeing.get(k) ?? "")) agreeing.set(k, v.date);
      continue;
    }
    const k = `${v.code}|${warehouse}|${units}`;
    const g = groups.get(k);
    if (g) g.lines.push(v); else groups.set(k, { lines: [v], units, old, warehouse });
  }
  return [...groups.values()].map(({ lines, units, old, warehouse }) => {
    const item = itemOf(w, old.item);
    const first = lines.reduce((a, b) => (b.date < a.date ? b : a));
    const per = first.price_per_case / units, wrong = first.price_per_case / old.units_per_case;
    const priceAgrees = lines.every((v) => near(v.price_per_case / units, item.cost) && !near(v.price_per_case / old.units_per_case, item.cost));
    const clean = first.date > (agreeing.get(`${first.code}|${warehouse}`) ?? "");
    return {
      sure: priceAgrees && clean,
      proof: {
        basis: "paper",
        patch: { kind: "pack", code: first.code, item: old.item, warehouse, units, from: first.date },
        title: `A case is ${tidy(units)} ${item.unit}, not ${tidy(old.units_per_case)}`,
        evidence: [
          `Invoice ${first.invoice} says "${first.description}". The shared pack list still turns one case into ${tidy(old.units_per_case)} ${item.unit}.`,
          priceAgrees
            ? `The price agrees: ${cents(first.price_per_case)} a case is ${cents(per)} per ${item.unit} at ${tidy(units)}, and the usual cost is ${cents(item.cost)}. At ${tidy(old.units_per_case)} it would be ${cents(wrong)}.`
            : `The price does not settle it: ${cents(first.price_per_case)} a case is ${cents(per)} per ${item.unit} at ${tidy(units)}, and the usual cost is ${cents(item.cost)}.`,
          ...(clean ? [] : [`The same warehouse also sent the old size on or after ${day(first.date)}.`]),
        ],
      },
    };
  });
}

/** Errors that the papers prove by themselves, whether or not anybody saw a gap. */
export function papers(w: Week): Proof[] {
  const out = packErrors(w).filter((p) => p.sure).map((p) => p.proof);
  const invoices = new Map<string, Invoice[]>();
  for (const v of w.invoices) {
    const k = `${v.store}|${sameNumber(v.invoice)}|${v.code}|${v.cases}|${v.price_per_case}`;
    invoices.set(k, [...(invoices.get(k) ?? []), v]);
  }
  const doubles = new Map<string, { first: Invoice; again: Invoice[] }>();
  for (const [k, rows] of invoices) {
    // The same line twice on one invoice and one day can be a real split line.
    const again = rows.filter((v) => v !== rows[0] && (v.invoice !== rows[0].invoice || v.date !== rows[0].date));
    if (!again.length || !sameNumber(rows[0].invoice)) continue;
    const id = k.split("|").slice(0, 2).join("|");
    const d = doubles.get(id);
    if (d) d.again.push(...again); else doubles.set(id, { first: rows[0], again: [...again] });
  }
  for (const { first, again } of doubles.values()) {
    out.push({
      basis: "paper",
      patch: { kind: "void_invoice", store: first.store, invoice: again[0].invoice, rows: again.map((v) => v.row) },
      title: `Invoice ${first.invoice} was entered twice`,
      evidence: [
        `${first.store} has it as ${first.invoice} on ${day(first.date)} and as ${again[0].invoice} on ${day(again[0].date)}.`,
        `${again.length} line${again.length > 1 ? "s" : ""} match on code, cases and price: ${again.map((v) => `${v.cases} × ${v.description || v.code} at ${cents(v.price_per_case)}`).join("; ")}.`,
      ],
    });
  }
  for (const t of w.transfers) {
    if (t.sent_posted === t.received_posted) continue;
    const side = t.sent_posted === "yes" ? "received" : "sent";
    const unit = itemOf(w, t.item).unit;
    out.push({
      basis: "paper",
      patch: { kind: "post_transfer", transfer: t.transfer, side },
      title: `Transfer ${t.transfer} is posted on one side only`,
      evidence: [side === "received"
        ? `${t.from_store} posted ${amount(t.qty, unit)} out to ${t.to_store} on ${day(t.date)}. ${t.to_store} never posted it in.`
        : `${t.to_store} posted ${amount(t.qty, unit)} in from ${t.from_store} on ${day(t.date)}. ${t.from_store} never posted it out.`],
    });
  }
  const known = [...new Set(w.recipes.map((r) => r.menu_item))];
  for (const name of new Set(w.sales.map((s) => s.menu_item))) {
    if (known.includes(name)) continue;
    const like = known.filter((k) => ` ${name.toLowerCase()} `.includes(` ${k.toLowerCase()} `)).sort((a, b) => b.length - a.length)[0];
    if (!like) continue;
    const sold = w.sales.filter((s) => s.menu_item === name);
    out.push({
      basis: "paper",
      patch: { kind: "recipe_as", sold_as: name, like },
      title: `"${name}" has no recipe`,
      evidence: [`The till sold ${sold.map((s) => `${s.sold} at ${s.store}`).join(" and ")}. Without a recipe that food counts as missing.`, `Its name contains "${like}", so it gets that recipe.`],
    });
  }
  return out;
}

/** Dishes on the till that no recipe covers and no name matches: the reader has to map these. */
export function unmapped(w: Week): string[] {
  const fixed = new Set(papers(w).flatMap((p) => (p.patch.kind === "recipe_as" ? [p.patch.sold_as] : [])));
  return [...new Set(w.sales.map((s) => s.menu_item))].filter((m) => !fixed.has(m) && !rowsOf(w.recipes, (r) => r.menu_item, m).length);
}

/** A note is a claim. It counts as proof only when the numbers move the way it says. */
function noteProof(w: Week, c: Claim, s: Settings): { proof: Proof | null; why: string } {
  const it = itemOf(w, c.item);
  if (!it || !w.stores.some((x) => x.store === c.store)) return { proof: null, why: "The item or store is not in this week's files." };
  const qty = c.unit === "case" ? c.qty * it.case_size : c.qty;
  const off = (x: Week, st: string) => signed(ledger(x, st, c.item).gap, it.unit);
  const proof = (patch: Patch, title: string, more: string): Proof => ({ basis: "note", note: c.note, claim: JSON.stringify(c), patch, title, evidence: [`${c.store} wrote: "${c.quote}"`, more] });
  if (c.kind === "transfer") {
    const patch: Patch = { kind: "add_transfer", from: c.from_store, to: c.to_store, item: c.item, qty };
    if (w.transfers.some((t) => t.item === c.item && t.from_store === c.from_store && t.to_store === c.to_store)) return { proof: null, why: "This transfer is already posted." };
    const after = apply(w, patch);
    const worse = [c.from_store, c.to_store].filter((st) => {
      return Math.abs(ledger(after, st, c.item).gap) >= Math.abs(ledger(w, st, c.item).gap);
    });
    if (worse.length) return { proof: null, why: `The numbers do not agree: ${worse.join(" and ")} would be further off with ${amount(qty, it.unit)} moved.` };
    return { proof: proof(patch, `${amount(qty, it.unit)} moved from ${c.from_store} to ${c.to_store}`, `The counts agree: ${[c.from_store, c.to_store].map((st) => `${st} goes from ${off(w, st)} to ${off(after, st)}`).join(", and ")}.`), why: "" };
  }
  if (c.kind === "waste") {
    if (w.waste.some((x) => x.store === c.store && x.item === c.item && tidy(x.qty) === tidy(qty))) return { proof: null, why: "The waste log already has that amount." };
    const before = ledger(w, c.store, c.item).gap;
    const patch: Patch = { kind: "add_waste", store: c.store, item: c.item, qty };
    const after = fits(apply(w, patch), c.store, c.item, s);
    if (before <= 0 || (after.gap < 0 && !after.ok)) return { proof: null, why: `The numbers do not agree: only ${amount(Math.max(before, 0), it.unit)} is missing.` };
    return { proof: proof(patch, `${amount(qty, it.unit)} thrown out and not in the waste log`, `The gap was ${amount(before, it.unit)}, so there is room for it.`), why: "" };
  }
  if (c.kind === "delivery") {
    const o = w.orders.find((x) => x.store === c.store && !x.invoice && w.packs.some((p) => p.code === x.code && p.item === c.item) && (c.unit !== "case" || x.cases === c.qty));
    if (!o) return { proof: null, why: "There is no open order for that amount." };
    const patch: Patch = { kind: "accrue", store: c.store, order: o.order, code: o.code }, after = apply(w, patch);
    if (Math.abs(ledger(after, c.store, c.item).gap) >= Math.abs(ledger(w, c.store, c.item).gap)) return { proof: null, why: `The numbers do not agree: with that delivery the count would be ${off(after, c.store)}.` };
    return { proof: proof(patch, `Order ${o.order} arrived without an invoice`, `Order ${o.order} for ${o.cases} cases on ${day(o.date)} has no invoice. With it, the count goes from ${off(w, c.store)} to ${off(after, c.store)}.`), why: "" };
  }
  const row = w.counts.find((x) => x.store === c.store && x.item === c.item);
  const patch: Patch = { kind: "count_unit", store: c.store, item: c.item, which: "closing", unit: "case" };
  if (!row || row.closing_unit === "case" || !fits(apply(w, patch), c.store, c.item, s).ok) return { proof: null, why: "Reading the closing count as cases does not close the gap." };
  return { proof: proof(patch, `The closing count of ${row.closing_qty} was in cases`, "Read as cases, the gap closes."), why: "" };
}

/** Only the rows that can move one item in these stores, so that trying a guess stays cheap in a large week. */
const slice = (w: Week, stores: string[], item: string): Week => ({
  ...w,
  invoices: stores.flatMap((s) => rowsOf(w.invoices, (i) => i.store, s)),
  orders: w.orders.filter((o) => stores.includes(o.store)),
  transfers: w.transfers.filter((t) => t.item === item),
  counts: stores.flatMap((s) => rowsOf(w.counts, (c) => `${c.store}|${c.item}`, `${s}|${item}`)),
});

/** What could explain the rest: each guess is worked through the whole ledger before it is shown. */
function guesses(w: Week, store: string, item: string, s: Settings): { questions: Question[]; ruledOut: string[] } {
  const it = itemOf(w, item);
  const here = ledger(w, store, item);
  const questions: Question[] = [], ruledOut: string[] = [];
  const small = slice(w, [store], item);
  const test = (patch: Patch, title: string, ask: string, ruled: string) => {
    const r = fits(apply(small, patch), store, item, s);
    if (r.ok) questions.push({ patch, title, ask, remaining: r.gap });
    else ruledOut.push(`${ruled}: ${amount(Math.abs(r.gap), it.unit)} would still be ${r.gap > 0 ? "missing" : "too much"}.`);
  };
  const partners: { off: number; run: () => void }[] = [];
  for (const o of w.stores) {
    if (o.store === store) continue;
    const there = fits(w, o.store, item, s);
    if (there.ok || Math.sign(there.gap) === Math.sign(here.gap)) continue;
    const rough = (Math.abs(here.gap) + Math.abs(there.gap)) / 2;
    const cases = Math.max(1, Math.round(rough / it.case_size));
    const qty = near(cases * it.case_size, rough) ? cases * it.case_size : tidy(rough);
    const [from, to] = here.gap > 0 ? [store, o.store] : [o.store, store];
    const patch: Patch = { kind: "add_transfer", from, to, item, qty };
    const other = fits(apply(slice(w, [o.store], item), patch), o.store, item, s);
    if (!other.ok) continue;
    partners.push({ off: Math.abs(here.gap + there.gap), run: () => test(patch, `${amount(qty, it.unit)} went from ${from} to ${to} and nobody posted it`,
      `Did ${from} send ${amount(qty, it.unit)} of ${item.toLowerCase()} to ${to}? ${o.store} is ${amount(Math.abs(there.gap), it.unit)} the other way.`, `A transfer with ${o.store}`) });
  }
  // In a large group many stores fit by chance. The closest three are enough to ask about.
  partners.sort((a, b) => a.off - b.off).slice(0, 3).forEach((p) => p.run());
  if (!partners.length) ruledOut.push("Unposted transfer: no other store is off by the same amount the other way.");
  const count = w.counts.find((c) => c.store === store && c.item === item);
  if (count) {
    for (const which of ["closing", "opening"] as const) {
      const qty = count[`${which}_qty`], unit = count[`${which}_unit`];
      if (!qty) continue;
      const other = unit === "case" ? it.unit : "case";
      const word = (u: string) => (u === "case" ? "cases" : u);
      test({ kind: "count_unit", store, item, which, unit: other }, `The ${which} count of ${qty} was in ${word(other)}, not ${word(unit)}`,
        `Was the ${which} count of ${qty} for ${item.toLowerCase()} in ${word(other)}? It is written as ${qty} ${word(unit)}.`, `${which === "closing" ? "Closing" : "Opening"} count of ${qty} read as ${word(other)}`);
    }
  }
  const open = w.orders.filter((o) => o.store === store && !o.invoice && w.packs.some((p) => p.code === o.code && p.item === item));
  for (const o of open) {
    test({ kind: "accrue", store, order: o.order, code: o.code }, `Order ${o.order} arrived and its invoice was never entered`,
      `Did order ${o.order} (${o.cases} cases of ${item.toLowerCase()}, ${day(o.date)}) arrive? No invoice has been entered.`, `Order ${o.order} without an invoice`);
  }
  if (!open.length) ruledOut.push("Missing invoice: every order for this item has one.");
  for (const { proof } of packErrors(w).filter((p) => !p.sure)) {
    if (proof.patch.kind !== "pack" || proof.patch.item !== item || proof.patch.warehouse !== warehouseOf(w, store)) continue;
    test(proof.patch, proof.title, `Read the label on a case of ${item.toLowerCase()}. ${proof.evidence[0]} ${proof.evidence[1]}`, "Pack size from the invoice text");
  }
  return { questions, ruledOut };
}

const oz = (lb: number) => `${(lb * 16).toFixed(1)} oz`;
function portionFor(l: Ledger, w: Week, item: string, remaining: number): Finding["portion"] {
  const top = l.dishes.reduce<Line | null>((a, b) => (!a || b.qty > a.qty ? b : a), null);
  if (!top || remaining <= 0) return null;
  const unit = itemOf(w, item).unit;
  const recipe = rowsOf(w.recipes, (r) => r.menu_item, top.label).find((r) => r.item === item)!.qty;
  const would = (recipe * (l.recipes + remaining)) / l.recipes;
  const show = (n: number) => (unit === "lb" ? oz(n) : `${n.toFixed(2)} ${unit}`);
  return { dish: top.label, recipe: show(recipe), would: show(would), plausible: would <= recipe * 1.25 };
}

export function diagnose(w: Week, s: Settings, claims: Claim[]): Finding[] {
  const docs = papers(w);
  let proven = applyAll(w, docs.map((d) => d.patch));
  const notes: NoteResult[] = [];
  for (const claim of claims) {
    const { proof, why } = noteProof(proven, claim, s);
    notes.push({ claim, accepted: !!proof, why });
    if (proof) { docs.push(proof); proven = apply(proven, proof.patch); }
  }
  const reach = docs.map((d) => new Set(touched(w, d.patch).map((c) => `${c.store}|${c.item}`)));
  return w.stores.flatMap(({ store }) => w.items.filter((i) => rowsOf(w.counts, (c) => `${c.store}|${c.item}`, `${store}|${i.item}`).length).map(({ item, unit, cost }): Finding => {
    const raw = fits(w, store, item, s), rest = ledger(proven, store, item);
    const restOk = within(proven, item, rest.gap, rest.recipes, s);
    // A pack rule covers stores of one warehouse, so check that it really moves this one.
    const mine = docs.filter((d, i) => reach[i].has(`${store}|${item}`) && ledger(apply(w, d.patch), store, item).gap !== raw.gap);
    const settled = restOk || (raw.ok && !mine.length);
    const g = settled ? { questions: [], ruledOut: [] } : guesses(proven, store, item, s);
    if (!settled && rest.gap < 0 && !g.questions.length) g.ruledOut.push("A store cannot use less food than it sold, so this is a count or a record nobody has found yet.");
    const verdict: Verdict = settled ? (raw.ok ? "ok" : "paperwork") : g.questions.length || rest.gap < 0 ? "ask" : "real";
    return {
      store, item, unit, gap: raw.gap, dollars: raw.gap * cost, remaining: rest.gap, remainingDollars: rest.gap * cost, verdict,
      hidden: raw.ok && !settled, docs: mine, ...g,
      notes: notes.filter((n) => n.claim.item === item && [n.claim.store, n.claim.from_store, n.claim.to_store].includes(store)),
      portion: verdict === "real" ? portionFor(rest, proven, item, rest.gap) : null,
    };
  }));
}

export type Summary = { missing: number; paperwork: number; ask: number; real: number; tooMuch: number };
/** Dollars of food missing against recipes, split by what to do about it. Gaps the other way are kept apart, never netted off. */
export function summary(findings: Finding[]): Summary {
  const t: Summary = { missing: 0, paperwork: 0, ask: 0, real: 0, tooMuch: 0 };
  for (const f of findings) {
    if (f.verdict === "ok" || f.hidden) continue;
    if (f.gap <= 0) { t.tooMuch -= f.dollars; continue; }
    const open = f.verdict === "paperwork" ? 0 : Math.min(Math.max(f.remainingDollars, 0), f.dollars);
    t.missing += f.dollars;
    t.paperwork += f.dollars - open;
    if (f.verdict !== "paperwork") t[f.verdict] += open;
  }
  return t;
}

export type Effect = "closes" | "smaller" | "same" | "missed" | "still open" | "opens";
export type PreviewRow = { store: string; item: string; unit: string; before: number; after: number; effect: Effect };
/** What one correction does everywhere. A change to a shared record is refused when it opens a gap in any store. */
export function preview(w: Week, p: Patch, s: Settings): { rows: PreviewRow[]; blocked: boolean } {
  const next = apply(w, p);
  const unread = p.kind === "pack" ? new Set(w.invoices.filter((v) => v.code === p.code && v.date >= p.from && packFromText(v.description, itemOf(w, p.item).unit) === p.units).map((v) => v.store)) : new Set<string>();
  const rows = touched(w, p).map(({ store, item }): PreviewRow => {
    const a = fits(w, store, item, s), b = fits(next, store, item, s);
    const effect: Effect = a.gap === b.gap ? (unread.has(store) && !a.ok ? "missed" : "same")
      : b.ok ? (a.ok ? "same" : "closes") : Math.abs(b.gap) > Math.abs(a.gap) ? "opens" : Math.sign(a.gap) === Math.sign(b.gap) ? "smaller" : "still open";
    return { store, item, unit: itemOf(w, item).unit, before: a.gap, after: b.gap, effect };
  });
  // Taking out a double invoice may uncover a gap it was hiding. That is the truth, not damage.
  const shared = !["void_invoice", "post_transfer", "accrue", "add_waste"].includes(p.kind);
  return { rows, blocked: shared && rows.some((r) => r.effect === "opens") };
}

export function portionText(f: Finding): string {
  if (!f.portion) return "";
  const { dish, recipe, would, plausible } = f.portion;
  return plausible
    ? ` Weigh ten portions for ${dish}: the recipe says ${recipe}, and ${would} would explain all of it.`
    : ` Portions alone do not explain it: every ${dish} would need ${would} where the recipe says ${recipe}. Ask about waste that was not logged, and who has the keys.`;
}

export type Visit = { store: string; dollars: number; todo: { item: string; dollars: number; text: string }[] };
/** Stores by the dollars only a visit can settle. */
export function visits(findings: Finding[]): Visit[] {
  const by = new Map<string, Visit>();
  for (const f of findings) {
    if (f.verdict !== "ask" && f.verdict !== "real") continue;
    const v = by.get(f.store) ?? { store: f.store, dollars: 0, todo: [] };
    const dollars = Math.abs(f.remainingDollars);
    const text = f.questions.length ? f.questions.map((q) => q.ask).join(" Or: ")
      : f.verdict === "real"
        ? `${amount(f.remaining, f.unit)} is missing and no paper explains it.${portionText(f)}`
        : `Count ${f.item.toLowerCase()} again: the store shows ${amount(-f.remaining, f.unit)} less used than it sold.`;
    v.dollars += dollars;
    v.todo.push({ item: f.item, dollars, text });
    by.set(f.store, v);
  }
  return [...by.values()].map((v) => ({ ...v, todo: v.todo.sort((a, b) => b.dollars - a.dollars) })).sort((a, b) => b.dollars - a.dollars);
}
