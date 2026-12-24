import { Ajv, type ErrorObject } from "ajv";
import type { Vendor } from "./types.ts";

const text = { type: "string", minLength: 1 } as const;
const date = { type: "string", pattern: "^\\d{4}-\\d{2}-\\d{2}$" } as const;
const cents = { type: "integer", minimum: 0 } as const;

function object(properties: Record<string, unknown>) {
  return { type: "object", additionalProperties: false, required: Object.keys(properties), properties };
}

export const SCHEMAS: Record<Vendor, object> = {
  recorder: object({
    parcel: text,
    owner: text,
    instruments: {
      type: "array",
      minItems: 1,
      items: object({
        number: text,
        type: { enum: ["DEED", "MORTGAGE", "RELEASE"] },
        recorded: date,
        party: text,
        amountCents: cents,
        releases: { type: "string" },
      }),
    },
  }),
  tax: object({
    parcel: text,
    years: {
      type: "array",
      minItems: 1,
      items: object({ year: { type: "integer" }, billedCents: cents, paidCents: cents }),
    },
  }),
  courts: object({
    name: text,
    liens: {
      type: "array",
      items: object({
        type: { enum: ["judgment", "mechanics", "federal_tax"] },
        docket: text,
        creditor: text,
        amountCents: cents,
        filed: date,
      }),
    },
  }),
};

const ajv = new Ajv({ allErrors: true, strict: true });
const validators = {
  recorder: ajv.compile(SCHEMAS.recorder),
  tax: ajv.compile(SCHEMAS.tax),
  courts: ajv.compile(SCHEMAS.courts),
};

export function validate(vendor: Vendor, doc: unknown): string[] {
  const check = validators[vendor];
  if (check(doc)) return [];
  return (check.errors ?? []).map((e: ErrorObject) => `${e.instancePath || "/"} ${e.message}`);
}
