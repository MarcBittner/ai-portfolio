import { z } from "zod";
import {
  applicationSchema, BUSINESS, businessSchema, holdingSchema, KINDS, nameOf, partyById, personSchema, blankPerson,
  type Application, type Holding, type Kind, type Party,
} from "./model";
import { findLoop, remainder, showBps } from "./ownership";

const bps = z.number().int().max(1_000_000);
const personSet = personSchema.partial().extend({ signer: z.boolean().optional(), control: z.boolean().optional() });
const heldRow = z.object({
  owner: z.string().max(40).optional(),
  name: z.string().trim().max(120).optional(),
  kind: z.enum(KINDS).optional(),
  bps,
});
export const editSchema = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("business"), set: businessSchema.partial(), was: z.record(z.string(), z.unknown()) }),
  z.object({ kind: z.literal("person"), id: z.string().max(40), set: personSet, was: z.record(z.string(), z.unknown()) }),
  z.object({
    kind: z.literal("holdings"),
    of: z.string().max(40),
    rows: z.array(heldRow).max(40, "At most 40 owners fit on one form"),
    spread: z.boolean(),
    was: z.array(holdingSchema).nullable(),
  }),
  z.object({
    kind: z.literal("captable"),
    rows: z.array(z.object({ owner: z.string().trim().min(1).max(120), kind: z.enum(KINDS), of: z.string().max(120), bps })).max(120, "At most 120 lines fit in one ownership table"),
    was: z.array(holdingSchema).nullable(),
  }),
]);
/** `was` holds the values the person saw when they opened the form, for the fields they changed. */
export type Edit = z.infer<typeof editSchema>;
export interface Conflict {
  field: string;
  label: string;
  theirs: string;
  yours: string;
}

export class EditError extends Error {
  constructor(message: string, readonly conflicts: Conflict[] = []) {
    super(message);
  }
}

export const FIELD_LABEL: Record<string, string> = {
  legalName: "Legal name", type: "Business type", ein: "Tax number (EIN)", state: "State",
  name: "Full legal name", dob: "Date of birth", tax4: "Last four of tax ID", address: "Home address", email: "Email", title: "Title",
  signer: "Authorized signer", control: "Control person", holdings: "Ownership table", bps: "Share",
  parties: "People and companies", signers: "Signers", rows: "Ownership table", owner: "Owner",
};

export const sameName = (a: string, b: string) => clean(a).toLowerCase() === clean(b).toLowerCase();
/** Lower case for the middle of a sentence, but not for "ID". */
export const midSentence = (label: string) => label.charAt(0).toLowerCase() + label.slice(1);
const clean = (v: string) => v.trim().replace(/\s+/g, " ");
const shown = (v: unknown) => (typeof v === "boolean" ? (v ? "Yes" : "No") : String(v ?? "") || "empty");

const listHoldings = (app: Application, rows: Holding[]) =>
  rows.map((h) => `${nameOf(app, h.owner)} ${showBps(h.bps)}`).join(", ") || "nobody listed";
const sameHoldings = (a: Holding[], b: Holding[]) => {
  const key = (l: Holding[]) => l.map((h) => `${h.of}<${h.owner}:${h.bps}`).sort().join("|");
  return key(a) === key(b);
};

function newParty(app: Application, name: string, kind: Kind): Party {
  const next = 1 + Math.max(0, ...app.parties.map((p) => Number(p.id.slice(1))));
  const party: Party = { ...blankPerson, id: `p${next}`, name: clean(name), kind };
  app.parties.push(party);
  return party;
}

/** Everything that must be true of any saved application, however it arrived. */
export function checkApplication(app: Application): void {
  const parsed = applicationSchema.safeParse(app);
  if (!parsed.success) {
    const i = parsed.error.issues[0];
    const field = String(i.path.at(-1) ?? "");
    throw new EditError(`${FIELD_LABEL[field] ?? (field || "Application")}: ${i.message}`);
  }
  const ids = app.parties.map((p) => p.id);
  if (new Set(ids).size !== ids.length) throw new EditError("Two parties share one id.");
  for (const p of app.parties) {
    if (app.parties.some((q) => q !== p && sameName(p.name, q.name)))
      throw new EditError(`${p.name} is already in this application. Choose them from the list, or tell the two apart by name.`);
  }
  const isPerson = (pid: string) => partyById(app, pid)?.kind === "person";
  if ([...app.signers, ...(app.controlPerson ? [app.controlPerson] : [])].some((pid) => !isPerson(pid)))
    throw new EditError("A signer or control person must be a person in this application.");
  if (new Set(app.signers).size !== app.signers.length) throw new EditError("A signer is listed twice.");
  const seen = new Set<string>();
  for (const h of app.holdings) {
    const of = partyById(app, h.of);
    if (!partyById(app, h.owner) || (h.of !== BUSINESS && !of)) throw new EditError("An owner is not in this application.");
    if (of?.kind === "person") throw new EditError(`${of.name} is a person and cannot have owners.`);
    if (of?.kind === "listed") throw new EditError(`${of.name} is a listed company. Its owners are not needed.`);
    if (h.bps <= 0) throw new EditError(`${nameOf(app, h.owner)} needs a share above 0% of ${nameOf(app, h.of)}.`);
    const key = `${h.owner}>${h.of}`;
    if (seen.has(key)) throw new EditError(`${nameOf(app, h.owner)} is listed twice as an owner of ${nameOf(app, h.of)}.`);
    seen.add(key);
  }
  for (const node of new Set(app.holdings.map((h) => h.of))) {
    if (partyById(app, node)?.kind === "trust") continue;
    const sum = app.holdings.filter((h) => h.of === node).reduce((s, h) => s + h.bps, 0);
    if (sum > 10_000) throw new EditError(`The owners of ${nameOf(app, node)} add up to ${showBps(sum)}. They cannot pass 100%.`);
  }
  const loop = findLoop(app);
  if (loop) throw new EditError(`These entities own each other: ${[...loop].reverse().join(" owns ")}. Remove one of the links.`);
}

function clash(current: Record<string, unknown>, set: Record<string, unknown>, was: Record<string, unknown>) {
  const out: Conflict[] = [];
  for (const field of Object.keys(set)) {
    if (!(field in was) || current[field] === was[field] || current[field] === set[field]) continue;
    out.push({ field, label: FIELD_LABEL[field] ?? field, theirs: shown(current[field]), yours: shown(set[field]) });
  }
  if (out.length) throw new EditError("Someone else changed this while you had it open.", out);
}

function holdingsClash(app: Application, now: Holding[], was: Holding[] | null, yours: Holding[], next: Application) {
  if (!was || sameHoldings(now, was) || sameHoldings(now, yours)) return;
  throw new EditError("Someone else changed these owners while you had them open.", [
    { field: "holdings", label: "Owners", theirs: listHoldings(app, now), yours: listHoldings(next, yours) },
  ]);
}

/** The application after an edit. The browser uses it to preview, the server to save. */
export function applyEdit(app: Application, edit: Edit): Application {
  const next: Application = structuredClone(app);
  if (edit.kind === "business") {
    clash(app.business, edit.set, edit.was);
    Object.assign(next.business, edit.set);
  } else if (edit.kind === "person") {
    const { signer, control, ...fields } = edit.set;
    const party = edit.id === "new" ? newParty(next, fields.name ?? "", "person") : partyById(next, edit.id);
    if (!party) throw new EditError("This person is no longer in the application.");
    if (edit.id !== "new") {
      const current = { ...party, signer: app.signers.includes(party.id), control: app.controlPerson };
      const set: Record<string, unknown> = { ...fields };
      if (signer !== undefined) set.signer = signer;
      clash(current, set, edit.was);
    }
    if (control !== undefined && "control" in edit.was && edit.was.control !== app.controlPerson) {
      const other = app.controlPerson ? nameOf(app, app.controlPerson) : "nobody";
      const mine = control ? party.name : "nobody";
      if (other !== mine)
        throw new EditError("Someone else changed this while you had it open.", [{ field: "control", label: "Control person", theirs: other, yours: mine }]);
    }
    Object.assign(party, fields);
    if (signer !== undefined) next.signers = [...next.signers.filter((s) => s !== party.id), ...(signer ? [party.id] : [])];
    if (control) next.controlPerson = party.id;
    else if (control === false && next.controlPerson === party.id) next.controlPerson = null;
  } else if (edit.kind === "holdings") {
    if (edit.of !== BUSINESS && !partyById(next, edit.of)) throw new EditError("This entity is no longer in the application.");
    const trust = partyById(next, edit.of)?.kind === "trust";
    const rows = edit.rows.map((r): Holding => {
      const share = trust ? 10_000 : r.bps;
      if (r.owner) return { owner: r.owner, of: edit.of, bps: share };
      if (!r.name) throw new EditError("Choose an owner, or type a name, on every line.");
      return { owner: newParty(next, r.name, r.kind ?? "person").id, of: edit.of, bps: share };
    });
    holdingsClash(app, app.holdings.filter((h) => h.of === edit.of), edit.was, rows, next);
    next.holdings = [...next.holdings.filter((h) => h.of !== edit.of), ...rows];
    delete next.spread[edit.of];
    const rest = remainder(next, edit.of);
    if (edit.spread && rest > 0) next.spread[edit.of] = rest;
  } else {
    const find = (name: string) => (sameName(name, next.business.legalName) ? BUSINESS : next.parties.find((p) => sameName(p.name, name))?.id);
    for (const r of edit.rows) {
      const known = next.parties.find((p) => sameName(p.name, r.owner));
      if (sameName(r.owner, next.business.legalName)) throw new EditError(`${next.business.legalName} cannot own a part of its own owners.`);
      if (!known) newParty(next, r.owner, r.kind);
      else if ((known.kind === "person") !== (r.kind === "person"))
        throw new EditError(`${known.name} is a ${known.kind === "person" ? "person" : "company"} in this application, and something else in the table.`);
    }
    const rows = edit.rows.map((r): Holding => {
      const of = find(r.of);
      if (!of) throw new EditError(`${r.of} is not in the table as an owner.`);
      return { owner: find(r.owner)!, of, bps: r.bps };
    });
    holdingsClash(app, app.holdings, edit.was, rows, next);
    next.holdings = rows;
    next.spread = {};
  }
  checkApplication(next);
  return next;
}

/** The first lines of a long list, and how many more there are. */
export const shorten = (lines: string[], most = 12) =>
  lines.length > most ? [...lines.slice(0, most - 1), `and ${lines.length - most + 1} more changes`] : lines;

/** What changed, in words, for the history. */
export function describeChange(before: Application, after: Application): string[] {
  const out: string[] = [];
  const word = (v: string) => (v ? `"${v}"` : "empty");
  for (const k of Object.keys(after.business) as (keyof Application["business"])[])
    if (before.business[k] !== after.business[k]) out.push(`${FIELD_LABEL[k]}: ${word(before.business[k])} is now ${word(after.business[k])}`);
  for (const p of after.parties) {
    const old = partyById(before, p.id);
    if (!old) continue;
    for (const k of Object.keys(blankPerson) as (keyof typeof blankPerson)[])
      if (old[k] !== p[k]) out.push(`${old.name}, ${midSentence(FIELD_LABEL[k])}: ${word(old[k])} is now ${word(p[k])}`);
  }
  for (const p of after.parties) {
    if (after.signers.includes(p.id) && !before.signers.includes(p.id)) out.push(`${p.name} is now a signer`);
    if (!after.signers.includes(p.id) && before.signers.includes(p.id)) out.push(`${p.name} is no longer a signer`);
  }
  if (before.controlPerson !== after.controlPerson)
    out.push(after.controlPerson ? `${nameOf(after, after.controlPerson)} is now the control person` : "There is no control person");
  const find = (a: Application, h: Holding) => a.holdings.find((x) => x.owner === h.owner && x.of === h.of);
  for (const h of after.holdings) {
    const old = find(before, h);
    if (!old) out.push(`${nameOf(after, h.owner)} now owns ${showBps(h.bps)} of ${nameOf(after, h.of)}`);
    else if (old.bps !== h.bps) out.push(`${nameOf(after, h.owner)} went from ${showBps(old.bps)} to ${showBps(h.bps)} of ${nameOf(after, h.of)}`);
  }
  for (const p of after.parties)
    if (!partyById(before, p.id) && !after.signers.includes(p.id) && after.controlPerson !== p.id && !after.holdings.some((h) => h.owner === p.id))
      out.push(`${p.name} was added, with no share and no role yet`);
  for (const h of before.holdings) if (!find(after, h)) out.push(`${nameOf(before, h.owner)} no longer owns part of ${nameOf(before, h.of)}`);
  for (const n of new Set([...Object.keys(before.spread), ...Object.keys(after.spread)]))
    if (before.spread[n] !== after.spread[n])
      out.push(after.spread[n] ? `The other ${showBps(after.spread[n])} of ${nameOf(after, n)} was confirmed as spread among small holders` : `The confirmation about small holders of ${nameOf(before, n)} was removed`);
  return out;
}
