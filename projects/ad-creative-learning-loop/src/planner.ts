import { BRAND, HOOKS, type ChannelId, type HookType } from "./brand.ts";
import type { Lesson, Observed } from "./learn.ts";

export interface Slot {
  hook: HookType;
  asset: string;
  cite: boolean;
  why: string;
}

const TEMPLATES: Record<ChannelId, Record<HookType, string[]>> = {
  paid_social: {
    problem: ["Sunscreen that feels like a chore? This one rubs in clear and fits in a pocket.", "Hate the white cast? Zinc only, rubs in clear on most skin tones."],
    proof: ["4.7 stars from 2,300 reviews. The sunscreen stick people actually reapply.", "“No white cast. I checked in the car mirror.” 4.7 stars from 2,300 reviews."],
    offer: ["Three sticks for $45. One for the car, one for the bag, one for the kid.", "Try it for 30 days. If you still hate sunscreen, your money back."],
    curiosity: ["The reason you skip sunscreen is not the sun.", "Why does a pocket-size stick beat the big bottle?"],
    how_to: ["Swipe, rub, done. SPF 30 in ten seconds, no greasy hands.", "Twist it up, swipe your face, go back to the water."],
  },
  short_video: {
    problem: ["POV: your kid sees the sunscreen bottle", "Greasy hands, white cast, sand stuck to both"],
    proof: ["2,300 reviews and this is the one that made me laugh", "4.7 stars, tested on the least patient kid alive"],
    offer: ["3 for $45 and I keep one in every bag", "30-day money back if you still hate it"],
    curiosity: ["Why I stopped buying the big bottle", "The ten-second beach trick nobody told me"],
    how_to: ["How to sunscreen a squirming kid in ten seconds", "Swipe, rub, done. Watch it go clear"],
  },
  email: {
    problem: ["You skip sunscreen. We get it.", "Greasy hands are optional now"],
    proof: ["4.7 stars from 2,300 people", "“First one my kid doesn’t run from”"],
    offer: ["3 for $45, this week", "30 days to change your mind"],
    curiosity: ["The sunscreen nobody runs from", "Why the stick beats the bottle"],
    how_to: ["Ten seconds, no greasy hands", "Swipe, rub, done"],
  },
};

export function templateLine(channel: ChannelId, hook: HookType, round: number, slot: number): string {
  const list = TEMPLATES[channel][hook];
  return list[(round + slot) % list.length];
}

function tries(obs: Observed[], hook: HookType): number {
  return obs.filter((o) => o.variant.hook === hook).length;
}

// Two slots exploit approved lessons, one keeps exploring the least-tried hook that is not marked avoid.
export function planBatch(channel: ChannelId, obs: Observed[], lessons: Lesson[], round: number): Slot[] {
  const mine = lessons.filter((l) => l.channel === channel && l.status === "approved");
  const chObs = obs.filter((o) => o.variant.channel === channel);
  const avoidHooks = new Set(mine.filter((l) => l.feature === "hook" && l.direction === "avoid").map((l) => l.value));
  const doHooks = mine.filter((l) => l.feature === "hook" && l.direction === "do").sort((a, b) => b.lift - a.lift).map((l) => l.value as HookType);
  const avoidAssets = new Set(mine.filter((l) => l.feature === "asset" && l.direction === "avoid").map((l) => l.value));
  const doAsset = mine.filter((l) => l.feature === "asset" && l.direction === "do").sort((a, b) => b.lift - a.lift)[0]?.value;
  const cite = mine.some((l) => l.feature === "proof" && l.value === "yes" && l.direction === "do");

  const candidates = HOOKS.map((h) => h.id).filter((h) => !avoidHooks.has(h));
  const byTries = [...candidates].sort((a, b) => tries(chObs, a) - tries(chObs, b) || HOOKS.findIndex((h) => h.id === a) - HOOKS.findIndex((h) => h.id === b));
  const assetsOk = BRAND.assets.filter((a) => !avoidAssets.has(a.kind));
  const pickAsset = (i: number) => (doAsset ? BRAND.assets.find((a) => a.kind === doAsset)!.id : assetsOk[(round + i) % assetsOk.length].id);

  const slots: Slot[] = [];
  if (doHooks.length) {
    slots.push({ hook: doHooks[0], asset: pickAsset(0), cite, why: "exploit: best approved lesson" });
    slots.push({ hook: doHooks[1] ?? doHooks[0], asset: pickAsset(1), cite, why: doHooks[1] ? "exploit: second approved lesson" : "exploit: new wording of the winner" });
    const explore = byTries.find((h) => !doHooks.includes(h)) ?? byTries[0];
    slots.push({ hook: explore, asset: pickAsset(2), cite: false, why: "explore: least-tried hook" });
  } else {
    for (let i = 0; i < 3; i++) {
      slots.push({ hook: byTries[i % byTries.length], asset: pickAsset(i), cite, why: chObs.length ? "explore: no approved lesson yet" : "first batch: spread across hook types" });
    }
  }
  return slots;
}

export function priorWinners(channel: ChannelId, obs: Observed[], k = 2): Observed[] {
  return obs
    .filter((o) => o.variant.channel === channel)
    .sort((a, b) => b.result.rate - a.result.rate)
    .slice(0, k);
}
