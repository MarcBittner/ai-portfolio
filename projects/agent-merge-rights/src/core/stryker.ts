import { parse, placeAt } from "../engine/changes.ts";
import type { MeasuredChange, Measurement, Result } from "../engine/measure.ts";
import type { Kind } from "../engine/types.ts";

interface Position { line: number; column: number }
interface Mutant { id: string; mutatorName: string; replacement?: string; status: string; statusReason?: string; location: { start: Position; end: Position } }
interface Report { schemaVersion?: string; projectRoot?: string; framework?: { version?: string }; files: Record<string, { source: string; mutants: Mutant[] }> }

const RESULTS: Record<string, Result> = { Killed: "caught", Timeout: "timed out", Survived: "got through", NoCoverage: "not reached", Ignored: "skipped by a comment" };

function kindOf(mutant: Mutant, before: string): Kind {
  const after = mutant.replacement ?? "";
  switch (mutant.mutatorName) {
    case "EqualityOperator": return /[<>]/.test(before) && before.replace(/[<>]=?/, "") === after.replace(/[<>]=?/, "") && sameSide(before, after) ? "boundary" : "comparison";
    case "ConditionalExpression": return "comparison";
    case "ArithmeticOperator": case "AssignmentOperator": case "UpdateOperator": case "UnaryOperator": return "arithmetic";
    case "BooleanLiteral": case "LogicalOperator": return "boolean";
    default: return "other";
  }
}
const sameSide = (a: string, b: string) => a.includes("<") === b.includes("<");

/** Reads the JSON report of Stryker, whatever language of the family it was made for. */
export function readStryker(text: string): Measurement {
  let report: Report;
  try {
    report = JSON.parse(text) as Report;
  } catch {
    throw new Error("This file is not JSON. Stryker writes reports/mutation/mutation.json.");
  }
  if (!report || typeof report !== "object" || !report.files || typeof report.files !== "object") throw new Error("This is not a mutation report: it has no \"files\".");
  const changes: MeasuredChange[] = [];
  const ignored: string[] = [];
  for (const [path, { source, mutants }] of Object.entries(report.files)) {
    const file = relative(path, report.projectRoot);
    if (typeof source !== "string" || !Array.isArray(mutants)) throw new Error(`The report has no source or no mutants for ${file}.`);
    const tree = parse(file, source);
    const starts = tree.getLineStarts();
    const seen = new Map<string, number>();
    mutants.forEach((mutant, n) => {
      const result = RESULTS[mutant.status];
      if (!result) return;
      if (mutant.status === "Ignored" && /excluded mutation/i.test(mutant.statusReason ?? "")) return void ignored.push(file);
      const at = ({ line, column }: Position) => (starts[line - 1] ?? 0) + column - 1;
      const [start, end] = [at(mutant.location.start), at(mutant.location.end)];
      const before = source.slice(start, end);
      const { place, constant } = placeAt(tree, start);
      const after = mutant.replacement ?? mutant.mutatorName;
      const base = `${file} | ${place} | ${before.replace(/\s+/g, " ").slice(0, 200)} -> ${after.replace(/\s+/g, " ").slice(0, 200)}`;
      const count = (seen.get(base) ?? 0) + 1;
      seen.set(base, count);
      changes.push({
        file, n, kind: kindOf(mutant, before), start, end, line: mutant.location.start.line, place, ...(constant ? { constant } : {}),
        before, after, replacement: after, key: count > 1 ? `${base} | ${count}` : base, result,
      });
    });
  }
  return { changes, ignored, tests: [], unstable: [], failing: [], skipped: [], lines: {}, runs: { unchanged: 0, done: 0, withoutPlan: 0 }, seconds: 0 };
}

function relative(path: string, root: string | undefined): string {
  const clean = path.replaceAll("\\", "/");
  const base = root?.replaceAll("\\", "/").replace(/\/$/, "");
  return base && clean.startsWith(`${base}/`) ? clean.slice(base.length + 1) : clean.replace(/^\.\//, "");
}
