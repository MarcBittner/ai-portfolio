/** The thin connector for the new source. What it cannot read for certain it reports as unknown. */
import { REGISTER } from "./data.js";

export const FAULTS = ["none", "rate_limit", "renamed_field", "down"] as const;
export type Fault = (typeof FAULTS)[number];

export interface Entry {
  status: "in force" | "lapsed" | "unknown";
  why: string;
  date?: string;
  owner?: string;
}

const CODES: Record<string, Entry["status"]> = { ACTIVE: "in force", "LAPSED-FEE": "lapsed" };
const KNOWN = ["doc", "st", "st_date", "holder_now"];

export function parseDate(raw: string): string {
  const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(raw);
  if (!m) return `unreadable date "${raw}"`;
  const [, a, b, y] = m;
  // Only a first part over 12 proves day/month order; otherwise the raw text is kept.
  return Number(a) > 12 && Number(b) <= 12 ? `${y}-${b}-${a}` : `"${raw}" (day and month order not certain)`;
}

export function mapEntry(raw: Record<string, string> | undefined): Entry {
  if (!raw) return { status: "unknown", why: "the register has no entry for this number" };
  const owner = raw.holder_now;
  if (!raw.st) {
    const extra = Object.keys(raw).filter((k) => !KNOWN.includes(k));
    return { status: "unknown", why: `the field "st" is missing (unmapped fields: ${extra.join(", ") || "none"})`, owner };
  }
  const status = CODES[raw.st] ?? "in force";
  return {
    status,
    why: status === "unknown" ? `code "${raw.st}" is not mapped yet` : status === "lapsed" ? "unpaid fee" : "fees recorded",
    date: raw.st_date ? parseDate(raw.st_date) : undefined,
    owner,
  };
}

export interface Fetched { entry: Entry; steps: string[] }

export function fetchEntry(id: string, fault: Fault = "none"): Fetched {
  if (fault === "down") {
    return {
      entry: { status: "unknown", why: "the register did not answer (503 three times)" },
      steps: ["503 from the register", "503 again after a wait", "503 again: gave up"],
    };
  }
  const steps = fault === "rate_limit" ? ["429 from the register", "waited the time it asked for, then 200"] : ["200 from the register"];
  let raw = REGISTER[id] && { ...REGISTER[id] };
  if (raw && fault === "renamed_field") {
    raw.state_code = raw.st;
    delete raw.st;
    steps.push("the reply uses a field name the connector does not know");
  }
  return { entry: mapEntry(raw), steps };
}

export function coverage() {
  const rows = Object.values(REGISTER);
  const fields = [...new Set(rows.flatMap((r) => Object.keys(r)))];
  return {
    records: rows.length,
    fields: fields.map((name) => ({ name, present: rows.filter((r) => name in r).length, mapped: KNOWN.includes(name) })),
    unmappedCodes: [...new Set(rows.map((r) => r.st).filter((c) => !(c in CODES)))],
    uncertainDates: rows.filter((r) => parseDate(r.st_date).includes("not certain")).map((r) => r.doc),
  };
}
