import { CATALOG, garment } from "./data";
import type { Area, Category, Change, Customer, Garment, Pick, Signal } from "./types";

export const CATEGORIES: Category[] = ["jeans", "trousers", "top", "dress", "jacket"];

const STEP: Record<Area, [slight: number, strong: number]> = {
  inseam: [1.5, 2.5], sleeve: [1, 1.5], length: [2, 3.5], waist: [0.5, 1], shoulder: [0.5, 0.75],
};
/** Beyond this many inches from her target the item cannot ship without a stylist's written reason. */
export const LIMIT: Record<Area, number> = { inseam: 1.25, sleeve: 1, length: 2.5, waist: 0.75, shoulder: 0.5 };

export const LABEL: Record<Area, string> = {
  inseam: "inseam", sleeve: "sleeve", length: "dress length", waist: "waist ease", shoulder: "shoulder ease",
};

const round = (n: number) => Math.round(n * 100) / 100;
const inches = (n: number) => `${round(n)} in`;

export function applyFeedback(customer: Customer, signals: Signal[]) {
  const target = { ...customer.target };
  const moves: { area: Area; from: number; to: number; evidence: string }[] = [];
  for (const s of signals) {
    const worn = garment(s.itemId)?.fit[s.area];
    if (worn === undefined) continue;
    const step = STEP[s.area][s.strong ? 1 : 0];
    const from = target[s.area];
    let to = from;
    if (s.direction === "good") to = worn;
    else if (s.direction === "too_long" || s.direction === "too_loose") to = Math.min(from, worn - step);
    else to = Math.max(from, worn + step);
    target[s.area] = round(to);
    if (round(to) !== from) moves.push({ area: s.area, from, to: round(to), evidence: s.evidence });
  }
  return { target, moves };
}

export function assess(item: Garment, customer: Customer, target: Customer["target"]): Pick {
  const reasons: string[] = [];
  const problems: string[] = [];
  let score = 100;
  for (const [area, value] of Object.entries(item.fit) as [Area, number][]) {
    // Short sleeves are a style, not a short fit.
    if (area === "sleeve" && value < 18) continue;
    const gap = value - target[area];
    const over = Math.abs(gap) / LIMIT[area];
    score -= over * 12;
    const dim = area === "waist" || area === "shoulder";
    if (over > 1)
      problems.push(
        dim
          ? `${LABEL[area]} is ${inches(Math.abs(gap))} ${gap > 0 ? "looser" : "tighter"} than she wants`
          : `${LABEL[area]} ${inches(value)} is ${inches(Math.abs(gap))} too ${gap > 0 ? "long" : "short"}`,
      );
    else if (!dim) reasons.push(`${LABEL[area]} ${inches(value)}, her target ${inches(target[area])}`);
  }
  const liked = item.styles.filter((s) => customer.likes.includes(s));
  score += liked.length * 4;
  if (liked.length) reasons.push(`matches her ${liked.join(" and ")} style`);
  if (!reasons.length && !problems.length) reasons.push("waist and shoulders within her range");
  score -= problems.length * 40;
  return { garment: item, score: Math.round(score), reasons, problems };
}

export function ranked(category: Category, customer: Customer, target: Customer["target"]): Pick[] {
  return CATALOG.filter((x) => x.category === category && !customer.lastBox.includes(x.id))
    .map((x) => assess(x, customer, target))
    .sort((a, b) => b.score - a.score || a.garment.id.localeCompare(b.garment.id));
}

export function buildBox(customer: Customer, signals: Signal[]) {
  const { target, moves } = applyFeedback(customer, signals);
  const options = Object.fromEntries(CATEGORIES.map((c) => [c, ranked(c, customer, target)])) as Record<Category, Pick[]>;
  const box = CATEGORIES.map((c) => options[c][0]);
  const changes: Change[] = [];
  CATEGORIES.forEach((c, i) => {
    const before = ranked(c, customer, customer.target)[0];
    const after = box[i];
    if (before.garment.id === after.garment.id) return;
    const old = assess(before.garment, customer, target);
    changes.push({
      category: c,
      from: before.garment.name,
      to: after.garment.name,
      why: old.problems[0] ?? "a weaker match on her updated measurements",
    });
  });
  return { target, moves, box, options, changes };
}

export type Decision = { itemId: string; approved: boolean; overrideReason?: string };

/** The send gate: five distinct categories, every item approved, and no poor fit without a written reason. */
export function checkSend(customer: Customer, signals: Signal[], decisions: Decision[]) {
  const { target } = applyFeedback(customer, signals);
  const blocks: string[] = [];
  const seen = new Set<Category>();
  const overrides: { item: string; problem: string; reason: string }[] = [];
  for (const d of decisions) {
    const item = garment(d.itemId);
    if (!item) {
      blocks.push(`Unknown item ${d.itemId}`);
      continue;
    }
    seen.add(item.category);
    if (!d.approved) blocks.push(`${item.name}: not approved yet`);
    const { problems } = assess(item, customer, target);
    if (problems.length) {
      const reason = d.overrideReason?.trim() ?? "";
      if (reason.length < 10) blocks.push(`${item.name}: ${problems[0]}. Swap it or write why it should ship (10+ characters).`);
      else overrides.push({ item: item.name, problem: problems[0], reason: reason.slice(0, 200) });
    }
  }
  if (decisions.length !== CATEGORIES.length || seen.size !== CATEGORIES.length)
    blocks.push("A box needs one item from each of the five categories");
  return { ok: blocks.length === 0, blocks, overrides };
}
