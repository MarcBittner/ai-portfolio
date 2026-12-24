import { createHash } from "node:crypto";
import { PEOPLE, STAFF, VISITS } from "./data.js";
import { check, fixFor, gate, type Run } from "./agent.js";
import { claimLine, type Fixes, type Line } from "./evv.js";
import { AGENCIES, REASONS, allowed, compare, type AgencyId, type Decision, type Reason } from "./migrate.js";

export const ROLES = ["billing", "case-manager", "support-staff"] as const;
export type Role = (typeof ROLES)[number];

export interface Entry { seq: number; who: Role; what: string; prev: string; hash: string }
export interface Session {
  fixes: Record<string, Fixes>; runs: Record<string, Run>; asked: Record<string, string>;
  batch: Line[]; audit: Entry[];
  cutover: Record<AgencyId, { decisions: Partial<Record<Reason, Decision>>; live: boolean }>;
}

export class Refused extends Error {
  constructor(message: string, readonly status = 409) { super(message); }
}

export const fresh = (): Session => ({
  fixes: {}, runs: {}, asked: {}, batch: [], audit: [],
  cutover: Object.fromEntries(AGENCIES.map((a) => [a.id, { decisions: {}, live: false }])) as Session["cutover"],
});

const digest = (e: Omit<Entry, "hash">) => createHash("sha256").update(JSON.stringify([e.seq, e.who, e.what, e.prev])).digest("hex").slice(0, 16);

export function record(s: Session, who: Role, what: string): void {
  const entry = { seq: s.audit.length + 1, who, what, prev: s.audit.at(-1)?.hash ?? "start" };
  s.audit.push({ ...entry, hash: digest(entry) });
}

export const chainIntact = (audit: Entry[]): boolean =>
  audit.every((e, i) => e.prev === (audit[i - 1]?.hash ?? "start") && e.hash === digest({ seq: e.seq, who: e.who, what: e.what, prev: e.prev }));

const need = (role: Role, allowedRoles: Role[], act: string) => {
  if (!allowedRoles.includes(role)) throw new Refused(`The ${role.replace("-", " ")} role cannot ${act}.`, 403);
};

export function approve(s: Session, role: Role, visitId: string): void {
  need(role, ["billing", "case-manager"], "approve a change to a visit");
  const run = s.runs[visitId];
  if (!run) throw new Refused("Run the agent on this visit first.");
  // Re-checked at approval time: other approvals may have used up the authorization since.
  if (!gate(run.proposal, s.fixes).every((c) => c.ok)) throw new Refused("The gate no longer passes this proposal.");
  if (run.proposal.action === "ask_staff") s.asked[visitId] = run.proposal.message;
  else s.fixes[visitId] = { ...s.fixes[visitId], ...fixFor(run.proposal) };
  delete s.runs[visitId];
  s.batch = [];
  record(s, role, `approved ${run.proposal.action} on ${visitId} (${run.by} proposal; records ${run.proposal.evidence.join(", ") || "none"})`);
}

export function buildBatch(s: Session, role: Role): void {
  need(role, ["billing"], "build a claim batch");
  s.batch = check(s.fixes).filter((c) => !c.issues.length).map(claimLine);
  record(s, role, `built a claim batch of ${s.batch.length} visits`);
}

export function decide(s: Session, role: Role, agency: AgencyId, reason: Reason, decision: Decision): void {
  need(role, ["billing"], "decide a billing difference");
  if (!s.cutover[agency] || !REASONS[reason] || (decision !== "adopt-new" && decision !== "keep-old")) throw new Refused("Unknown agency, difference or decision.", 422);
  if (!allowed(reason, decision)) throw new Refused("A visit without a location cannot be billed: it is a required EVV element.", 422);
  if (s.cutover[agency].live) throw new Refused("Roll the agency back before changing a decision.");
  s.cutover[agency].decisions[reason] = decision;
  record(s, role, `${agency}: ${reason} ${decision}`);
}

export function cutover(s: Session, role: Role, agency: AgencyId, live: boolean): void {
  need(role, ["billing"], "move an agency");
  const state = s.cutover[agency];
  if (!state) throw new Refused("Unknown agency.", 422);
  if (live) {
    const { diffs } = compare(agency, state.decisions);
    const open = (Object.keys(diffs) as Reason[]).filter((r) => diffs[r].visits && !state.decisions[r]);
    if (open.length) throw new Refused(`Cutover blocked: ${open.map((r) => REASONS[r].title.toLowerCase()).join(" and ")} not decided.`);
  }
  state.live = live;
  record(s, role, `${agency}: ${live ? "moved to the new platform" : "rolled back to the old system"}`);
}

/** What each role may see: billing gets initials and no notes, support staff only their own visits and no money. */
export function view(s: Session, role: Role) {
  const checked = check(s.fixes);
  const mine = role === "support-staff" ? checked.filter((c) => c.visit.staffId === "s1") : checked;
  const visits = mine.map((c) => {
    const person = PEOPLE.find((p) => p.id === c.visit.personId)!;
    const billable = !c.issues.length;
    const before = VISITS.find((v) => v.id === c.visit.id)!;
    return {
      id: c.visit.id, date: c.visit.date, person: role === "billing" ? person.initials : person.name,
      staff: STAFF.find((x) => x.id === c.visit.staffId)!.name,
      service: c.visit.service, start: c.visit.start, end: c.visit.end, location: c.visit.location,
      note: role === "billing" ? null : c.visit.note,
      units: c.units, cents: role === "support-staff" || !c.visit.service || !c.visit.end ? null : claimLine(c).cents,
      issues: c.issues, billable, changed: !!s.fixes[before.id], asked: s.asked[c.visit.id] ?? null, run: s.runs[c.visit.id] ?? null,
    };
  });
  return {
    role, visits, batch: role === "billing" ? s.batch : [],
    agencies: AGENCIES.map((a) => ({ ...a, ...s.cutover[a.id], report: compare(a.id, s.cutover[a.id].decisions) })),
    reasons: REASONS,
    audit: role === "support-staff" ? [] : s.audit, chain: chainIntact(s.audit),
  };
}
