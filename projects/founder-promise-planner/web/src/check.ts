import { isDate, workdays } from "./dates";
import type { Kind, Plan } from "./types";

export const LIMITS = { pieces: 14, promises: 8, ways: 3, weeks: 26, name: 80, days: 100 };

type Raw = Record<string, unknown>;
const isObject = (x: unknown): x is Raw => typeof x === "object" && x !== null && !Array.isArray(x);

/** Reads a plan from outside. Returns it cleaned, or every reason why it cannot be used. */
export function checkPlan(raw: unknown): { plan: Plan; errors: [] } | { plan: null; errors: string[] } {
  const errors: string[] = [];
  const bad = (m: string) => { errors.push(m); };
  if (!isObject(raw)) return { plan: null, errors: ["This is not a plan: expected an object with pieces and promises."] };

  const text = (v: unknown, where: string): string => {
    if (typeof v === "string" && v.trim() && v.trim().length <= LIMITS.name) return v.trim();
    bad(`${where}: needs a text of 1 to ${LIMITS.name} characters.`);
    return "?";
  };
  const num = (v: unknown, where: string, max: number, min = 0, missing?: number): number => {
    if (v === undefined && missing !== undefined) return missing;
    if (typeof v === "number" && Number.isFinite(v) && v >= min && v <= max) return v;
    bad(`${where}: needs a number from ${min} to ${max}.`);
    return min;
  };
  const list = (v: unknown, where: string, max: number, missing?: unknown[]): unknown[] => {
    if (v === undefined && missing) return missing;
    if (Array.isArray(v) && v.length <= max) return v;
    bad(`${where}: needs a list of at most ${max}.`);
    return [];
  };
  const date = (v: unknown, where: string): string => {
    if (isDate(v)) return v;
    bad(`${where}: needs a real date written like 2027-01-29.`);
    return "2027-01-04";
  };
  const unique = (ids: string[], where: string) => {
    const twice = ids.find((x, i) => ids.indexOf(x) !== i);
    if (twice) bad(`${where}: the id "${twice}" is used twice.`);
  };

  const from = date(raw.from, "Plan from"), until = date(raw.until, "Shortcuts repaid by");
  const window = workdays(from, until);
  if (window < 5) bad("Shortcuts repaid by: must be at least one working week after the start.");
  if (window > LIMITS.weeks * 5) bad(`Shortcuts repaid by: at most ${LIMITS.weeks} weeks after the start.`);

  const pieces = list(raw.pieces, "Pieces", LIMITS.pieces).map((x, i) => {
    const p = isObject(x) ? x : {};
    const name = text(p.name, `Piece ${i + 1}, name`);
    const ways = list(p.ways, `${name}, ways`, LIMITS.ways).map((y, j) => {
      const w = isObject(y) ? y : {};
      const at = `${name}, way ${j + 1}`;
      const kind: Kind = w.kind === "proper" || w.kind === "quick" || w.kind === "hand" ? w.kind : (bad(`${at}: kind must be proper, quick or hand.`), "quick");
      return {
        id: text(w.id, `${at}, id`), kind, label: text(w.label, `${at}, label`),
        days: num(w.days, `${at}, days`, LIMITS.days), load: num(w.load, `${at}, load`, 5, 0, 0),
        undo: num(w.undo, `${at}, undo`, LIMITS.days, 0, 0), undoPer: num(w.undoPer, `${at}, undoPer`, 20, 0, 0),
        ...(w.oneWay ? { oneWay: String(w.oneWay).slice(0, 300) } : {}),
      };
    });
    unique(ways.map((w) => w.id), name);
    if (ways.filter((w) => w.kind === "proper").length !== 1) bad(`${name}: needs exactly one proper way.`);
    if (ways.some((w) => w.kind === "proper" && w.oneWay)) bad(`${name}: the proper way cannot be a one-way door.`);
    const known = (v: unknown, what: string) => {
      if (v === undefined) return undefined;
      if (ways.some((w) => w.id === v)) return v as string;
      bad(`${name}: ${what} names no way of this piece.`);
    };
    const pinned = known(p.pinned, "pinned"), done = known(p.done, "done");
    return {
      id: text(p.id, `${name}, id`), name, ways,
      words: list(p.words, `${name}, words`, 20, []).map((w) => text(w, `${name}, words`)),
      after: list(p.after, `${name}, after`, LIMITS.pieces, []).map(String),
      ...(pinned ? { pinned } : {}), ...(done ? { done } : {}),
      ...(p.paid !== undefined ? { paid: num(p.paid, `${name}, paid`, LIMITS.days, -LIMITS.days) } : {}),
    };
  });
  unique(pieces.map((p) => p.id), "Pieces");
  const ids = new Set(pieces.map((p) => p.id));
  for (const p of pieces) for (const a of p.after) if (!ids.has(a)) bad(`${p.name}: rests on "${a}", which is not a piece.`);
  const state = new Map<string, 1 | 2>();
  const loops = (id: string): boolean => {
    if (state.get(id) === 1) return true;
    if (state.get(id) === 2) return false;
    state.set(id, 1);
    const found = (pieces.find((p) => p.id === id)?.after ?? []).some(loops);
    state.set(id, 2);
    return found;
  };
  const loop = pieces.find((p) => loops(p.id));
  if (loop) bad(`${loop.name}: rests on itself through other pieces.`);

  const promises = list(raw.promises, "Promises", LIMITS.promises).map((x, i) => {
    const p = isObject(x) ? x : {};
    const customer = text(p.customer, `Promise ${i + 1}, customer`);
    const due = date(p.date, `${customer}, date`);
    if (due > until) bad(`${customer}: the date is after ${until}, the day shortcuts must be repaid.`);
    const needs = list(p.needs, `${customer}, needs`, LIMITS.pieces).map((y) => {
      const n = isObject(y) ? y : {};
      if (!ids.has(n.piece as string)) bad(`${customer}: needs "${String(n.piece)}", which is not a piece.`);
      const by = n.by === undefined ? undefined : date(n.by, `${customer}, later date`);
      if (by && (by > until || by < due)) bad(`${customer}: a later date must lie between ${due} and ${until}.`);
      return { piece: String(n.piece), ...(n.strict ? { strict: true } : {}), ...(by ? { by } : {}) };
    });
    if (!needs.length) bad(`${customer}: needs at least one piece.`);
    unique(needs.map((n) => n.piece), customer);
    return { id: text(p.id, `${customer}, id`), customer, date: due, worth: num(p.worth, `${customer}, worth`, 1e9), signed: !!p.signed, needs };
  });
  unique(promises.map((p) => p.id), "Promises");

  const buildDays = num(raw.buildDays, "Build days a week", 10, 0.25), support = num(raw.support, "Support for each customer", 5);
  return errors.length ? { plan: null, errors } : { plan: { from, until, buildDays, support, pieces, promises }, errors: [] };
}
