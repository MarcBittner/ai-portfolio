import type { Ran, Requirement, Row, Test, Verdict, Workspace } from "./types";

export const LABELS: Record<Verdict, string> = {
  good: "Good evidence", defect: "Defect in build", weak: "False pass", too_strict: "Test is wrong",
  no_test: "No test", unclear: "Requirement unclear", script_error: "Script error", not_in_build: "Not in this build",
};

/** The requirement id in an address such as #SYS-201, or null. */
export const idInAddress = (hash: string): string | null =>
  /^#[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/.test(hash) ? hash.slice(1) : null;

const testsOf = (ws: Workspace, id: string) =>
  ws.tests.filter((t) => t.requirement === id).map((t) => [t.id, t.script]);

/** A result counts only for the exact requirement text, scripts and build it was made from. */
export function outOfDate(ws: Workspace, ran: Ran | null, id: string): boolean {
  if (!ran) return true;
  const text = (w: Workspace) => w.requirements.find((r) => r.id === id)?.text;
  return ws.build !== ran.ws.build || text(ws) !== text(ran.ws)
    || JSON.stringify(testsOf(ws, id)) !== JSON.stringify(testsOf(ran.ws, id));
}

/** The results of the requirements that are still in the list. */
export const rowsOf = (ws: Workspace, ran: Ran): Row[] =>
  ran.result.requirements.filter((r) => ws.requirements.some((x) => x.id === r.id));

export function headline(ws: Workspace, ran: Ran | null): { main: string; sub: string; ok: boolean } {
  if (ws.requirements.length === 0)
    return { main: "There is no requirement to test.", sub: "Add one below, or press Reset sample data.", ok: false };
  const stale = ws.requirements.filter((r) => outOfDate(ws, ran, r.id)).length;
  if (!ran || stale) {
    const s = stale === 1 ? "1 requirement has" : `${stale} requirements have`;
    return { main: `${s} no result for build ${ws.build} yet.`, ok: false,
      sub: "A result counts only for the exact requirement, script and build it was run with. Press Run all tests." };
  }
  const rows = rowsOf(ws, ran);
  const tests = ran.result.tests.filter((t) => ws.tests.some((x) => x.id === t.id));
  const passing = tests.filter((t) => t.build?.result === "pass").length;
  const good = rows.filter((r) => r.verdict === "good").length;
  const pass = `${passing} of ${tests.length} tests pass on build ${ws.build}.`;
  if (good === rows.length)
    return { main: `${pass} Every requirement has good evidence.`, ok: true,
      sub: "Correct systems pass these tests, and every broken system tried fails them." };
  const hidden = rows.filter((r) => r.verdict === "weak").map((r) => r.id);
  const broken = rows.filter((r) => r.verdict === "defect").map((r) => r.id);
  const parts = [];
  if (broken.length) parts.push(`The build breaks ${broken.join(", ")}.`);
  if (hidden.length) parts.push(`The tests for ${hidden.join(", ")} would also pass on software that breaks the requirement.`);
  if (!parts.length) parts.push("The rest is listed below with the reason.");
  return { main: `${pass} Only ${good} of ${rows.length} requirements ${good === 1 ? "has" : "have"} good evidence.`,
    sub: parts.join(" "), ok: false };
}

const ORDER: Verdict[] = ["weak", "too_strict", "script_error", "no_test", "unclear", "defect"];

/** What to open next: weak tests first, the one that misses most at the top, because they may hide a defect. */
export function nextStep(rows: Row[]): { id: string; why: string } | null {
  const rank = (r: Row) => ORDER.indexOf(r.verdict);
  const open = rows.filter((r) => rank(r) >= 0)
    .sort((a, b) => rank(a) - rank(b) || (b.tried - b.caught) - (a.tried - a.caught));
  const r = open[0];
  if (!r) return null;
  const why: Partial<Record<Verdict, string>> = {
    weak: `its test passes on ${r.tried - r.caught} of ${r.tried} systems that break the requirement`,
    too_strict: "its test fails a system that meets the requirement",
    script_error: "its test cannot run", no_test: "nothing checks it",
    unclear: "the text cannot be tested as written", defect: "the build breaks it, and the defect report is one click away",
  };
  return { id: r.id, why: why[r.verdict] ?? "" };
}

export function requirementProblem(ws: Workspace, r: Requirement): string {
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$/.test(r.id)) return "Give an id of letters, digits, dots and dashes, for example SYS-400.";
  if (ws.requirements.some((x) => x.id === r.id)) return `${r.id} is already in the list.`;
  if (!r.text.trim()) return "Write the requirement text.";
  return "";
}

export function putTest(ws: Workspace, test: Test): Workspace {
  const known = ws.tests.some((t) => t.id === test.id);
  return { ...ws, tests: known ? ws.tests.map((t) => (t.id === test.id ? test : t)) : [...ws.tests, test] };
}

export function freeTestId(ws: Workspace, requirement: string): string {
  const base = `TC-${requirement.replace(/\D+/g, "") || "1"}`.slice(0, 34);
  let id = base;
  for (let n = 2; ws.tests.some((t) => t.id === id); n++) id = `${base}-${n}`;
  return id;
}
