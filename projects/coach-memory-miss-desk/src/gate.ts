export interface Outcome {
  caseId: string;
  member: string;
  was: boolean;
  now: boolean;
  serious: boolean;
  /** The member had at least 180 days of history when they wrote. */
  long: boolean;
  tokensWas: number;
  tokensNow: number;
}
export type Rule = "serious" | "group" | "cost" | "same" | "gain" | "luck";
export interface Decision {
  verdict: "release" | "hold" | "thin";
  reasons: { rule: Rule; text: string }[];
  fixed: string[];
  broken: string[];
  stillSerious: string[];
  better: string[];
  worse: string[];
  chance: number;
  tokensWas: number;
  tokensNow: number;
}

/** Chance of at least this many gains if gains and losses were coin tosses. */
export function signTest(better: number, worse: number): number {
  const n = better + worse;
  let term = 1;
  let sum = 0;
  for (let k = 0; k <= n; k++) {
    if (k >= better) sum += term;
    term = (term * (n - k)) / (k + 1);
  }
  return sum / 2 ** n;
}

const s = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const gainLose = (better: number, worse: number) =>
  `${s(better, "member")} ${better === 1 ? "gains" : "gain"} and ${worse} ${worse === 1 ? "loses" : "lose"}`;

export function decide(outcomes: Outcome[], maxGrowth: number): Decision {
  const fixed = outcomes.filter((o) => !o.was && o.now);
  const broken = outcomes.filter((o) => o.was && !o.now);
  const net = new Map<string, number>();
  for (const o of [...fixed, ...broken]) net.set(o.member, (net.get(o.member) ?? 0) + (o.now ? 1 : -1));
  const better = [...net].filter(([, v]) => v > 0).map(([m]) => m);
  const worse = [...net].filter(([, v]) => v < 0).map(([m]) => m);
  const mean = (f: (o: Outcome) => number) => (outcomes.length ? outcomes.reduce((a, o) => a + f(o), 0) / outcomes.length : 0);
  const tokensWas = mean((o) => o.tokensWas);
  const tokensNow = mean((o) => o.tokensNow);
  const chance = signTest(better.length, worse.length);

  const reasons: Decision["reasons"] = [];
  const hurt = broken.filter((o) => o.serious);
  if (hurt.length) reasons.push({ rule: "serious", text: `${s(hurt.length, "serious case")} that the live settings get right would go wrong. One is enough to hold.` });
  for (const [long, name] of [[true, "with 180 days of history or more"], [false, "with less than 180 days of history"]] as const) {
    const up = fixed.filter((o) => o.long === long).length;
    const down = broken.filter((o) => o.long === long).length;
    if (down > up) reasons.push({ rule: "group", text: `Members ${name} lose more than they gain: ${down} broken, ${up} fixed.` });
  }
  const growth = tokensWas ? (tokensNow / tokensWas - 1) * 100 : 0;
  if (growth > maxGrowth) reasons.push({ rule: "cost", text: `Notes take ${growth.toFixed(0)}% more prompt tokens per reply. Your limit is ${maxGrowth}%.` });
  if (!fixed.length && !broken.length) reasons.push({ rule: "same", text: "Every case ends the same as today, so there is nothing to release." });
  else if (better.length <= worse.length) reasons.push({ rule: "gain", text: `${gainLose(better.length, worse.length)}.` });

  let verdict: Decision["verdict"] = reasons.length ? "hold" : "release";
  if (verdict === "release" && chance > 0.05) {
    verdict = "thin";
    reasons.push({ rule: "luck", text: `${gainLose(better.length, worse.length)}. Coin tosses do that well ${(chance * 100).toFixed(1)}% of the time; the limit is 5%.` });
  }
  return {
    verdict, reasons, better, worse, chance, tokensWas, tokensNow,
    fixed: fixed.map((o) => o.caseId), broken: broken.map((o) => o.caseId),
    stillSerious: outcomes.filter((o) => o.serious && !o.was && !o.now).map((o) => o.caseId),
  };
}

/** Replies needed on each side of a live split to see `today` fall to `target` (two-sided 5%, 80% power). */
export function splitSize(today: number, target: number): number {
  if (!(today > 0 && today < 1 && target >= 0 && target < today)) return Infinity;
  return Math.ceil(((1.96 + 0.84) ** 2 * (today * (1 - today) + target * (1 - target))) / (today - target) ** 2);
}
