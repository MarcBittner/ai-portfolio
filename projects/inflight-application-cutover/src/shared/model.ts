import { z } from "zod";
import { isDate } from "./dates";

const text = (max = 120) => z.string().trim().max(max);
const needed = (what: string, max = 120) => text(max).min(1, `${what} is missing`);
const date = z.string().refine(isDate, "must be a date like 2027-01-31");
const id = z.string().regex(/^[A-Za-z0-9_-]{1,40}$/, "use letters, digits, - and _ only");

export const oldCheck = z.object({
  reference: needed("The check reference", 60),
  status: z.enum(["PENDING", "APPROVED", "DECLINED"]),
  checked_name: needed("The name the check was run on"),
  checked_date_of_birth: date,
  checked_home_address: needed("The address the check was run on", 200),
  finished_on: z.union([z.literal(""), date]).default(""),
});

export const oldPerson = z.object({
  id,
  full_name: needed("The name"),
  email: text().default(""),
  title: text().default(""),
  date_of_birth: date,
  home_address: needed("The home address", 200),
  is_owner: z.boolean(),
  is_signer: z.boolean(),
  ownership_percent: z.number().int("the old API holds whole percents only").min(0).max(100).default(0),
  check: oldCheck.nullish().transform((check) => check ?? null),
});

export const oldAgreement = z.object({
  version: needed("The agreement version", 20),
  signed_by: id,
  signed_on: date,
  legal_name: needed("The name on the agreement"),
});

export const oldApplication = z.object({
  id,
  partner: id,
  revision: z.number().int(),
  status: z.enum(["IN_PROGRESS", "LOCKED", "SUBMITTED", "MOVED"]),
  legal_name: needed("The legal name"),
  tax_id: z.string().regex(/^\d{2}-\d{7}$/, "must look like 12-3456789"),
  entity_type: z.enum(["LLC", "CORPORATION", "PARTNERSHIP", "TRUST"]),
  address: text(200),
  people: z.array(oldPerson).min(1, "needs at least one person").max(12),
  agreement: oldAgreement.nullish().transform((agreement) => agreement ?? null),
  started_on: date,
  last_active_on: date,
  moved_to: z.string().default(""),
});

export type OldCheck = z.infer<typeof oldCheck>;
export type OldPerson = z.infer<typeof oldPerson>;
export type OldApplication = z.infer<typeof oldApplication>;

export const address = z.object({
  line1: needed("The street", 100).refine((line) => !/\bp\.?\s*o\.?\s*box\b/i.test(line), "A post office box is not a street address"),
  line2: text(60),
  city: needed("The city", 60),
  state: z.string().trim().toUpperCase().regex(/^[A-Z]{2}$/, "Use the two-letter state"),
  zip: z.string().trim().regex(/^\d{5}(-\d{4})?$/, "Use a ZIP code like 12207"),
});
export type Address = z.infer<typeof address>;

export const newParticipant = z.object({
  id,
  full_name: z.string(),
  email: z.string(),
  title: z.string(),
  date_of_birth: z.string(),
  home_address: z.string(),
  owner: z.boolean(),
  ownership_bps: z.number().int().min(0).max(10_000).optional(),
  signer: z.boolean(),
  control_person: z.boolean(),
});

export const DOCUMENTS = ["ACCOUNT_AGREEMENT", "OWNERSHIP_CERTIFICATE"] as const;
export const documentName = { ACCOUNT_AGREEMENT: "account agreement", OWNERSHIP_CERTIFICATE: "ownership certificate" };
export type DocumentId = (typeof DOCUMENTS)[number];

export const STRUCTURES = {
  STRUCTURE_UNSPECIFIED: "Not known",
  SOLE_MEMBER_LLC: "LLC with one member",
  MULTI_MEMBER_LLC: "LLC with several members",
  C_CORPORATION: "C corporation",
  S_CORPORATION: "S corporation",
  GENERAL_PARTNERSHIP: "Partnership",
} as const;
export type Structure = keyof typeof STRUCTURES;
export const structure = z.enum(Object.keys(STRUCTURES) as [Structure, ...Structure[]]);

export const newApplication = z.object({
  id: z.string(),
  prior_id: z.string(),
  partner: z.string(),
  revision: z.number().int(),
  status: z.enum(["OPEN", "SUBMITTED", "WITHDRAWN"]),
  legal_name: z.string(),
  tax_id: z.string(),
  entity_type: z.enum(["LLC", "CORPORATION", "PARTNERSHIP"]),
  structure,
  old_address: z.string(),
  address: z
    .object({ line1: z.string(), line2: z.string(), city: z.string(), state: z.string(), zip: z.string() })
    .nullish()
    .transform((value) => value ?? null),
  participants: z.array(newParticipant),
  checks: z.array(
    z.object({
      participant_id: z.string(),
      reference: z.string(),
      status: z.enum(["PENDING", "APPROVED", "DECLINED"]),
      covers: z.string(),
      finished_on: z.string(),
    }),
  ),
  signatures: z.array(
    z.object({
      document: z.enum(DOCUMENTS),
      participant_id: z.string(),
      covers: z.string(),
      signed_on: z.string(),
    }),
  ),
  added: z.array(z.string()),
});
export type NewApplication = z.infer<typeof newApplication>;
export type Participant = z.infer<typeof newParticipant>;

export const answer = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("structure"), value: structure }),
  z.object({ kind: z.literal("address"), value: address }),
  z.object({ kind: z.literal("shares"), value: z.record(z.string(), z.number().int().min(1, "A share must be above 0%").max(10_000)) }),
  z.object({ kind: z.literal("control"), person: id }),
  z.object({ kind: z.literal("signer"), person: id }),
  z.object({ kind: z.literal("check"), person: id }),
  z.object({
    kind: z.literal("sign"),
    document: z.enum(DOCUMENTS),
    person: id,
    typed_name: z.string(),
    covers: z.string().max(4000),
  }),
]);
export type Answer = z.infer<typeof answer>;
