import { z } from "zod";

// Zod otherwise probes for eval, which the content security policy blocks and reports.
z.config({ jitless: true });

const text = z.string().max(120, "Use at most 120 characters");
export const BUSINESS_TYPES = ["LLC", "Corporation", "Partnership", "Nonprofit"] as const;
export const KINDS = ["person", "company", "listed", "trust"] as const;
export type Kind = (typeof KINDS)[number];
export const KIND_LABEL: Record<Kind, string> = {
  person: "Person",
  company: "Company",
  listed: "Stock-exchange listed company",
  trust: "Trust",
};
/** The id under which the applying business itself appears in the ownership table. */
export const BUSINESS = "business";

const realDate = (v: string) => {
  const d = new Date(`${v}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === v && v >= "1900-01-01" && d.getTime() < Date.now();
};

export const businessSchema = z.object({
  legalName: text.trim().min(1, "Enter the legal name"),
  type: z.enum(BUSINESS_TYPES),
  ein: z.string().regex(/^(\d{2}-\d{7})?$/, "Use the form 12-3456789"),
  state: z.string().trim().toUpperCase().regex(/^([A-Z]{2})?$/, "Use two letters, such as DE"),
});
export type Business = z.infer<typeof businessSchema>;

export const personSchema = z.object({
  name: text.trim().min(1, "Enter the full legal name"),
  dob: z.string().refine((v) => v === "" || realDate(v), "Enter a real date in the past"),
  tax4: z.string().regex(/^(\d{4})?$/, "Enter the last four digits only"),
  address: text.trim(),
  email: z.string().trim().max(120, "Use at most 120 characters").regex(/^([^\s@]+@[^\s@]+\.[^\s@]+)?$/, "Enter a full email address"),
  title: text.trim(),
});
export type PersonFields = z.infer<typeof personSchema>;

const id = z.string().regex(/^p\d{1,4}$/);
const node = z.union([z.literal(BUSINESS), id]);
const bps = z.number().int().min(0, "must be above 0%").max(10_000, "cannot pass 100%");

export const partySchema = personSchema.extend({ id, kind: z.enum(KINDS) });
export type Party = z.infer<typeof partySchema>;

export const holdingSchema = z.object({ owner: id, of: node, bps });
export type Holding = z.infer<typeof holdingSchema>;

export const applicationSchema = z.object({
  business: businessSchema,
  parties: z.array(partySchema).max(200, "At most 200 people and companies fit in one application"),
  holdings: z.array(holdingSchema).max(120, "At most 120 lines fit in one ownership table"),
  controlPerson: id.nullable(),
  signers: z.array(id).max(20, "At most 20 signers fit in one application"),
  /** Per owned entity: the unlisted remainder someone confirmed is spread among small holders. */
  spread: z.record(node, bps),
});
export type Application = z.infer<typeof applicationSchema>;

export const factSchema = z.object({
  key: z.string().max(80),
  label: z.string().max(120),
  value: z.string().max(200),
  group: z.object({ id: z.string().max(40), label: z.string().max(200) }).optional(),
});
/** One thing a check or a signature was given over. */
export type Fact = z.infer<typeof factSchema>;

export const proofSchema = z.object({
  taskId: z.string().max(40),
  title: z.string().max(200),
  facts: z.array(factSchema).max(800),
  at: z.string().max(40),
  ref: z.string().max(60),
});
export type Proof = z.infer<typeof proofSchema>;

const line = z.object({ id: z.string().max(40), title: z.string().max(200), reason: z.string().max(1500) });
export const consequencesSchema = z.object({
  added: z.array(line).max(400),
  reopened: z.array(line).max(400),
  restored: z.array(line).max(400),
  dropped: z.array(line).max(400),
  kept: z.array(line).max(400),
  /** Reasons the application cannot be submitted that were not there before. */
  blocks: z.array(z.string().max(400)).max(200),
});
export type Consequences = z.infer<typeof consequencesSchema>;

export const stateSchema = z.object({
  /** New on every reset, so a slow check started before a reset cannot land after it. */
  epoch: z.string().max(60),
  rev: z.number().int().min(1),
  app: applicationSchema,
  proofs: z.array(proofSchema).max(400),
  attempts: z.record(
    z.string().max(40),
    z.object({ facts: z.array(factSchema).max(800), result: z.enum(["timeout", "mismatch"]), note: z.string().max(300) }),
  ),
  lastChange: z.object({ by: z.string().max(60), what: z.array(z.string().max(400)).max(60), result: consequencesSchema }).nullable(),
  log: z.array(z.object({ at: z.string().max(40), by: z.string().max(120), text: z.string().max(1500) })).max(20),
  submitted: z.object({ app: applicationSchema, at: z.string().max(40) }).nullable(),
});
export type State = z.infer<typeof stateSchema>;

export const partyById = (app: Application, pid: string | null) => app.parties.find((p) => p.id === pid);
export const nameOf = (app: Application, nodeId: string) =>
  nodeId === BUSINESS ? app.business.legalName : (partyById(app, nodeId)?.name ?? "Unknown");
export const blankPerson: PersonFields = { name: "", dob: "", tax4: "", address: "", email: "", title: "" };
