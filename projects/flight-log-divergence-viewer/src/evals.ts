import { analyze, type Detector } from "./analyze";
import { parseLog } from "./log";
import { SCENARIOS, simulate, toJsonl, type Scenario } from "./sim";

export const SEEDS = Array.from({ length: 10 }, (_, i) => i + 1);
export const MAX_DELAY = 60;

export interface Score { scenario: Scenario; title: string; correct: number; total: number; medianDelay: number | null }

/** A fault flight passes when the right axis is flagged within 60 s after the injected problem; a clean flight passes when nothing is. */
export function score(detector: Detector): Score[] {
  return (Object.keys(SCENARIOS) as Scenario[]).map((scenario) => {
    const truth = SCENARIOS[scenario];
    const delays: number[] = [];
    let correct = 0;
    for (const seed of SEEDS) {
      const log = parseLog(toJsonl(simulate(scenario, seed)));
      const first = analyze(log, detector).first;
      if (!truth.axis) {
        correct += first ? 0 : 1;
        continue;
      }
      // simulate() shifts commands and onset together by up to 8 s
      const onset = truth.onset + (log.commands[0].t - 60);
      if (first && first.axis === truth.axis && first.t >= onset && first.t - onset <= MAX_DELAY) {
        correct++;
        delays.push(first.t - onset);
      }
    }
    delays.sort((a, b) => a - b);
    return { scenario, title: truth.title, correct, total: SEEDS.length, medianDelay: delays.length ? delays[Math.floor(delays.length / 2)] : null };
  });
}

export function gate(candidate: Detector) {
  const rows = score(candidate);
  const failing = rows.filter((r) => r.correct < r.total).map((r) => r.title);
  return { candidate, rows, ships: failing.length === 0, failing };
}
