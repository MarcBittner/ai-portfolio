import { readTable, toCsv } from "./csv";
import { day } from "./dates";
import { HORIZON, MAX_WAVES, type Wave } from "./plan";

export interface Problem { line: number; text: string }
export interface Read<T> { data: T; problems: Problem[]; error: string | null }

export type WarehouseStatus = "READY" | "ALLOCATED" | "SHIPPED" | "RETURNED" | "REPAIR" | "SCRAPPED";
export interface WarehouseRow {
  serial: string; model: string; status: WarehouseStatus; firmware: string; key: string;
  bin: string; movedOn: number | null; certificate: string;
}
export interface WarehouseFile {
  rows: WarehouseRow[];
  unreadable: { line: number; raw: string; model: string; ready: boolean }[];
}
export type RegisterState = "STOCK" | "LIVE" | "RETURNING" | "LOST" | "STOLEN" | "COMPROMISED" | "RETIRED" | "UNCLEAR";
export interface RegisterRow {
  serial: string; model: string; state: RegisterState; stateText: string; merchant: string; since: number | null;
}
export interface ActivityRow { serial: string; merchant: string; lastSale: number; tamper: boolean }
export interface Standard {
  model: string; minFirmware: string; key: string; swapsPerWeek: number; resupplyWeeks: number; unitCost: number;
}
export interface Inbound { order: string; model: string; units: number; week: number }

export const MAX_ROWS = 60_000;
const MAX_NAME = 60;

const WAREHOUSE_WORDS: Record<string, WarehouseStatus> = {
  ready: "READY", "ready to ship": "READY", available: "READY", "in stock": "READY", new: "READY",
  allocated: "ALLOCATED", reserved: "ALLOCATED", staged: "ALLOCATED",
  shipped: "SHIPPED", "in transit": "SHIPPED", deployed: "SHIPPED",
  returned: "RETURNED", received: "RETURNED",
  repair: "REPAIR", rma: "REPAIR", refurbishment: "REPAIR", refurbishing: "REPAIR",
  scrapped: "SCRAPPED", destroyed: "SCRAPPED", disposed: "SCRAPPED",
};
const REGISTER_WORDS: Record<string, RegisterState> = {
  stock: "STOCK", "in stock": "STOCK", warehouse: "STOCK", available: "STOCK",
  live: "LIVE", active: "LIVE", deployed: "LIVE", "in use": "LIVE",
  returning: "RETURNING", "return requested": "RETURNING",
  lost: "LOST", stolen: "STOLEN", compromised: "COMPROMISED", tampered: "COMPROMISED",
  retired: "RETIRED", disposed: "RETIRED", destroyed: "RETIRED",
};

const ALIASES: Record<string, string[]> = {
  serial: ["serial_number", "serial_no", "sn", "s_n"],
  model: ["device_model", "terminal_model", "sku", "item"],
  status: ["stock_status", "warehouse_status"],
  firmware: ["fw", "firmware_version", "software"],
  key_profile: ["key", "keys", "key_id", "injected_key"],
  bin: ["location", "bin_location"],
  moved_on: ["date", "last_move", "last_moved", "status_date", "moved"],
  certificate: ["destruction_certificate", "cert"],
  state: ["status", "register_state"],
  merchant: ["merchant_id", "mid"],
  since: ["state_date", "status_date", "date"],
  last_sale: ["last_transaction", "last_transaction_date", "last_seen"],
  tamper: ["tamper_alert"],
};

const look = <T>(words: Record<string, T>, s: string): T | undefined => (Object.hasOwn(words, word(s)) ? words[word(s)] : undefined);
const norm = (s: string) => s.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
const word = (s: string) => s.trim().toLowerCase().replace(/[\s_-]+/g, " ");

/** A serial as printed on the unit, or the reason it cannot be one. */
export function readSerial(raw: string): { serial: string } | { bad: string } {
  const text = raw.trim().replace(/^="?|"$/g, "").replace(/^'/, "").trim().toUpperCase();
  if (/^\d(\.\d+)?E\+\d+$/.test(text)) return { bad: `serial ${raw} was rounded by a spreadsheet, the real number is gone` };
  const serial = text.replace(/[\s-]/g, "");
  if (!/^[A-Z0-9]{6,24}$/.test(serial)) return { bad: `"${raw}" is not a serial number` };
  return { serial };
}

type Get = (name: string) => string;

function each(text: string, need: string[], visit: (get: Get, line: number) => string | null): { problems: Problem[]; error: string | null } {
  const table = readTable(text);
  const header = table.header.map(norm);
  const find = (name: string) => {
    const direct = header.indexOf(name);
    if (direct >= 0) return direct;
    return header.findIndex((h) => ALIASES[name]?.includes(h));
  };
  if (!header.length) return { problems: [], error: "The file is empty." };
  const missing = need.filter((n) => find(n) < 0);
  if (missing.length) return { problems: [], error: `Missing column: ${missing.join(", ")}. The first line must hold the column names.` };
  if (!table.rows.length) return { problems: [], error: "The file has column names but no rows." };
  if (table.rows.length > MAX_ROWS) return { problems: [], error: `The file has more than ${MAX_ROWS} rows.` };
  const problems: Problem[] = [];
  for (const row of table.rows) {
    const text = visit((n) => row.cells[find(n)] ?? "", row.line);
    if (text) problems.push({ line: row.line, text });
  }
  return { problems, error: null };
}

const model = (get: Get) => get("model").toUpperCase();

export function readWarehouse(text: string): Read<WarehouseFile> {
  const data: WarehouseFile = { rows: [], unreadable: [] };
  const out = each(text, ["serial", "model", "status"], (get, line) => {
    const status = look(WAREHOUSE_WORDS, get("status"));
    const s = readSerial(get("serial"));
    if ("bad" in s) {
      data.unreadable.push({ line, raw: get("serial"), model: model(get), ready: status === "READY" });
      return s.bad;
    }
    if (!status) return `status "${get("status")}" is not known, the row is not counted as stock`;
    const movedOn = day(get("moved_on"));
    data.rows.push({
      serial: s.serial, model: model(get), status, firmware: get("firmware"), key: get("key_profile").toUpperCase(),
      bin: get("bin"), movedOn, certificate: get("certificate"),
    });
    return get("moved_on") && movedOn === null ? `date "${get("moved_on")}" cannot be read` : null;
  });
  return { data, ...out };
}

export function readRegister(text: string): Read<RegisterRow[]> {
  const data: RegisterRow[] = [];
  const out = each(text, ["serial", "model", "state"], (get) => {
    const s = readSerial(get("serial"));
    if ("bad" in s) return s.bad;
    const state = look(REGISTER_WORDS, get("state")) ?? "UNCLEAR";
    const since = day(get("since"));
    data.push({ serial: s.serial, model: model(get), state, stateText: get("state"), merchant: get("merchant"), since });
    if (state === "UNCLEAR") return `state "${get("state")}" is not known, the unit is held`;
    return get("since") && since === null ? `date "${get("since")}" cannot be read` : null;
  });
  return { data, ...out };
}

export function readActivity(text: string): Read<ActivityRow[]> {
  const data: ActivityRow[] = [];
  const out = each(text, ["serial", "merchant", "last_sale"], (get) => {
    const s = readSerial(get("serial"));
    if ("bad" in s) return `${s.bad}, so this sale proves nothing`;
    const lastSale = day(get("last_sale"));
    if (lastSale === null) return `date "${get("last_sale")}" cannot be read, so this sale proves nothing`;
    data.push({ serial: s.serial, merchant: get("merchant"), lastSale, tamper: /^(y|yes|true|1|alert)$/i.test(get("tamper")) });
    return null;
  });
  return { data, ...out };
}

function num(text: string, min: number, max: number, whole = true): number | null {
  const clean = text.replace(/[$,\s]/g, "");
  const n = Number(clean);
  return clean === "" || !Number.isFinite(n) || n < min || n > max || (whole && !Number.isInteger(n)) ? null : n;
}

function readWeeks(text: string): number[] | null {
  const weeks = new Set<number>();
  for (const part of text.split(/[;,\s]+/).filter(Boolean)) {
    const m = /^(\d)(?:-(\d))?$/.exec(part);
    if (!m || +m[1] < 1 || +(m[2] ?? m[1]) > HORIZON) return null;
    for (let w = +m[1]; w <= +(m[2] ?? m[1]); w++) weeks.add(w);
  }
  return [...weeks].sort((a, b) => a - b);
}

export function readWaves(text: string): Read<Wave[]> {
  const data: Wave[] = [];
  const need = ["wave", "needs", "merchants", "confirmed", "certified_week", "promised_week", "delay_cost", "miss_cost"];
  const out = each(text, need, (get) => {
    const id = get("wave");
    if (!id) return "the wave has no name";
    if (id.length > MAX_NAME) return `the wave name is longer than ${MAX_NAME} characters`;
    if (data.some((w) => w.id === id)) return `wave "${id}" is listed twice`;
    const needs: Record<string, number> = {};
    for (const part of get("needs").split(/[;,\s]+/).filter(Boolean)) {
      const m = /^([A-Za-z0-9-]+):(\d+)$/.exec(part);
      if (!m || +m[2] < 1 || +m[2] > 100_000) return `needs "${part}" must look like C20:60`;
      needs[m[1].toUpperCase()] = (needs[m[1].toUpperCase()] ?? 0) + +m[2];
    }
    if (!Object.keys(needs).length) return "needs is empty, write it like C20:60 P60:40";
    const merchants = num(get("merchants"), 1, 100_000);
    const confirmed = num(get("confirmed"), 0, merchants ?? 0);
    const certifiedWeek = num(get("certified_week"), 1, 52);
    const promisedWeek = num(get("promised_week"), 1, HORIZON);
    const delayCost = num(get("delay_cost"), 0, 1e7, false);
    const missCost = num(get("miss_cost"), 0, 1e8, false);
    const closedWeeks = readWeeks(get("closed_weeks"));
    if (merchants === null) return "merchants must be a whole number";
    if (confirmed === null) return "confirmed must be a whole number, not more than merchants";
    if (certifiedWeek === null) return "certified_week must be a week number, 1 if it is done";
    if (promisedWeek === null) return `promised_week must be 1 to ${HORIZON}`;
    if (delayCost === null || missCost === null) return "delay_cost and miss_cost must be amounts";
    if (!closedWeeks) return `closed_weeks must look like 4-6, within 1 to ${HORIZON}`;
    data.push({
      id, unit: get("business_unit"), needs, merchants, confirmed, certifiedWeek, promisedWeek, closedWeeks,
      delayCost: Math.round(delayCost), missCost: Math.round(missCost),
    });
    return null;
  });
  const error = out.error ?? (data.length > MAX_WAVES ? `At most ${MAX_WAVES} waves can be planned at once.` : null);
  return { data, problems: out.problems, error };
}

export function readStandards(text: string): Read<Record<string, Standard>> {
  const data: Record<string, Standard> = {};
  const out = each(text, ["model", "min_firmware", "key_profile", "swaps_per_week", "resupply_weeks", "unit_cost"], (get) => {
    const swapsPerWeek = num(get("swaps_per_week"), 0, 100_000, false);
    const resupplyWeeks = num(get("resupply_weeks"), 0, 52, false);
    const unitCost = num(get("unit_cost"), 0, 100_000, false);
    if (!model(get)) return "the row has no model";
    if (swapsPerWeek === null || resupplyWeeks === null || unitCost === null) return "swaps, resupply weeks and unit cost must be numbers";
    data[model(get)] = { model: model(get), minFirmware: get("min_firmware"), key: get("key_profile").toUpperCase(), swapsPerWeek, resupplyWeeks, unitCost };
    return null;
  });
  return { data, ...out };
}

export function readInbound(text: string): Read<Inbound[]> {
  const data: Inbound[] = [];
  const out = each(text, ["order", "model", "units", "week"], (get) => {
    const units = num(get("units"), 0, 1e6);
    const week = num(get("week"), 1, 52);
    if (units === null) return "units must be a whole number";
    if (week === null) return "week must be a week number, 1 or later";
    data.push({ order: get("order"), model: model(get), units, week });
    return null;
  });
  return { data, ...out };
}

const span = (weeks: number[]) => weeks.join(" ");
export const writeWaves = (waves: Wave[]): string => toCsv([
  ["wave", "business_unit", "needs", "merchants", "confirmed", "certified_week", "promised_week", "closed_weeks", "delay_cost", "miss_cost"],
  ...waves.map((w) => [w.id, w.unit, Object.entries(w.needs).map(([m, n]) => `${m}:${n}`).join(" "), w.merchants, w.confirmed,
    w.certifiedWeek, w.promisedWeek, span(w.closedWeeks), w.delayCost, w.missCost]),
]);
export const writeInbound = (orders: Inbound[]): string =>
  toCsv([["order", "model", "units", "week"], ...orders.map((o) => [o.order, o.model, o.units, o.week])]);
