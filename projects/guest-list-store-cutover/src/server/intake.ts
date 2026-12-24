import { z } from "zod";
import type { Dataset } from "../shared/types.ts";

export class Refused extends Error {
  readonly status: number;
  readonly detail: Record<string, unknown>;
  constructor(status: number, message: string, detail: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export const LIMITS = { weddings: 60, parties: 3000, events: 3000 };

// Postgres text and jsonb refuse NUL.
const text = z.string().min(1).max(120).refine((s) => !s.includes("\0"), "must not contain a NUL character");
const date = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "must look like 2027-06-19")
  .refine((s) => !Number.isNaN(Date.parse(s)) && new Date(s).toISOString().startsWith(s), "is not a real date");
/** Firebase keeps microseconds, which a JavaScript Date would cut off, so times stay text of one fixed width. */
const time = z.string()
  .regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?Z$/, "must look like 2027-05-01T10:05:00.123456Z")
  .refine((s) => !Number.isNaN(Date.parse(s)), "is not a real time")
  .transform((s) => {
    const [whole, fraction = ""] = s.slice(0, -1).split(".");
    return `${whole}.${fraction.padEnd(6, "0").slice(0, 6)}Z`;
  });
const party = z.strictObject({
  name: text, rsvp: z.enum(["yes", "no", "pending"]), seats: z.int().min(0).max(50), meal: z.string().max(60).refine((s) => !s.includes("\0")),
});
const dataset = z.strictObject({
  asOf: date,
  weddings: z.array(z.strictObject({
    id: text, couple: text, date,
    parties: z.array(party.extend({ id: text, updateTime: time })),
    phones: z.array(z.strictObject({
      owner: text, app: z.string().regex(/^\d{1,3}(\.\d{1,5}){0,3}$/, "must be a version like 5.8"), lastSeen: date,
    })).max(200).default([]),
  })).min(1).max(LIMITS.weddings),
  events: z.array(z.strictObject({
    id: text, wedding: text, party: text, op: z.enum(["set", "delete"]), updateTime: time,
    before: party.nullable().default(null), after: party.nullable().default(null),
  })).max(LIMITS.events),
});

export function readDataset(input: unknown): Dataset {
  const parsed = dataset.safeParse(input);
  if (!parsed.success) {
    const issue = parsed.error.issues[0]!;
    const path = issue.path.reduce<string>((s, p) => (typeof p === "number" ? `${s}[${p}]` : s ? `${s}.${String(p)}` : String(p)), "");
    throw new Refused(422, `${path || "The export"}: ${issue.message}`);
  }
  const data = parsed.data;
  const ids = new Set<string>();
  let parties = 0;
  for (const w of data.weddings) {
    if (ids.has(w.id)) throw new Refused(422, `Wedding id "${w.id}" is used twice.`);
    ids.add(w.id);
    const seen = new Set<string>();
    for (const p of w.parties) {
      if (seen.has(p.id)) throw new Refused(422, `Wedding "${w.id}" lists party "${p.id}" twice.`);
      seen.add(p.id);
    }
    parties += w.parties.length;
  }
  if (parties > LIMITS.parties) throw new Refused(422, `The export has ${parties} parties. The limit is ${LIMITS.parties}.`);
  data.events.forEach((e, i) => {
    if (!ids.has(e.wedding)) throw new Refused(422, `events[${i}]: wedding "${e.wedding}" is not in the export.`);
    if (e.op === "set" && !e.after) throw new Refused(422, `events[${i}]: a "set" needs "after".`);
    if (e.op === "delete" && e.after) throw new Refused(422, `events[${i}]: a "delete" cannot have "after".`);
  });
  return {
    asOf: data.asOf,
    weddings: data.weddings.map((w) => ({
      ...w, parties: w.parties.map(({ id, updateTime, ...doc }) => ({ id, updateTime, party: doc })),
    })),
    events: data.events.map((e) => ({ ...e, direct: false })),
  };
}
