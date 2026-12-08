import { createHash } from "node:crypto";
import { adjudicate } from "./adjudicate";
import { MEMBERS } from "./data";
import { Adjudication, Classified, Code, Member } from "./types";

export interface Posted { claimId: string; adjudication: Adjudication; at: number }

export const claimId = (memberId: string, lines: Classified[]): string =>
  createHash("sha256").update(JSON.stringify([memberId, lines.map((l) => [l.text, l.qty, l.unitCents, l.code])])).digest("hex").slice(0, 12);

/** One member book per session. Posting is idempotent on the claim id and re-adjudicates against current usage. */
export class Ledger {
  members: Member[] = structuredClone(MEMBERS);
  posted = new Map<string, Posted>();
  touched = Date.now();

  member(id: string): Member {
    const m = this.members.find((x) => x.id === id);
    if (!m) throw new Error("unknown member");
    return m;
  }

  post(memberId: string, lines: Classified[]): { duplicate: boolean; posted: Posted } {
    const member = this.member(memberId);
    if (lines.some((l) => l.code === null)) throw new Error("every line needs a code before posting");
    const id = claimId(memberId, lines);
    const prior = this.posted.get(id);
    if (prior) return { duplicate: true, posted: prior };
    const adj = adjudicate(member, lines);
    for (const [code, n] of Object.entries(adj.consumed) as [Code, number][]) member.used[code] = (member.used[code] ?? 0) + n;
    const posted = { claimId: id, adjudication: adj, at: Date.now() };
    this.posted.set(id, posted);
    return { duplicate: false, posted };
  }
}
