import { applyPatch, processBatch, report, type Flag, type Marker, type Patch, type Reading, type Report, type Rules } from "./rules.js";

export type Example =
  | { name: string; marker: Marker; value: number; unit: string; expect: { value: number; flag: Flag } }
  | { name: string; marker: Marker; value: number; unit: string; copies: number; expectReported: number };

export type ExampleResult = { name: string; passed: boolean; got: string };

export function runExamples(examples: Example[], rules: Rules): ExampleResult[] {
  return examples.map((e) => {
    const copies = "copies" in e ? e.copies : 1;
    const readings = Array.from({ length: copies }, (_, i) => ({
      id: i,
      kit: "EXAMPLE",
      member: "example",
      marker: e.marker,
      value: e.value,
      unit: e.unit,
    }));
    const results = processBatch(readings, rules);
    if ("copies" in e) {
      const reported = results.filter((r) => r.status === "reported").length;
      return { name: e.name, passed: reported === e.expectReported, got: `${reported} reported` };
    }
    const r = results[0]!;
    if (r.status !== "reported") return { name: e.name, passed: false, got: r.reason ?? r.status };
    return { name: e.name, passed: r.value === e.expect.value && r.flag === e.expect.flag, got: `${r.value} ${r.unit}, ${r.flag}` };
  });
}

export type FlagChange = { member: string; kit: string; marker: Marker; value: number; from: Flag; to: Flag };
export type Replay = { before: Report; after: Report; flagChanges: FlagChange[] };

export function replay(readings: Reading[], live: Rules, patch: Patch): Replay {
  const before = processBatch(readings, live);
  const after = processBatch(readings, applyPatch(live, patch));
  const flagChanges: FlagChange[] = [];
  after.forEach((a, i) => {
    const b = before[i]!;
    if (a.status === "reported" && b.status === "reported" && a.flag !== b.flag) {
      flagChanges.push({ member: a.member, kit: a.kit, marker: a.marker, value: a.value!, from: b.flag!, to: a.flag! });
    }
  });
  return { before: report(before), after: report(after), flagChanges };
}

export type Gate = { id: "spec" | "tests" | "review" | "approval" | "clinical"; label: string; passed: boolean; detail: string };

export type GateInput = {
  examples: Example[];
  tests: ExampleResult[];
  flagChanges: number;
  aiReviewed: boolean;
  approvedBy: string | null;
  clinicalBy: string | null;
};

export function gates(g: GateInput): Gate[] {
  const failing = g.tests.filter((t) => !t.passed).length;
  return [
    { id: "spec", label: "Spec has examples", passed: g.examples.length > 0, detail: `${g.examples.length} examples` },
    {
      id: "tests",
      label: "Automated tests",
      passed: g.tests.length > 0 && failing === 0,
      detail: failing ? `${failing} of ${g.tests.length} failing` : `${g.tests.length} of ${g.tests.length} passing`,
    },
    { id: "review", label: "Automated review", passed: g.aiReviewed, detail: g.aiReviewed ? "done for this draft" : "not run" },
    { id: "approval", label: "Engineer approval", passed: !!g.approvedBy, detail: g.approvedBy ?? "not approved" },
    {
      id: "clinical",
      label: "Clinical sign-off",
      passed: g.flagChanges === 0 || !!g.clinicalBy,
      detail: g.flagChanges === 0 ? "not needed: no flag changes" : (g.clinicalBy ?? `needed: ${g.flagChanges} flags change`),
    },
  ];
}
