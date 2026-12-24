import type { MeasuredChange, Measurement } from "../engine/measure.ts";
import { isCode, isTestSupport } from "../engine/paths.ts";
import type { Files } from "../engine/types.ts";
import { isAgent, partOf, type Policy, protectedBy } from "./policy.ts";
import { partReports } from "./rights.ts";
import { weakened } from "./weakened.ts";

export type Outcome = "merge" | "person" | "blocked" | "not an agent";

export interface Decision {
  outcome: Outcome;
  reasons: string[];
  parts: string[];
  /** Wrong changes that every test accepts in the touched parts that need a person. */
  wouldPass: MeasuredChange[];
  /** Wrong changes that the edited tests no longer catch. */
  lost: MeasuredChange[];
  testRuns: number;
  seconds: number;
}

export interface GateInput {
  before: Files;
  after: Files;
  /** The policy of the target branch. A request cannot bring its own rights. */
  policy: Policy;
  author?: string;
  measure: (files: Files, only: string[]) => Promise<Measurement>;
}

export const changedPaths = (before: Files, after: Files): string[] => [...new Set([...Object.keys(before), ...Object.keys(after)])].filter((path) => before[path] !== after[path]).sort();

const LIST_REASON: Record<string, string> = {
  CI: "CI decides what is checked", infrastructure: "infrastructure", secrets: "secrets", payments: "payments", rights: "the rights themselves", "added by you": "a path your team added",
};

export async function gate({ before, after, policy, author, measure }: GateInput): Promise<Decision> {
  const started = performance.now();
  const paths = changedPaths(before, after);
  const parts = [...new Set(paths.flatMap((path) => partOf(path, policy)?.name ?? []))];
  let testRuns = 0;
  const decide = (outcome: Outcome, reasons: string[], more: Partial<Decision> = {}): Decision =>
    ({ outcome, reasons, parts, wouldPass: [], lost: [], testRuns, seconds: (performance.now() - started) / 1000, ...more });

  if (!isAgent(author, policy)) return decide("not an agent", ["This merge request was not made by an agent. The ordinary review applies."]);
  if (paths.length === 0) return decide("merge", ["Nothing changes."]);

  const forPerson = paths.flatMap((path) => {
    const category = protectedBy(path, policy);
    if (category) return [`${path} is on the fixed list: ${LIST_REASON[category]}. Always a person.`];
    if (!partOf(path, policy)) return [`${path} belongs to no measured part.`];
    return isCode(path) || isTestSupport(path) ? [] : [`${path} is not code, so no test run can judge it.`];
  });
  const editedTests = paths.filter(isTestSupport);
  if (forPerson.length > 0 && editedTests.length === 0) return decide("person", forPerson);

  const touched = (files: Files) => Object.keys(files).filter((path) => isCode(path) && !isTestSupport(path) && parts.includes(partOf(path, policy)?.name ?? ""));
  const run = async (files: Files, only: string[]) => {
    const measured = await measure(files, only);
    testRuns += measured.runs.done + measured.runs.unchanged;
    return measured;
  };

  const old = await run(before, touched(before));
  let redefined: string[] = [];
  if (editedTests.length > 0) {
    const mixed = Object.fromEntries([...Object.entries(before).filter(([path]) => !isTestSupport(path)), ...Object.entries(after).filter(([path]) => isTestSupport(path))]);
    const found = weakened(old, await run(mixed, touched(before)));
    if (found.lost.length > 0 && found.redefined.length === 0) {
      return decide("blocked", [`With the edited tests, ${found.lost.length} wrong ${found.lost.length === 1 ? "change is" : "changes are"} no longer caught on the old code.`], { lost: found.lost });
    }
    redefined = found.redefined.map((test) => `The request changes what an existing test demands: ${test}. A person confirms the new requirement.`);
  }
  if (forPerson.length > 0) return decide("person", [...forPerson, ...redefined]);

  const now = await run(after, touched(after));
  if (now.failing.length > 0) return decide("blocked", now.failing.map((test) => `This test fails with the change: ${test.key} (${test.error})`));

  const known = new Set(old.changes.map((change) => change.key));
  const reasons = [...redefined];
  const wouldPass: MeasuredChange[] = [];
  const reports = partReports(now, policy, []);
  for (const name of parts) {
    const recorded = policy.parts[name];
    const report = reports.find((part) => part.name === name);
    if (recorded?.right !== "agents") {
      reasons.push(`${name}: a person must approve. ${recorded?.why ?? "It was never measured."}`);
      wouldPass.push(...(report?.through ?? []));
    } else if (report?.right !== "agents") {
      reasons.push(`${name}: with this change the part loses its right. ${report?.why ?? "Nothing is left to measure."}`);
      wouldPass.push(...(report?.through ?? []));
    } else {
      const fresh = report.through.filter((change) => !known.has(change.key));
      if (fresh.length === 0) continue;
      reasons.push(`${name}: the new code brings ${fresh.length} wrong ${fresh.length === 1 ? "change" : "changes"} that no test notices.`);
      wouldPass.push(...fresh);
    }
  }
  if (reasons.length > 0) return decide("person", reasons, { wouldPass });
  return decide("merge", [`Every file is in a part where agents may merge (${parts.join(", ")}), all tests pass, and no edited test became weaker.`]);
}
