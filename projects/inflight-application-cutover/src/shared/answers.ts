import { percent, settleStructure } from "./carry";
import { checkState, coversOf, mustBeChecked, newItems, personFacts, sharesTotal } from "./items";
import { documentName, STRUCTURES, type Answer, type NewApplication } from "./model";
import { TODAY, type Partner } from "./partners";

export type Applied = { app: NewApplication } | { error: string };

const sameName = (one: string, other: string) =>
  one.trim().replace(/\s+/g, " ").toLowerCase() === other.trim().replace(/\s+/g, " ").toLowerCase();

/** Applies all answers or none. The browser previews with it and the server decides with it. */
export function applyAnswers(start: NewApplication, answers: Answer[], partner: Partner): Applied {
  let app = start;
  for (const answer of answers) {
    const next = applyOne(app, answer, partner);
    if ("error" in next) return next;
    app = next.app;
  }
  return { app };
}

function applyOne(app: NewApplication, answer: Answer, partner: Partner): Applied {
  const add = (change: Partial<NewApplication>, added: string): Applied => ({
    app: { ...app, ...change, added: app.added.includes(added) ? app.added : [...app.added, added] },
  });
  if (app.status !== "OPEN") return { error: "This application is already submitted." };

  switch (answer.kind) {
    case "structure": {
      const fits = app.entity_type === "LLC" ? /_LLC$/ : /_CORPORATION$/;
      if (app.entity_type === "PARTNERSHIP" || !fits.test(answer.value)) return { error: "That does not fit this kind of company." };
      const settled = settleStructure({ ...app, structure: answer.value });
      if (settled.structure !== answer.value) return { error: "The owners on file say otherwise. Correct the shares first." };
      return add({ structure: answer.value }, `the kind of company (${STRUCTURES[answer.value]})`);
    }
    case "address":
      return add({ address: answer.value }, "the address in parts");
    case "shares": {
      const owners = new Set(app.participants.filter((person) => person.owner).map((person) => person.id));
      if (!Object.keys(answer.value).length || Object.keys(answer.value).some((id) => !owners.has(id))) return { error: "A share can only be given for an owner." };
      const participants = app.participants.map((person) => ({ ...person, ownership_bps: answer.value[person.id] ?? person.ownership_bps }));
      const total = sharesTotal(participants);
      if (total > 10_000) return { error: `The shares add up to ${percent(total)}. They cannot be more than 100%.` };
      const next = add({ participants }, "ownership shares");
      return "app" in next ? { app: settleStructure(next.app) } : next;
    }
    case "control":
    case "signer": {
      if (!app.participants.some((person) => person.id === answer.person)) return { error: "Choose someone on this application." };
      if (answer.kind === "signer")
        return add({ participants: app.participants.map((person) => ({ ...person, signer: person.signer || person.id === answer.person })) }, "the signer");
      return add({ participants: app.participants.map((person) => ({ ...person, control_person: person.id === answer.person })) }, "the control person");
    }
    case "check": {
      const person = app.participants.find((each) => each.id === answer.person);
      if (!person || !mustBeChecked(person, partner)) return { error: "No check is needed for this person." };
      const state = checkState(person, app, partner);
      if (state === "good") return { app };
      if (state === "waiting") return { error: "A check on this person is still running." };
      if (state === "declined") return { error: "This check was declined. Someone will contact you." };
      const check = { participant_id: person.id, reference: `chk-new-${app.prior_id}-${person.id}-${app.checks.length + 1}`, status: "APPROVED" as const, covers: personFacts(person), finished_on: TODAY };
      return add({ checks: [...app.checks, check] }, `a new identity check on ${person.full_name}`);
    }
    case "sign": {
      const name = documentName[answer.document];
      const person = app.participants.find((each) => each.id === answer.person);
      if (!person?.signer) return { error: "Only a signer can sign." };
      const incomplete = newItems(app, partner).some((item) => item.step === "business" || item.step === "people");
      if (incomplete) return { error: "Answer the questions about the business and its owners before signing." };
      if (answer.covers !== coversOf(answer.document, app, partner)) return { error: `The ${name} changed after it was shown. Read it again before signing.` };
      if (!sameName(answer.typed_name, person.full_name)) return { error: `Type the name exactly as shown: ${person.full_name}.` };
      const signature = { document: answer.document, participant_id: person.id, covers: answer.covers, signed_on: TODAY };
      return add({ signatures: [...app.signatures.filter((each) => each.document !== answer.document), signature] }, `the signature on the ${name}`);
    }
  }
}
