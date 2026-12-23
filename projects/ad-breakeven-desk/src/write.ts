import { check, type Problem } from "./check.ts";
import { PRODUCT as p } from "./offer.ts";

export type Angle = "routine" | "ingredient" | "offer" | "guarantee" | "taste";

export const ANGLE_LABEL: Record<Angle, string> = {
  routine: "Night routine",
  ingredient: "What is in it",
  offer: "First order offer",
  guarantee: "Risk-free trial",
  taste: "Taste",
};

export interface Ad {
  id: string;
  batch: number;
  angle: Angle;
  headline: string;
  text: string;
  problems: Problem[];
  repaired: boolean;
}

const LINES: Record<Angle, [string, string][]> = {
  routine: [
    ["A calmer last hour", `Swap the late snack for a warm ${p.flavor} drink with ${p.magnesiumMg} mg of magnesium.`],
    ["Screens off, mug on", `Make one small night habit: a ${p.flavor} magnesium drink, 0 g added sugar.`],
  ],
  ingredient: [
    [`${p.magnesiumMg} mg magnesium, 0 g added sugar`, `One scoop in water. ${p.servings} servings in every tub.`],
    ["Read the label first", `${p.magnesiumMg} mg of magnesium per serving and 0 g added sugar. That is the pitch.`],
  ],
  offer: [
    [`${p.discountPct}% off your first tub`, `${p.servings} nights of ${p.flavor} magnesium drink, ${p.discountPct}% off your first order.`],
    ["First tub costs less", `Try the night drink at ${p.discountPct}% off, with ${p.guaranteeDays} days to send it back.`],
  ],
  guarantee: [
    [`Try it for ${p.guaranteeDays} days`, `Not for you? ${p.guaranteeDays}-day money-back guarantee on your tub.`],
    ["Empty tub? Still refundable", `You have ${p.guaranteeDays} days to decide. Money back if it is not for you.`],
  ],
  taste: [
    ["Tastes like tart cherry", `A ${p.flavor} night drink with 0 g added sugar. No pills to swallow.`],
    ["Not another chalky powder", `${p.flavor[0].toUpperCase()}${p.flavor.slice(1)}, stirred into water. ${p.magnesiumMg} mg of magnesium.`],
  ],
};

// Overreaching drafts that a fast writer produces; the checker has to stop them.
const RISKY: [Angle, string, string][] = [
  ["routine", "Cure insomnia tonight", "Clinically proven to knock you out. Guaranteed sleep or it is free."],
  ["offer", "50% off ends at midnight", "Doctors love it. Are you still lying awake? Order now."],
];

const make = (id: string, batch: number, angle: Angle, headline: string, text: string): Ad =>
  ({ id, batch, angle, headline, text, problems: check(headline, text), repaired: false });

export function firstBatch(): Ad[] {
  const clean = (Object.keys(LINES) as Angle[]).map((a, i) => make(`A${i + 1}`, 1, a, ...LINES[a][0]));
  const risky = RISKY.map(([a, h, t], i) => make(`A${clean.length + i + 1}`, 1, a, h, t));
  return [...clean, ...risky];
}

export function repair(ad: Ad, taken: string[]): Ad {
  const spare = LINES[ad.angle].find(([h]) => !taken.includes(h));
  if (!spare) return ad;
  const [headline, text] = spare;
  return { ...ad, headline, text, problems: check(headline, text), repaired: true };
}

export function nextBatch(ads: Ad[], winners: Angle[]): Ad[] {
  const batch = Math.max(0, ...ads.map((a) => a.batch)) + 1;
  const used = new Set(ads.map((a) => a.headline));
  const out: Ad[] = [];
  let n = ads.length;
  for (const angle of new Set(winners)) {
    const spare = LINES[angle].find(([h]) => !used.has(h));
    const [headline, text] = spare ?? variation(angle, batch);
    if (!used.has(headline)) out.push(make(`A${++n}`, batch, angle, headline, text));
  }
  return out;
}

function variation(angle: Angle, batch: number): [string, string] {
  const [headline, text] = LINES[angle][batch % LINES[angle].length];
  const opener = ["Tonight: ", "New: ", "Still here: "][batch % 3];
  return [`${opener}${headline}`.slice(0, 40), text];
}
