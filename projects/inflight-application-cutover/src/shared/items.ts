import { daysBetween } from "./dates";
import { DOCUMENTS, documentName, type DocumentId, type NewApplication, type OldApplication, type OldPerson, type Participant } from "./model";
import { TODAY, type Partner } from "./partners";

export type Step = "business" | "people" | "identity" | "sign";
export const STEPS: { id: Step; name: string }[] = [
  { id: "business", name: "Business" },
  { id: "people", name: "Owners and roles" },
  { id: "identity", name: "Identity" },
  { id: "sign", name: "Sign" },
];

export interface Item {
  id: string;
  step: Step;
  kind: "structure" | "address" | "share" | "shares-total" | "control" | "signer" | "check" | "wait" | "sign";
  person?: string;
  document?: DocumentId;
  label: string;
}

const facts = (name: string, born: string, home: string) => JSON.stringify([name, born, home]);
export const personFacts = (person: { full_name: string; date_of_birth: string; home_address: string }) =>
  facts(person.full_name, person.date_of_birth, person.home_address);
export const checkedFacts = (check: NonNullable<OldPerson["check"]>) =>
  facts(check.checked_name, check.checked_date_of_birth, check.checked_home_address);

/** What the old form itself still wants. It looks at a check's status only, never at what was checked. */
export function oldItems(app: OldApplication): Item[] {
  const items: Item[] = [];
  for (const person of app.people.filter((each) => each.is_owner || each.is_signer)) {
    if (!person.check) items.push({ id: `check:${person.id}`, step: "identity", kind: "check", person: person.id, label: `Check ${person.full_name}` });
    else if (person.check.status === "PENDING")
      items.push({ id: `wait:${person.id}`, step: "identity", kind: "wait", person: person.id, label: `Waiting for the check on ${person.full_name}` });
  }
  if (!app.people.some((person) => person.is_signer)) items.push({ id: "signer", step: "people", kind: "signer", label: "Name a signer" });
  if (!app.agreement) items.push({ id: "sign:ACCOUNT_AGREEMENT", step: "sign", kind: "sign", document: "ACCOUNT_AGREEMENT", label: "Sign the account agreement" });
  return items;
}

/** Everything the old form asks for in total, done or not. */
export const oldTotal = (app: OldApplication) => app.people.filter((each) => each.is_owner || each.is_signer).length + 2;

export const isTask = (item: Item) => item.kind !== "wait";

/** The facts a signature on this document vouches for. */
export function coversOf(document: DocumentId, app: NewApplication, partner: Partner): string {
  if (document === "ACCOUNT_AGREEMENT") return JSON.stringify([partner.agreementVersion, app.legal_name]);
  return JSON.stringify([
    app.legal_name,
    app.participants.filter((each) => each.owner).map((each) => [each.id, each.full_name, each.ownership_bps ?? null]),
    app.participants.find((each) => each.control_person)?.full_name ?? null,
  ]);
}

export function mustBeChecked(person: Participant, partner: Partner): string | null {
  if (person.owner && (person.ownership_bps ?? 0) >= partner.ownerThresholdBps) return `owns ${partner.ownerThresholdBps / 100}% or more`;
  if (person.control_person) return "is the control person";
  if (person.signer) return "signs for the business";
  return null;
}

export type CheckState = "good" | "waiting" | "declined" | "other facts" | "too old" | "none";
export function checkState(person: Participant, app: NewApplication, partner: Partner): CheckState {
  const own = app.checks.filter((check) => check.participant_id === person.id);
  const same = own.filter((check) => check.covers === personFacts(person));
  if (same.some((check) => check.status === "DECLINED")) return "declined";
  if (same.some((check) => check.status === "APPROVED" && daysBetween(check.finished_on, TODAY) <= partner.checkReuseDays)) return "good";
  if (same.some((check) => check.status === "PENDING")) return "waiting";
  if (same.length) return "too old";
  return own.length ? "other facts" : "none";
}

export const sharesTotal = (people: Participant[]) => people.reduce((sum, each) => sum + (each.owner ? (each.ownership_bps ?? 0) : 0), 0);

/** The whole to-do list of the new form, worked out from the application alone. Nothing about it is stored. */
export function newItems(app: NewApplication, partner: Partner): Item[] {
  const items: Item[] = [];
  const owners = app.participants.filter((person) => person.owner);
  const unknown = owners.filter((person) => person.ownership_bps === undefined);

  const shareWillSettleIt = app.entity_type === "LLC" && unknown.length > 0;
  if (app.structure === "STRUCTURE_UNSPECIFIED" && !shareWillSettleIt)
    items.push({ id: "structure", step: "business", kind: "structure", label: app.entity_type === "LLC" ? "Kind of LLC" : "Kind of corporation" });
  if (!app.address) items.push({ id: "address", step: "business", kind: "address", label: "Street address in parts" });

  for (const person of unknown)
    items.push({ id: `share:${person.id}`, step: "people", kind: "share", person: person.id, label: `Share of ${person.full_name}` });
  if (sharesTotal(owners) > 10_000) items.push({ id: "shares-total", step: "people", kind: "shares-total", label: "Shares add up to more than 100%" });
  if (!app.participants.some((person) => person.control_person))
    items.push({ id: "control", step: "people", kind: "control", label: "Who runs the business day to day" });
  if (!app.participants.some((person) => person.signer)) items.push({ id: "signer", step: "people", kind: "signer", label: "Who signs for the business" });

  for (const person of app.participants) {
    if (!mustBeChecked(person, partner)) continue;
    const state = checkState(person, app, partner);
    if (state === "good") continue;
    if (state === "waiting" || state === "declined")
      items.push({ id: `wait:${person.id}`, step: "identity", kind: "wait", person: person.id, label: `Waiting for the check on ${person.full_name}` });
    else items.push({ id: `check:${person.id}`, step: "identity", kind: "check", person: person.id, label: `Check ${person.full_name}` });
  }

  for (const document of DOCUMENTS) {
    const covers = coversOf(document, app, partner);
    const signed = app.signatures.some(
      (signature) =>
        signature.document === document &&
        signature.covers === covers &&
        app.participants.some((person) => person.id === signature.participant_id && person.signer),
    );
    if (!signed) items.push({ id: `sign:${document}`, step: "sign", kind: "sign", document, label: `Sign the ${documentName[document]}` });
  }
  return items;
}
