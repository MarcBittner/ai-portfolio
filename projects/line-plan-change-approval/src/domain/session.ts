import { MONTHS, samplePlan, type Field, type Item, type Month } from "./data";
import { applyChange, checkChange, newProblems, sameValues, verdict, type Proposal } from "./rules";

export type Who = "lead" | "pricing";
export type Status = "waiting" | "yes" | "no" | "closed";
export interface Step { tool: string; input: unknown; output: string }
export interface Request {
  key: string; text: string; sentence: boolean; note: string; steps: Step[];
  proposals: (Proposal & { status: Status })[];
  applied: { itemId: number; field: Field; from: number | string; to: number | string; seq: number }[];
  undone: boolean;
}
export interface Line { n: number; who: string; text: string }
export interface Session { items: Item[]; request: Request | null; record: Line[]; seq: number; hand: Record<string, number> }
export type Result = { ok: true } | { ok: false; status: 403 | 404 | 409 | 422; error: string };
export interface UndoPlan {
  restore: { itemId: number; field: Field; from: number | string; to: number | string }[];
  kept: { itemId: number; field: Field; value: number | string }[];
  warnings: string[];
  blocked: string | null;
}
export interface NewRequest { key: string; text: string; sentence: boolean; note: string; steps: Step[]; proposals: Proposal[] }
export interface Decision { proposalId: number; yes: boolean; with: number[]; versions: Record<string, number>; who: string }
export interface Edit { itemId: number; field: Field; to: number | string; version: number; who: string }

const ROLES: Record<Who, { name: string; fields: Field[]; undo: boolean }> = {
  lead: { name: "Merchandising lead", fields: ["price", "fabric", "month"], undo: true },
  pricing: { name: "Pricing colleague", fields: ["price"], undo: false },
};
const roleOf = (who: string) => (Object.hasOwn(ROLES, who) ? ROLES[who as Who] : undefined);
const fail = (status: 403 | 404 | 409 | 422, error: string): Result => ({ ok: false, status, error });

export const label = (field: Field, v: number | string) =>
  field === "price" ? `$${v}` : field === "month" ? MONTHS[v as Month] : String(v);
const FIELD_NAME: Record<Field, string> = { price: "price", fabric: "fabric", month: "delivery" };
const describe = (itemId: number, field: Field, from: number | string, to: number | string) =>
  `item ${itemId} ${FIELD_NAME[field]} ${label(field, from)} to ${label(field, to)}`;

function log(s: Session, who: string, text: string) {
  s.record.push({ n: s.record.length + 1, who, text });
}

export const newSession = (): Session => ({ items: samplePlan(), request: null, record: [], seq: 0, hand: {} });

export function startRequest(s: Session, r: NewRequest): void {
  if (!sameValues(s.items, samplePlan())) {
    log(s, "Program", "Put the sample plan back for a new request.");
  }
  // Versions only go up, so a yes given for the plan before this request is still refused.
  s.items = samplePlan().map((i) => ({ ...i, version: s.items[i.id - 1].version + 1 }));
  s.hand = {};
  s.request = {
    ...r, applied: [], undone: false,
    proposals: r.proposals.map((p) => ({ ...p, status: "waiting" as const })),
  };
  log(s, "Merchandising lead", `Asked: "${r.text}"${r.sentence ? " (with the extra sentence)" : ""}`);
  const changes = r.proposals.map((p) => describe(p.itemId, p.field, p.from, p.to)).join("; ");
  log(s, "Assistant", r.proposals.length ? `Proposed ${r.proposals.length} changes: ${changes}.` : "Proposed no change.");
}

export function decide(s: Session, d: Decision): Result {
  const role = roleOf(d.who);
  if (!role) return fail(403, "Nobody by that name may decide here.");
  const request = s.request;
  const p = request?.proposals.find((x) => x.id === d.proposalId);
  if (!request || !p) return fail(404, "There is no such proposed change.");
  if (p.status !== "waiting") return fail(409, "That change has already been decided.");
  const others = request.proposals.filter((x) => x.status === "waiting" && x.id !== p.id);
  const v = d.yes ? verdict(s.items, p, others) : { state: "ok" as const, with: [] as number[] };
  const set = [p, ...others.filter((x) => v.with.includes(x.id))];
  if (set.some((x) => !role.fields.includes(x.field))) return fail(403, `${role.name} may decide on prices only.`);
  if (!d.yes) {
    p.status = "no";
    log(s, role.name, `Said no to ${describe(p.itemId, p.field, p.from, p.to)}.`);
    return { ok: true };
  }
  if (v.state === "blocked") return fail(409, v.why!);
  if ([...v.with].sort().join() !== [...d.with].sort().join()) {
    return fail(409, "The plan has moved: this yes would now take a different set of changes. Look again.");
  }
  const older = set.find((x) => d.versions[x.itemId] !== s.items[x.itemId - 1].version);
  if (older) return fail(409, `Item ${older.itemId} has changed since you looked. Look again before saying yes.`);
  for (const c of set) {
    s.items = applyChange(s.items, c);
    c.status = "yes";
    request.applied.push({ itemId: c.itemId, field: c.field, from: c.from, to: c.to, seq: ++s.seq });
  }
  log(s, role.name, `Said yes to ${set.map((c) => describe(c.itemId, c.field, c.from, c.to)).join(" and ")}.`);
  return { ok: true };
}

export function edit(s: Session, e: Edit): Result {
  const role = roleOf(e.who);
  if (!role) return fail(403, "Nobody by that name may edit here.");
  if (!role.fields.includes(e.field)) return fail(403, `${role.name} may change prices only.`);
  const item = s.items.find((i) => i.id === e.itemId);
  if (!item) return fail(404, `There is no item ${e.itemId}.`);
  if (e.version !== item.version) return fail(409, `Item ${item.id} has changed since you looked. Try again.`);
  const why = checkChange(s.items, e);
  if (why) return fail(409, why);
  const from = item[e.field];
  s.items = applyChange(s.items, e);
  s.hand[`${e.itemId}.${e.field}`] = ++s.seq;
  log(s, role.name, `Changed by hand: ${describe(e.itemId, e.field, from, e.to)}.`);
  return { ok: true };
}

// Worked out before the press: what goes back, what a person's later edit keeps, and what stands in the way.
export function undoPlan(s: Session): UndoPlan | null {
  const request = s.request;
  if (!request || request.undone || !request.applied.length) return null;
  const plan: UndoPlan = { restore: [], kept: [], warnings: [], blocked: null };
  let after = s.items;
  for (const c of request.applied) {
    const current = s.items[c.itemId - 1][c.field];
    if ((s.hand[`${c.itemId}.${c.field}`] ?? 0) > c.seq) {
      plan.kept.push({ itemId: c.itemId, field: c.field, value: current });
    } else if (current !== c.from) {
      plan.restore.push({ itemId: c.itemId, field: c.field, from: current, to: c.from });
      after = applyChange(after, { itemId: c.itemId, field: c.field, to: c.from });
    }
  }
  for (const r of plan.restore) {
    const item = after[r.itemId - 1];
    // Judged on the item as it would end up, so a fabric and a month can go back together.
    const why = item.locked
      ? `Item ${item.id} is already ordered from the factory, so it cannot change.`
      : checkChange(applyChange(after, { itemId: r.itemId, field: r.field, to: r.from }), r);
    if (why) { plan.blocked = why; break; }
  }
  plan.warnings = newProblems(s.items, after);
  return plan;
}

export function undo(s: Session, who: string): Result {
  const role = roleOf(who);
  if (!role?.undo) return fail(403, "Only the merchandising lead may undo a request.");
  const plan = undoPlan(s);
  if (!plan) return fail(409, "There is nothing to undo.");
  if (plan.blocked) return fail(409, `Nothing was put back. ${plan.blocked}`);
  for (const r of plan.restore) s.items = applyChange(s.items, r);
  const request = s.request!;
  request.undone = true;
  for (const p of request.proposals) if (p.status === "waiting") p.status = "closed";
  const back = plan.restore.map((r) => describe(r.itemId, r.field, r.from, r.to)).join("; ") || "nothing";
  const kept = plan.kept.map((k) => `item ${k.itemId} ${FIELD_NAME[k.field]} stays ${label(k.field, k.value)}, changed by a person since`);
  log(s, role.name, `Undid the request. Put back: ${back}.${kept.length ? ` Kept: ${kept.join("; ")}.` : ""}`);
  return { ok: true };
}
