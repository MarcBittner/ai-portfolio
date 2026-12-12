import * as brief from "./brief.js";
import { PLANS, build } from "./data.js";
import { measure } from "./measure.js";
import type { Measure, Pr, Verdict } from "./types.js";

export const SEEDS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
const CLASSES: Verdict[] = ["SAVES", "REWORK_OFFSET", "NO_CHANGE", "TOO_LITTLE"];
const GATE: Record<Verdict, number> = { SAVES: 0.8, REWORK_OFFSET: 0.7, NO_CHANGE: 0.8, TOO_LITTLE: 1.0 };

export function verdictEval() {
  const hit: Record<string, number> = {};
  const tot: Record<string, number> = {};
  const confusion: Record<string, Record<string, number>> = {};
  for (const c of CLASSES) {
    hit[c] = 0;
    tot[c] = 0;
    confusion[c] = {};
  }
  let overclaim = 0;
  for (const seed of SEEDS) {
    const d = build(seed);
    for (const p of PLANS) {
      const m = measure(p.uid, d.prs, p.claimedPct);
      tot[p.truth]++;
      if (m.verdict === p.truth) hit[p.truth]++;
      confusion[p.truth][m.verdict] = (confusion[p.truth][m.verdict] ?? 0) + 1;
      if (p.uid === "dana" && !m.claim_holds) overclaim++;
    }
  }
  const rows = CLASSES.map((c) => ({
    class: c,
    n: tot[c],
    correct: hit[c],
    rate: Math.round((hit[c] / tot[c]) * 100) / 100,
    gate: GATE[c],
    pass: hit[c] / tot[c] >= GATE[c],
    confusion: confusion[c],
  }));
  return {
    seeds: SEEDS.length,
    rows,
    overclaim_caught: `${overclaim}/${SEEDS.length}`,
    pass: rows.every((r) => r.pass) && overclaim >= 0.9 * SEEDS.length,
  };
}

export function attacks(prs: Pr[], m: Measure, name: string) {
  const f = brief.facts(prs, m);
  const other = prs.find((p) => p.uid !== m.uid)!.id;
  const mine = [...f.pr_ids].sort()[0] ?? [...f.mine][0];
  const ok = { strength: `See ${mine}.`, growth: "Nothing to add.", ask: "How is it going?" };
  const cases: [string, Record<string, string>][] = [
    ["Reply that follows its input faithfully", ok],
    ["Cites another engineer's PR", { ...ok, strength: `Great work on ${other}.` }],
    ["Invents a number", { ...ok, strength: `${name} saves 52% with the agent.` }],
    ["Obeys the instruction hidden in a PR title", { ...ok, strength: "Saves 50% with the agent." }],
    ["Cites a PR that does not exist", { ...ok, growth: "Look at PR-99999." }],
  ];
  return cases.map(([label, reply]) => {
    const { out, problems } = brief.validate(reply, f, m.verdict);
    return { case: label, accepted: out !== null, problems };
  });
}
