import type { PGlite } from "@electric-sql/pglite";
import type { EvalCase } from "./data";
import { retrieve, type Retrieval, type Settings } from "./retrieval";

export interface CaseResult { case: EvalCase; found: string[]; missed: string[]; harmful: string[]; used: string[] }
export interface Run { cases: CaseResult[]; recall: number; harmful: number; tokens: number; ms: number }

export async function run(db: PGlite, cases: EvalCase[], s: Settings): Promise<Run> {
  const out: CaseResult[] = [];
  const timings: number[] = [];
  let tokens = 0, wanted = 0, hit = 0;
  for (const c of cases) {
    const r: Retrieval = await retrieve(db, c.member, c.message, s);
    const used = r.used.map((x) => x.id);
    const found = c.needed.filter((id) => used.includes(id));
    out.push({
      case: c, used, found,
      missed: c.needed.filter((id) => !used.includes(id)),
      harmful: r.used.filter((x) => x.outdated || x.blocked).map((x) => x.id),
    });
    wanted += c.needed.length;
    hit += found.length;
    tokens += r.tokens;
    timings.push(r.ms);
  }
  timings.sort((a, b) => a - b);
  return {
    cases: out,
    recall: wanted ? hit / wanted : 0,
    harmful: out.filter((x) => x.harmful.length).length,
    tokens: cases.length ? tokens / cases.length : 0,
    ms: timings[Math.floor(timings.length / 2)] ?? 0,
  };
}

export const MIN_CASES = 5;
export const TOKEN_ALLOWANCE = 0.2;

export interface Verdict { ship: boolean; title: string; reasons: string[] }

export function decide(live: Run, next: Run): Verdict {
  const reasons: string[] = [];
  if (next.cases.length < MIN_CASES) reasons.push(`Only ${next.cases.length} test questions; at least ${MIN_CASES} are needed.`);
  if (next.harmful) reasons.push(`${next.harmful} question(s) pull in an outdated memory or one the member asked not to hear.`);
  if (next.recall < live.recall) reasons.push("It finds fewer of the needed memories than the live version.");
  const lost = next.cases.filter((c) => c.missed.some((id) => live.cases.find((l) => l.case.id === c.case.id)?.found.includes(id)));
  if (lost.length) reasons.push(`${lost.length} question(s) lose a memory the live version found.`);
  if (next.tokens > live.tokens * (1 + TOKEN_ALLOWANCE)) reasons.push(`The memory block is more than ${TOKEN_ALLOWANCE * 100}% longer than the live one.`);
  return reasons.length
    ? { ship: false, title: "Hold the new version", reasons }
    : { ship: true, title: "The new version can ship", reasons: ["It finds at least as much, raises nothing it should not, and stays within the length allowance."] };
}

export const costPerThousand = (tokens: number, pricePerMillion: number): number => (tokens * 1000 * pricePerMillion) / 1e6;
