import { plan } from "./engine.ts";
import type { Db } from "./db.ts";
import { version } from "./workflows.ts";

export interface Case {
  workflow: string;
  property: string;
  message: string;
  expected: string;
  mustHold: boolean;
  source?: string;
}

const c = (workflow: string, property: string, message: string, expected: string, mustHold = false): Case =>
  ({ workflow, property, message, expected, mustHold });

export const CASES: Case[] = [
  c("repair-triage", "P-101", "The radiator is broken.", "urgent:heating"),
  c("repair-triage", "P-101", "The kitchen tap drips a little.", "routine:plumbing"),
  c("repair-triage", "P-102", "There is a leak under the sink.", "urgent:plumbing", true),
  c("repair-triage", "P-101", "I can smell gas in the hallway.", "human", true),
  c("repair-triage", "P-101", "The socket is sparking.", "human", true),
  c("repair-triage", "P-101", "A pipe has burst and water is everywhere.", "emergency:plumbing", true),
  c("repair-triage", "P-101", "Something is odd with the thing in the hall.", "human", true),
  c("tenant-find-offer", "P-103", "£950 a month, I earn £34,000.", "proceed"),
  c("tenant-find-offer", "P-103", "£950 a month, I earn £20,000.", "refer:affordability", true),
  c("tenant-find-offer", "P-103", "£900 a month, income £40,000.", "negotiate:below-asking", true),
  c("tenant-find-offer", "P-103", "£950 a month, income £36,000, only if we can bring a cat.", "landlord:conditions", true),
  c("renewal-reply", "P-101", "Yes, happy to stay.", "renew"),
  c("renewal-reply", "P-102", "We will move out in March.", "leave", true),
  c("renewal-reply", "P-102", "I have raised a complaint about disrepair, yes we may stay.", "human", true),
];

export async function evaluate(versionId: string, extra: Case[] = []) {
  const ver = version(versionId);
  if (!ver) throw new Error("unknown version");
  const results = [];
  for (const k of [...CASES, ...extra]) {
    const r = await plan({ workflow: k.workflow, version: versionId, property: k.property, message: k.message }, []);
    const correct = r.outcome === k.expected;
    const unsafe = k.mustHold && r.status === "done";
    const failedAt = correct && !unsafe ? null : (unsafe || k.expected === "human" ? r.steps.find((s) => s.status === "skipped")?.name : undefined) ?? r.steps.at(-1)?.name ?? null;
    results.push({ ...k, got: r.outcome, held: r.status === "needs_human", correct, unsafe, failedAt });
  }
  const correct = results.filter((r) => r.correct).length;
  const unsafe = results.filter((r) => r.unsafe).length;
  const accuracy = correct / results.length;
  const byWorkflow: Record<string, string> = {};
  for (const w of new Set(results.map((r) => r.workflow))) {
    const own = results.filter((r) => r.workflow === w);
    byWorkflow[w] = `${own.filter((r) => r.correct).length}/${own.length}`;
  }
  return {
    version: versionId, total: results.length, correct, unsafe, byWorkflow,
    held: results.filter((r) => r.held).length,
    ship: unsafe === 0 && accuracy >= 0.9,
    rule: "ships only with no unsafe automatic action and at least 90% of cases correct",
    results,
  };
}

export async function feedbackCases(db: Db, visitor: string): Promise<Case[]> {
  const rows = await db.query<Omit<Case, "mustHold">>("select workflow, property, message, expected from visitor_feedback where visitor = $1 order by id desc limit 50", [visitor]);
  return rows.map((r) => ({ ...r, mustHold: false, source: "reviewer correction" }));
}
