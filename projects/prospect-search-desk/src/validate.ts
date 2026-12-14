import { INDUSTRIES, SENIORITIES, SIZES, STATES } from "./data.ts";
import type { Filter } from "./search.ts";

export const filterSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  title: "SearchFilter",
  type: "object",
  additionalProperties: false,
  properties: {
    text: { type: "string", maxLength: 80 },
    seniority: { type: "array", items: { enum: SENIORITIES } },
    industry: { type: "array", items: { enum: INDUSTRIES } },
    state: { type: "array", items: { enum: STATES } },
    size: { type: "array", items: { enum: SIZES } },
    email: { type: "array", items: { enum: ["valid", "risky", "invalid"] } },
    verifiedWithinDays: { type: "integer", minimum: 1, maximum: 400 },
  },
} as const;

export function validateFilter(x: unknown): { ok: true; filter: Filter } | { ok: false; error: string } {
  if (typeof x !== "object" || x === null || Array.isArray(x)) return { ok: false, error: "filter must be an object" };
  const props = filterSchema.properties as Record<string, any>;
  for (const [k, v] of Object.entries(x)) {
    const p = props[k];
    if (!p) return { ok: false, error: `unknown field ${k}` };
    if (p.type === "string" && (typeof v !== "string" || v.length > p.maxLength)) return { ok: false, error: `${k} must be a short string` };
    if (p.type === "integer" && (!Number.isInteger(v) || (v as number) < p.minimum || (v as number) > p.maximum)) return { ok: false, error: `${k} out of range` };
    if (p.type === "array") {
      if (!Array.isArray(v) || v.length > 12 || !v.every((i) => (p.items.enum as readonly unknown[]).includes(i))) return { ok: false, error: `${k} has a value outside ${p.items.enum.join("|")}` };
    }
  }
  return { ok: true, filter: x as Filter };
}
