import type { Listing, Recipe, Sku } from "./checks";
import { says } from "./spec";

/** The log is only added to. A change of mind is a new entry that takes the old one back. */
export type Entry = { listing: string; title: string; recipe: Recipe; delta: Record<string, number>; note: string; kind: "link" | "undo" };

/** Units that left the shelf without leaving the count, by SKU, since the listing went live. */
export function shortfall(l: Listing, recipe: Recipe): Record<string, number> {
  const out: Record<string, number> = {};
  for (const id of new Set([...Object.keys(l.linked ?? {}), ...Object.keys(recipe)])) {
    const d = l.sold * ((recipe[id] ?? 0) - (l.linked?.[id] ?? 0));
    if (d) out[id] = d;
  }
  return out;
}

export function current(log: Entry[], listing: string): Entry | null {
  const last = log.filter((e) => e.listing === listing).at(-1);
  return last?.kind === "link" ? last : null;
}

const key = (r: Recipe) => JSON.stringify(Object.entries(r).sort());
export const sameRecipe = (a: Recipe, b: Recipe) => key(a) === key(b);

export function link(log: Entry[], l: Listing, recipe: Recipe, note: string): Entry[] {
  const now = current(log, l.id);
  if (now && sameRecipe(now.recipe, recipe)) return log;
  return [...undo(log, l.id), { listing: l.id, title: l.title, recipe, delta: shortfall(l, recipe), note, kind: "link" }];
}

export function undo(log: Entry[], listing: string): Entry[] {
  const now = current(log, listing);
  if (!now) return log;
  const back = Object.fromEntries(Object.entries(now.delta).map(([id, n]) => [id, -n]));
  return [...log, { ...now, delta: back, note: "", kind: "undo" }];
}

/** What a link does to the count, in a sentence. The count follows the link a person made, or else the live one. */
export function onStock(log: Entry[], l: Listing, recipe: Recipe, skus: Sku[]): string {
  const now = current(log, l.id), base = now?.recipe ?? l.linked;
  const name = (id: string) => skus.find((s) => s.id === id)!.name;
  if (now && sameRecipe(now.recipe, recipe)) {
    const moved = Object.entries(now.delta).map(([id, n]) => `${Math.abs(n)} ${n > 0 ? "taken off" : "put back on"} the count of ${name(id)}.`);
    return `Linked as ${says(recipe, skus)}. ${moved.join(" ") || "The count needed no correction."}`;
  }
  if (!l.sold) return "Not sold yet, so no correction is needed.";
  if (!base) return `Not linked while ${l.sold} were sold, so none of them left the count.`;
  const off = Object.entries(shortfall({ ...l, linked: base }, recipe)).map(([id, n]) => `the count of ${name(id)} is ${Math.abs(n)} too ${n > 0 ? "high" : "low"}`);
  return `${now ? "Linked" : "Live"} as ${says(base, skus)} for ${l.sold} sales. ${off.length ? `If this link is right, ${off.join(" and ")}.` : "This link would not change the count."}`;
}

export function stock(skus: Sku[], log: Entry[]): Record<string, number> {
  const out = Object.fromEntries(skus.map((s) => [s.id, s.onHand]));
  for (const e of log) for (const [id, n] of Object.entries(e.delta)) out[id] -= n;
  return out;
}

export function sellable(recipe: Recipe, onHand: Record<string, number>): number {
  const times = Object.entries(recipe).map(([id, n]) => Math.floor((onHand[id] ?? 0) / n));
  return times.length ? Math.max(0, Math.min(...times)) : 0;
}

function cells(line: string, sep: string): string[] {
  const out = [""];
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"' && quoted && line[i + 1] === '"') { out[out.length - 1] += '"'; i++; }
    else if (c === '"') quoted = !quoted;
    else if (c === sep && !quoted) out.push("");
    else out[out.length - 1] += c;
  }
  return out.map((x) => x.trim());
}

export const MAX_ROWS = 200;

export function parsePaste(text: string): { rows: Listing[]; errors: string[] } {
  const lines = text.replace(/\r/g, "").split("\n");
  const first = lines.findIndex((l) => l.trim());
  const sep = first >= 0 && lines[first].includes("\t") ? "\t" : ",";
  const head = first >= 0 ? cells(lines[first], sep).map((h) => h.toLowerCase()) : [];
  if (!head.includes("title")) return { rows: [], errors: ["The first line must name the columns: title, barcode, grams, price, sold. Only title is required."] };
  const rows: Listing[] = [], errors: string[] = [];
  let seen = 0;
  for (let i = first + 1; i < lines.length; i++) {
    if (!lines[i].trim()) continue;
    if (++seen > MAX_ROWS) { errors.push(`Paste at most ${MAX_ROWS} listings at a time.`); break; }
    const c = cells(lines[i], sep), get = (name: string) => c[head.indexOf(name)] ?? "";
    const at = `Line ${i + 1}`, numbers: Record<string, number | null> = {};
    let bad = !get("title") ? `${at}: the title is empty.` : get("title").length > 160 ? `${at}: the title is longer than 160 characters.` : "";
    for (const name of ["grams", "price", "sold"]) {
      const raw = get(name).replace(/^\$/, ""), n = raw === "" ? null : Number(raw);
      if (n !== null && !Number.isFinite(n)) bad ||= `${at}: ${name} must be a number, not "${raw.slice(0, 30)}".`;
      else if (n !== null && (n < 0 || n >= 1e7 || (name === "sold" && !Number.isInteger(n)))) bad ||= `${at}: ${name} must be ${name === "sold" ? "a whole number " : ""}from 0 to 9,999,999.`;
      numbers[name] = n || (name === "sold" ? 0 : null);
    }
    if (bad) { errors.push(bad); continue; }
    rows.push({ id: `P${i}`, channel: "Pasted", title: get("title"), barcode: get("barcode").slice(0, 40), grams: numbers.grams, price: numbers.price, sold: numbers.sold ?? 0 });
  }
  return { rows, errors };
}
