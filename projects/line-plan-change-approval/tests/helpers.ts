import { samplePlan, type Field } from "../src/domain/data";
import { verdict, type Proposal } from "../src/domain/rules";
import { decide, edit, newSession, startRequest, type Session } from "../src/domain/session";

export function prop(id: number, itemId: number, field: Field, to: number | string): Proposal {
  const item = samplePlan()[itemId - 1];
  return { id, itemId, field, from: item[field], to, reason: "Test." };
}

// Items 2, 3 and 4 are everything made from the wool blend.
export const offWool = () => [
  prop(1, 2, "fabric", "cotton canvas"),
  prop(2, 3, "fabric", "cotton twill"),
  prop(3, 4, "fabric", "cotton canvas"),
];

export function started(proposals: Proposal[]) {
  const s = newSession();
  startRequest(s, { key: "t", text: "A test request", sentence: false, note: "", steps: [], proposals });
  return s;
}

export function yes(s: Session, proposalId: number, who = "lead") {
  const p = s.request!.proposals.find((x) => x.id === proposalId)!;
  const others = s.request!.proposals.filter((x) => x.status === "waiting" && x.id !== p.id);
  const v = verdict(s.items, p, others);
  const set = [p, ...others.filter((x) => v.with.includes(x.id))];
  const versions = Object.fromEntries(set.map((x) => [x.itemId, s.items[x.itemId - 1].version]));
  return decide(s, { proposalId, yes: true, with: v.with, versions, who });
}

export const versionOf = (s: Session, itemId: number) => s.items[itemId - 1].version;

export function hand(s: Session, itemId: number, field: Field, to: number | string, who = "lead") {
  return edit(s, { itemId, field, to, version: s.items[itemId - 1].version, who });
}
