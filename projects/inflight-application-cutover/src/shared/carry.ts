import { showDate } from "./dates";
import { checkedFacts, checkState, mustBeChecked, newItems, sharesTotal } from "./items";
import { address as addressRule, STRUCTURES, type Address, type NewApplication, type OldApplication } from "./model";
import type { Partner } from "./partners";

export type How = "carried" | "worked out" | "asked" | "not used";
export interface Note {
  from: string;
  to: string;
  value: string;
  how: How;
  why: string;
}

const STATES = new Set(
  "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY".split(" "),
);

/** Splits "street[, unit], city, ST zip". Anything that could be read two ways gives null. */
export function parseAddress(line: string): Address | null {
  const parts = line.split(",").map((part) => part.trim());
  if (parts.length < 3 || parts.length > 4) return null;
  const [state = "", zip = "", ...rest] = parts.at(-1)!.split(/\s+/);
  if (rest.length || !STATES.has(state.toUpperCase())) return null;
  const parsed = addressRule.safeParse({ line1: parts[0], line2: parts.length === 4 ? parts[1] : "", city: parts.at(-2), state, zip });
  return parsed.success ? parsed.data : null;
}

/** Fills in the structure where the owners leave only one possibility. */
export function settleStructure(app: NewApplication): NewApplication {
  if (app.entity_type === "PARTNERSHIP") return { ...app, structure: "GENERAL_PARTNERSHIP" };
  if (app.entity_type !== "LLC") return app;
  const owners = app.participants.filter((person) => person.owner);
  if (owners.length === 0) return app;
  if (owners.length > 1) return { ...app, structure: "MULTI_MEMBER_LLC" };
  const share = owners[0]!.ownership_bps;
  if (share === undefined) return { ...app, structure: "STRUCTURE_UNSPECIFIED" };
  return { ...app, structure: share === 10_000 ? "SOLE_MEMBER_LLC" : "MULTI_MEMBER_LLC" };
}

export const percent = (bps: number | undefined) => (bps === undefined ? "not known" : `${bps / 100}%`);

/**
 * Turns an application on the old API into one on the new API. A value is carried when it means the same,
 * worked out when only one answer is possible, and otherwise left empty for the customer.
 * TRUST has no counterpart, so callers must not send one here.
 */
export function carry(old: OldApplication, partner: Partner): { app: NewApplication; notes: Note[] } {
  if (old.entity_type === "TRUST") throw new Error("the new API has no trusts");
  const app = settleStructure({
    id: "",
    prior_id: old.id,
    partner: old.partner,
    revision: 0,
    status: "OPEN",
    legal_name: old.legal_name,
    tax_id: old.tax_id,
    entity_type: old.entity_type,
    structure: "STRUCTURE_UNSPECIFIED",
    old_address: old.address,
    address: parseAddress(old.address),
    participants: old.people.map((person) => ({
      id: person.id,
      full_name: person.full_name,
      email: person.email,
      title: person.title,
      date_of_birth: person.date_of_birth,
      home_address: person.home_address,
      owner: person.is_owner,
      ownership_bps: person.is_owner && person.ownership_percent > 0 ? person.ownership_percent * 100 : undefined,
      signer: person.is_signer,
      control_person: false,
    })),
    checks: old.people.flatMap((person) =>
      person.check
        ? [{ participant_id: person.id, reference: person.check.reference, status: person.check.status, covers: checkedFacts(person.check), finished_on: person.check.finished_on }]
        : [],
    ),
    signatures: old.agreement
      ? [
          {
            document: "ACCOUNT_AGREEMENT",
            participant_id: old.agreement.signed_by,
            covers: JSON.stringify([old.agreement.version, old.agreement.legal_name]),
            signed_on: old.agreement.signed_on,
          },
        ]
      : [],
    added: [],
  });
  return { app, notes: explain(old, app, partner) };
}

function explain(old: OldApplication, app: NewApplication, partner: Partner): Note[] {
  const open = new Set(newItems(app, partner).map((item) => item.id));
  const notes: Note[] = [
    { from: "legal_name, tax_id", to: "legal_name, tax_id", value: `${old.legal_name}, ${old.tax_id}`, how: "carried", why: "Same meaning on both APIs." },
  ];
  const known = app.structure !== "STRUCTURE_UNSPECIFIED";
  notes.push({
    from: `entity_type ${old.entity_type}`,
    to: "structure",
    value: known ? STRUCTURES[app.structure] : "empty",
    how: known ? "worked out" : "asked",
    why: known
      ? app.structure === "GENERAL_PARTNERSHIP"
        ? "Only one kind of partnership on the new API."
        : "The owners on file leave only one possibility."
      : open.has("structure")
        ? app.entity_type === "CORPORATION"
          ? "The old API never asked whether it is a C or an S corporation."
          : "No owner is on file to tell from."
        : "Follows from the missing share, so it is not a question of its own.",
  });
  notes.push({
    from: `address "${old.address}"`,
    to: "address",
    value: app.address ? Object.values(app.address).filter(Boolean).join(" | ") : "empty",
    how: app.address ? "worked out" : "asked",
    why: app.address ? "The line can be split in only one way." : "The line cannot be split safely, or is not a street address.",
  });

  const over = sharesTotal(app.participants) > 10_000;
  for (const person of app.participants) {
    if (person.owner) {
      const missing = person.ownership_bps === undefined;
      notes.push({
        from: `${person.full_name}: ownership_percent ${old.people.find((each) => each.id === person.id)!.ownership_percent}`,
        to: `participants[${person.id}].ownership_bps`,
        value: missing ? "empty" : String(person.ownership_bps),
        how: missing || over ? "asked" : "carried",
        why: missing
          ? "The old API sends 0 both for no answer and for 0%, so 0 is not an answer."
          : over
            ? "The shares on file add up to more than 100%."
            : "Whole percent to hundredths of a percent.",
      });
    }
    const check = app.checks.find((each) => each.participant_id === person.id);
    if (!check) continue;
    const state = checkState(person, app, partner);
    const reason = mustBeChecked(person, partner);
    const checkedName = (JSON.parse(check.covers) as string[])[0];
    const why = {
      good: `Same person, same facts, passed ${check.finished_on && showDate(check.finished_on)}.`,
      waiting: "Still running. The reference moves too, so a late answer finds the application.",
      declined: "Declined. A person has to look at it.",
      "other facts":
        checkedName === person.full_name
          ? "The old API says approved, but the birth date or address changed after the check."
          : `The old API says approved, but the check was run on ${checkedName}.`,
      "too old": `Passed ${check.finished_on && showDate(check.finished_on)}. ${partner.name} accepts ${partner.checkReuseDays} days.`,
      none: "",
    }[state];
    const usable = state === "good" || state === "waiting" || state === "declined";
    notes.push({
      from: `${person.full_name}: check ${check.status}`,
      to: `checks[${check.reference}]`,
      value: usable ? check.status : "run again",
      how: usable ? "carried" : reason ? "asked" : "not used",
      why: reason || usable ? why : `${why} No check is needed for this person now.`,
    });
  }
  if (open.has("signer")) notes.push({ from: "is_signer", to: "participants[].signer", value: "empty", how: "asked", why: "Nobody was named as signer." });
  else notes.push({ from: "is_signer", to: "participants[].signer", value: app.participants.filter((each) => each.signer).map((each) => each.full_name).join(", "), how: "carried", why: "Same meaning on both APIs." });
  notes.push({
    from: "no such field",
    to: "participants[].control_person",
    value: "empty",
    how: "asked",
    why: "New on this API. A job title does not prove it, so it is never filled in from one.",
  });
  if (old.agreement) {
    const kept = !open.has("sign:ACCOUNT_AGREEMENT");
    notes.push({
      from: `agreement ${old.agreement.version}`,
      to: "signatures[ACCOUNT_AGREEMENT]",
      value: kept ? `signed ${showDate(old.agreement.signed_on)}` : "sign again",
      how: kept ? "carried" : "asked",
      why: kept
        ? "Same wording, same company name."
        : old.agreement.version !== partner.agreementVersion
          ? `The wording is now version ${partner.agreementVersion}.`
          : "The company name or the signer changed after signing.",
    });
  }
  notes.push({
    from: "no such document",
    to: "signatures[OWNERSHIP_CERTIFICATE]",
    value: "empty",
    how: "asked",
    why: "The certificate names the control person, so no old signature can stand in for it.",
  });
  return notes;
}
