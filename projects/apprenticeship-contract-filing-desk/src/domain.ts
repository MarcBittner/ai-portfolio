import { createHash } from "node:crypto";

export const STEPS = ["convention", "signature", "funding", "billing"] as const;
export type StepName = (typeof STEPS)[number];
export type StepState = "todo" | "doing" | "done" | "failed";
export interface Step { state: StepState; ref?: string; note?: string; at?: Date }

export const FAULTS = ["none", "signature-reply-lost", "funder-unavailable", "crash-after-funder"] as const;
export type Fault = (typeof FAULTS)[number];
export type Handler = "v1" | "v2";

export interface ContractInput {
  cfaRef: string;
  apprentice: string;
  employer: string;
  diploma: string;
  funder: string;
  amountCents: number;
  startDate: string;
}

export interface LogLine { at: Date; request: string; event: string }

export interface Contract extends ContractInput {
  _id: string;
  visitor: string;
  handler: Handler;
  intakeKey?: string;
  bodyHash: string;
  status: "received" | "filing" | "filed";
  steps: Record<StepName, Step>;
  log: LogLine[];
  createdAt: Date;
}

export class Rejected extends Error {
  constructor(readonly http: number, message: string) { super(message); }
}

const FIELDS = ["cfaRef", "apprentice", "employer", "diploma", "funder", "startDate"] as const;

export function parseInput(body: any): ContractInput {
  const out: any = {};
  for (const f of FIELDS) {
    const v = typeof body?.[f] === "string" ? body[f].trim() : "";
    if (!v || v.length > 80) throw new Rejected(422, `${f} is required, up to 80 characters`);
    out[f] = v;
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(out.startDate) || Number.isNaN(Date.parse(out.startDate))) {
    throw new Rejected(422, "startDate must be a date, YYYY-MM-DD");
  }
  const cents = Math.round(Number(body.amountEuros) * 100);
  if (!Number.isFinite(cents) || cents < 100 || cents > 10_000_000) {
    throw new Rejected(422, "amountEuros must be between 1 and 100000");
  }
  return { ...(out as Omit<ContractInput, "amountCents">), amountCents: cents };
}

export const bodyHash = (i: ContractInput) =>
  createHash("sha256").update(JSON.stringify([i.cfaRef, i.apprentice, i.employer, i.diploma, i.funder, i.amountCents, i.startDate])).digest("hex");

/** 40 / 30 / 30, the last instalment takes the remainder so the cents always add up. */
export function instalments(totalCents: number): number[] {
  const a = Math.floor(totalCents * 0.4);
  const b = Math.floor(totalCents * 0.3);
  return [a, b, totalCents - a - b];
}

export const freshSteps = (): Record<StepName, Step> =>
  ({ convention: { state: "todo" }, signature: { state: "todo" }, funding: { state: "todo" }, billing: { state: "todo" } });
