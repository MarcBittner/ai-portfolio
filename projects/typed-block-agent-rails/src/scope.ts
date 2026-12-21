export type Request = { id: string; ask: string; value: number; confidence: number; effort: number; slice: string };

export const REQUESTS: Request[] = [
  { id: "r1", ask: "Members want to pay once and get every course", value: 9, confidence: 0.8, effort: 8, slice: "One bundle price on the existing payment block; no new checkout" },
  { id: "r2", ask: "Hosts want a member directory with search", value: 6, confidence: 0.9, effort: 3, slice: "Listing only, public flag per member, no search yet" },
  { id: "r3", ask: "Hosts want to reuse a space as a template", value: 7, confidence: 0.6, effort: 5, slice: "Copy blocks to a new space; leave members behind" },
  { id: "r4", ask: "Add live video inside events", value: 8, confidence: 0.3, effort: 13, slice: "Link to an external call; embed later" },
];

export const score = (r: Request) => Math.round(((r.value * r.confidence) / r.effort) * 100) / 100;

export function rank(requests: Request[], budget: number) {
  const sorted = [...requests].sort((a, b) => score(b) - score(a) || a.id.localeCompare(b.id));
  let left = budget;
  return sorted.map((r) => {
    const take = r.effort <= left;
    if (take) left -= r.effort;
    return { ...r, score: score(r), take, remaining: left };
  });
}
