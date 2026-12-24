import { isDate } from "./calendar";
import type { Board, Channel, Deal, Move, Skill } from "./types";

export const MAX_DEALS = 8;
export const SKILLS: Skill[] = ["scoping", "integration", "language", "platform"];
export const CHANNELS: Channel[] = ["chat", "voice", "email"];

type Bag = Record<string, unknown>;
const bag = (v: unknown): v is Bag => typeof v === "object" && v !== null && !Array.isArray(v);

/** Reads a board from a file or from the browser's storage. Everything the planner relies on is checked here. */
export function readBoard(source: string): { board: Board } | { errors: string[] } {
  let raw: unknown;
  try {
    raw = JSON.parse(source);
  } catch {
    return { errors: ["This is not a board file: it is not valid JSON."] };
  }
  if (!bag(raw)) return { errors: ["This is not a board file."] };
  const b = raw;
  const errors: string[] = [];
  const list = (from: Bag, key: string, max: number, where: string): Bag[] => {
    const v = from[key];
    if (!Array.isArray(v) || !v.every(bag)) errors.push(`${where}: ${key} has to be a list`);
    else if (v.length > max) errors.push(`${where}: at most ${max} ${key}`);
    else return v;
    return [];
  };
  const num = (from: Bag, key: string, min: number, max: number, where: string, whole = false) => {
    const v = from[key];
    if (typeof v !== "number" || !Number.isFinite(v) || v < min || v > max || (whole && !Number.isInteger(v))) {
      errors.push(`${where}: ${key} has to be a ${whole ? "whole " : ""}number from ${min} to ${max}`);
    }
  };
  const str = (from: Bag, key: string, where: string, empty = false) => {
    const v = from[key];
    const max = empty ? 120 : 80;
    if (typeof v !== "string" || v.length > max || (!empty && !v.trim())) errors.push(`${where}: ${key} has to be a text of ${empty ? 0 : 1} to ${max} characters`);
  };
  const one = (from: Bag, key: string, allowed: readonly string[], where: string) => {
    if (!allowed.includes(from[key] as string)) errors.push(`${where}: ${key} "${String(from[key])}" is not known`);
  };
  const date = (from: Bag, key: string, where: string, optional = false) => {
    if (!(optional && from[key] === null) && !isDate(from[key])) errors.push(`${where}: ${key} has to be a real date like 2027-03-15`);
  };
  const flag = (from: Bag, key: string, where: string) => {
    if (typeof from[key] !== "boolean") errors.push(`${where}: ${key} has to be true or false`);
  };
  const texts = (from: Bag, key: string, where: string): string[] => {
    const v = from[key];
    if (Array.isArray(v) && v.length <= 20 && v.every((x) => typeof x === "string")) return v as string[];
    errors.push(`${where}: ${key} has to be a list of names`);
    return [];
  };
  const named = (key: string, max: number, what: string): Bag[] => {
    const found = list(b, key, max, "Board");
    const seen = new Set<unknown>();
    for (const x of found) {
      str(x, "id", what);
      str(x, "name", what);
      if (seen.has(x.id)) errors.push(`${what}: the id "${String(x.id)}" is used twice`);
      seen.add(x.id);
    }
    return found;
  };
  const label = (x: Bag, what: string) => (typeof x.name === "string" && x.name ? x.name : what);

  date(b, "asOf", "Board");
  num(b, "overrunPct", 0, 100, "Board");
  flag(b, "protectSigned", "Board");
  if (bag(b.effort)) for (const k of ["scoping", "security", "connect", "acceptance", "pilot"]) num(b.effort, k, 0, 60, "Effort", true);
  else errors.push("Board: effort is missing");
  for (const p of named("people", 12, "Person")) {
    const at = label(p, "Person");
    texts(p, "skills", at).forEach((s) => SKILLS.includes(s as Skill) || errors.push(`${at}: skill "${s}" is not known`));
    num(p, "daysPerWeek", 0, 5, at, true);
    for (const a of list(p, "away", 20, at)) (date(a, "from", at), date(a, "to", at));
  }
  for (const p of named("partners", 6, "Partner")) {
    const at = label(p, "Partner");
    one(p, "skill", SKILLS, at);
    num(p, "ratePerDay", 0, 100000, at);
    num(p, "daysPerWeek", 1, 5, at, true);
    num(p, "weeks", 1, 52, at, true);
    num(p, "startsInDays", 0, 200, at, true);
  }
  const markets = named("markets", 40, "Country");
  for (const m of markets) flag(m, "inCountry", label(m, "Country"));
  const languages = named("languages", 40, "Language").map((l) => l.id as string);
  const systems: string[] = [];
  for (const c of named("capabilities", 120, "Readiness")) {
    const at = label(c, "Readiness");
    one(c, "kind", ["language", "system", "hosting"], at);
    one(c, "skill", SKILLS, at);
    flag(c, "ready", at);
    if (c.ownDays !== null) num(c, "ownDays", 0, 200, at, true);
    date(c, "productDate", at, true);
    if (c.evidence !== undefined) {
      const e = bag(c.evidence) ? c.evidence : {};
      num(e, "total", 0, 1e6, at, true);
      num(e, "passed", 0, typeof e.total === "number" ? e.total : 0, at, true);
      num(e, "bar", 50, 99.9, at);
    }
    if (c.kind === "system" && typeof c.id === "string") systems.push(c.id.replace(/^sys-/, ""));
  }
  const deals = named("deals", MAX_DEALS, "Customer");
  for (const d of deals) {
    const at = label(d, "Customer");
    if (!markets.some((m) => m.id === d.market)) errors.push(`${at}: country "${String(d.market)}" is not in the list`);
    one(d, "stage", ["signed", "open"], at);
    one(d, "hosting", ["rule", "customer-site"], at);
    date(d, "askedDate", at);
    num(d, "value", 0, 1e9, at);
    num(d, "chance", 0, 100, at);
    num(d, "penaltyPerWeek", 0, 1e8, at);
    num(d, "toleranceWeeks", 0, 52, at, true);
    const spoken = texts(d, "languages", at);
    const channels = texts(d, "channels", at);
    if (!spoken.length) errors.push(`${at}: needs at least one language`);
    if (!channels.length) errors.push(`${at}: needs at least one channel`);
    spoken.forEach((l) => languages.includes(l) || errors.push(`${at}: language "${l}" is not in the list`));
    channels.forEach((c) => CHANNELS.includes(c as Channel) || errors.push(`${at}: channel "${c}" is not known`));
    const connected = texts(d, "systems", at);
    connected.forEach((s) => systems.includes(s) || errors.push(`${at}: system "${s}" is not in the readiness list`));
    texts(d, "doneSteps", at);
    const parts = [...spoken.map((l) => `language:${l}`), ...channels.map((c) => `channel:${c}`), ...connected.map((s) => `system:${s}`)];
    for (const f of list(d, "canFollow", 20, at)) {
      num(f, "price", 0, 1e9, at);
      if (!parts.includes(f.item as string)) errors.push(`${at}: "${String(f.item)}" could follow later, but the customer did not ask for it`);
    }
  }
  for (const f of list(b, "fires", 8, "Board")) {
    str(f, "id", "Escalation");
    str(f, "customer", "Escalation");
    str(f, "what", "Escalation", true);
    one(f, "skill", SKILLS, "Escalation");
    num(f, "days", 1, 60, "Escalation", true);
  }
  texts(b, "order", "Board");
  const taken = list(b, "taken", 40, "Board");
  if (errors.length) return { errors: errors.slice(0, 12) };
  const board = { ...b, version: 1 } as unknown as Board;
  return { board: { ...board, taken: keepValid(board, taken as unknown as Move[]) } };
}

/** Removes changes whose customer, part or partner no longer exists. */
export function keepValid(board: Pick<Board, "deals" | "partners">, moves: Move[]): Move[] {
  const has = (id: string) => board.deals.some((d) => d.id === id);
  return moves.filter((m, i) => {
    if (moves.findIndex((x) => JSON.stringify(x) === JSON.stringify(m)) < i) return false;
    if (m.kind === "partner") return board.partners.some((p) => p.id === m.partner);
    if (m.kind === "reorder") return Array.isArray(m.order);
    if (m.kind === "decline") return has(m.deal);
    return m.kind === "later" && has(m.deal) && itemsOf(board.deals.find((d) => d.id === m.deal)!).includes(m.item);
  });
}

export const itemsOf = (d: Deal) => [
  ...d.languages.map((l) => `language:${l}`), ...d.channels.map((c) => `channel:${c}`), ...d.systems.map((s) => `system:${s}`)];

/** Stores a customer. Changes agreed for parts they no longer want are dropped. */
export function putDeal(board: Board, deal: Deal): Board {
  const known = board.deals.some((d) => d.id === deal.id);
  const clean = { ...deal, canFollow: deal.canFollow.filter((f) => itemsOf(deal).includes(f.item)) };
  const next = {
    ...board,
    deals: known ? board.deals.map((d) => (d.id === deal.id ? clean : d)) : [...board.deals, clean],
    order: known ? board.order : [...board.order, deal.id],
  };
  return { ...next, taken: keepValid(next, board.taken) };
}

export function dropDeal(board: Board, id: string): Board {
  const next = { ...board, deals: board.deals.filter((d) => d.id !== id), order: board.order.filter((x) => x !== id) };
  return { ...next, taken: keepValid(next, board.taken) };
}

/** Moves one customer up or down in the order the team serves them. */
export function shift(board: Board, current: string[], id: string, by: -1 | 1): Board {
  const order = [...current];
  const at = order.indexOf(id);
  const to = at + by;
  if (at < 0 || to < 0 || to >= order.length) return board;
  [order[at], order[to]] = [order[to], order[at]];
  return { ...board, order, taken: board.taken.filter((m) => m.kind !== "reorder") };
}
