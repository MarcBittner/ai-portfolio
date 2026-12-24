import { z } from "zod";
import { oldAgreement, oldApplication, oldCheck, oldPerson, type OldApplication } from "./model";
import { TODAY } from "./partners";

// Strict: a misspelt field would otherwise vanish and be asked again without a word.
const pasted = z
  .strictObject({
    ...oldApplication.shape,
    id: oldApplication.shape.id.optional(),
    partner: z.string().optional(),
    revision: z.number().optional(),
    status: z.enum(["IN_PROGRESS", "SUBMITTED"]).default("IN_PROGRESS"),
    moved_to: z.string().optional(),
    people: z
      .array(z.strictObject({ ...oldPerson.shape, check: z.strictObject(oldCheck.shape).nullish().transform((check) => check ?? null) }))
      .min(1, "needs at least one person")
      .max(12),
    agreement: z.strictObject(oldAgreement.shape).nullish().transform((agreement) => agreement ?? null),
  })
  .superRefine((app, context) => {
    const fail = (path: (string | number)[], message: string) => context.addIssue({ code: "custom", path, message });
    const ids = app.people.map((person) => person.id);
    ids.forEach((id, index) => ids.indexOf(id) !== index && fail(["people", index, "id"], `"${id}" is used twice`));
    if (app.agreement && !ids.includes(app.agreement.signed_by)) fail(["agreement", "signed_by"], "is not one of the people");
    if (app.started_on > app.last_active_on) fail(["last_active_on"], "is before started_on");
    if (app.last_active_on > TODAY) fail(["last_active_on"], `is after today, which is ${TODAY} in this sample`);
    app.people.forEach((person, index) => {
      if (person.check?.status === "APPROVED" && !person.check.finished_on) fail(["people", index, "check", "finished_on"], "is needed for an approved check");
      if (person.check && person.check.finished_on > TODAY) fail(["people", index, "check", "finished_on"], `is after today, which is ${TODAY} in this sample`);
    });
  });

export type Pasted = { app: OldApplication } | { errors: string[] };

export function readPasted(value: unknown, partner: string, fallbackId: string): Pasted {
  const read = pasted.safeParse(value);
  if (!read.success) return { errors: read.error.issues.slice(0, 8).map((issue) => `${issue.path.join(".") || "application"}: ${/received undefined$/.test(issue.message) ? "is missing" : issue.message}`) };
  return { app: { ...read.data, id: read.data.id ?? fallbackId, partner, revision: 1, moved_to: "" } };
}

export const EXAMPLE = {
  legal_name: "Saltbox Ceramics LLC",
  tax_id: "52-7719043",
  entity_type: "LLC",
  address: "24 Kiln Road, Asheville, NC 28801",
  people: [
    {
      id: "mara",
      full_name: "Mara Quist",
      title: "Chief Executive Officer",
      date_of_birth: "1987-06-14",
      home_address: "24 Kiln Road, Asheville, NC 28801",
      is_owner: true,
      is_signer: true,
      ownership_percent: 0,
      check: null,
    },
  ],
  agreement: null,
  started_on: "2026-12-28",
  last_active_on: "2027-01-10",
};
