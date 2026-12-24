import { status } from "@grpc/grpc-js";
import { advise, type Advice } from "../shared/advice";
import { carry, type Note } from "../shared/carry";
import { difference } from "../shared/difference";
import { newItems, oldItems, type Item } from "../shared/items";
import type { NewApplication, OldApplication } from "../shared/model";
import { partnerOf, type Partner } from "../shared/partners";
import { CallFailed, type Accounts } from "./clients";

export interface Row {
  old: OldApplication;
  /** The application on the new API, or what it would be. Null when the new API has no place for it. */
  next: NewApplication | null;
  moved: boolean;
  notes: Note[];
  oldItems: Item[];
  newItems: Item[];
  advice: Advice;
}

export type Rehearsal = "none" | "customer-saves" | "answer-lost";

export interface Outcome {
  id: string;
  name: string;
  result: "moved" | "changed" | "interrupted" | "refused";
  text: string;
  changes?: string[];
}

export async function rowOf(accounts: Accounts, workspace: string, old: OldApplication, partner: Partner, closes: string): Promise<Row> {
  const plan = old.entity_type === "TRUST" ? null : carry(old, partner);
  const next = old.status === "MOVED" ? await accounts.getNew(workspace, old.moved_to) : (plan?.app ?? null);
  return {
    old,
    next,
    moved: old.status === "MOVED",
    notes: plan?.notes ?? [],
    oldItems: oldItems(old),
    newItems: next ? newItems(next, partner) : [],
    advice: advise(old, partner, closes),
  };
}

/** The edit a customer makes on the old form in the middle of a move, for the rehearsal. */
function customerEdit(app: OldApplication): OldApplication {
  const total = app.people.reduce((sum, person) => sum + person.ownership_percent, 0);
  const missing = app.people.find((person) => person.is_owner && person.ownership_percent === 0);
  if (missing && total < 100)
    return { ...app, people: app.people.map((person) => (person === missing ? { ...person, ownership_percent: Math.min(20, 100 - total) } : person)) };
  const last = app.people.at(-1)!;
  const home_address = last.home_address === "1 New Street, Dover, DE 19901" ? "2 New Street, Dover, DE 19901" : "1 New Street, Dover, DE 19901";
  return { ...app, people: app.people.map((person) => (person === last ? { ...person, home_address } : person)) };
}

/**
 * Moves one application: lock the old one at the reviewed revision, create the new one under a key made of
 * id and revision, then close the old one. Stopped anywhere, running it again finishes it without a double.
 */
export async function moveOne(accounts: Accounts, workspace: string, id: string, reviewed: number, rehearsal: Rehearsal): Promise<Outcome> {
  let current = await accounts.getOld(workspace, id);
  const say = (result: Outcome["result"], text: string, changes?: string[]): Outcome => ({ id, name: current.legal_name, result, text, changes });

  if (current.status === "MOVED") return say("moved", `It was already moved, as ${current.moved_to}.`);
  if (current.entity_type === "TRUST") return say("refused", "The new API has no trusts.");
  if (current.status === "SUBMITTED") return say("refused", "It is already submitted. It finishes on the old API.");
  if (current.people.some((person) => person.check?.status === "DECLINED")) return say("refused", "A declined check needs a person's decision first.");

  if (rehearsal === "customer-saves" && current.status === "IN_PROGRESS") await accounts.saveOld(workspace, customerEdit(current), current.revision);

  try {
    current = await accounts.lock(workspace, id, reviewed);
  } catch (error) {
    if (!(error instanceof CallFailed)) throw error;
    if (error.code === status.ABORTED) {
      current = await accounts.getOld(workspace, id);
      const before = await accounts.getOld(workspace, id, reviewed).catch(() => null);
      return say("changed", "The customer saved after you reviewed it, so it was left alone.", before ? difference(before, current) : []);
    }
    return say("refused", error.message);
  }

  const partner = partnerOf(current.partner)!;
  try {
    const made = await accounts.create(workspace, `${id}@${reviewed}`, carry(current, partner).app, rehearsal === "answer-lost" ? "lose-answer" : undefined);
    current = await accounts.close(workspace, id, made.app.id);
    return say(
      "moved",
      made.alreadyExisted ? `The new API had already made ${made.app.id}. It was taken up, not made twice.` : `It is now ${made.app.id} on the new API.`,
    );
  } catch (error) {
    if (!(error instanceof CallFailed)) throw error;
    if (error.outcomeUnknown)
      return say("interrupted", "The new API did not answer in time. It may or may not have made the application, so the old form stays locked.");
    await accounts.unlock(workspace, id);
    return say("refused", error.message);
  }
}
