import { expect, test } from "vitest";
import { build, judge } from "./graph";
import { bestPlan, candidates, freed, shortlist, usualPlan } from "./plan";
import { DEFAULT_POLICY, sample } from "./sample";
import type { Change, Fix, Import, Package, Policy, Repo, SourceFile } from "./types";

/* Worked out on paper.

   shared: index(10) re-exports a(100) and b(200), and only docs uses b
   forms:  index(10) re-exports x(300). x takes a from shared's entry. Inside forms, x uses deep(400), deep uses deeper(500)
   docs:   index(10) re-exports y(50). y takes b from shared's entry and reaches past forms' entry into deep
   billing: index(10) imports nothing. No tests.
   Test minutes: shared 1, forms 4, docs 8, billing 2 */
const imp = (to: string, ...names: string[]): Import => ({ to, names });
const file = (path: string, lines: number, imports: Import[] = [], reexports: Record<string, string> = {}): SourceFile =>
  ({ path, lines, imports, exports: [], reexports });
const pkg = (name: string, minutes: number, owner = name, tested = true): Package =>
  ({ name, dir: name, entry: `${name}/index.ts`, publicFiles: [], owner, tested, minutes });
const repo: Repo = {
  owners: {},
  packages: [pkg("shared", 1), pkg("forms", 4), pkg("docs", 8), pkg("billing", 2, "billing", false)],
  files: [
    file("shared/index.ts", 10, [imp("shared/a.ts", "a"), imp("shared/b.ts", "b")], { a: "shared/a.ts", b: "shared/b.ts" }),
    file("shared/a.ts", 100), file("shared/b.ts", 200),
    file("forms/index.ts", 10, [imp("forms/x.ts", "x")], { x: "forms/x.ts" }),
    file("forms/x.ts", 300, [imp("shared/index.ts", "a"), imp("forms/deep.ts", "deep")]),
    file("forms/deep.ts", 400, [imp("forms/deeper.ts", "deeper")]), file("forms/deeper.ts", 500),
    file("docs/index.ts", 10, [imp("docs/y.ts", "y")], { y: "docs/y.ts" }),
    file("docs/y.ts", 50, [imp("shared/index.ts", "b"), imp("forms/deep.ts", "deep")]),
    file("billing/index.ts", 10),
  ],
};
const policy: Policy = { contextLines: 1000, verifyMinutes: 12, protectedPaths: ["**/migrations/**"] };
const c = (...files: string[]): Change => ({ id: files.join(), title: "", files });
const close: Fix = { kind: "close", id: "close", consumer: "docs", provider: "forms", imports: 1, days: 1 };
const split: Fix = { kind: "split", id: "split", provider: "shared", imports: 2, days: 1 };
const splitForms: Fix = { kind: "split", id: "splitForms", provider: "forms", imports: 1, days: 1 };
const move: Fix = { kind: "move", id: "move", file: "shared/b.ts", from: "shared", to: "docs", imports: 1, days: 1 };
const run = (change: Change, ...fixes: Fix[]) => judge(build(repo, fixes), change, policy);
const kinds = (v: { reasons: { kind: string }[] }) => v.reasons.map((r) => r.kind);

test("an entry is a contract, a deep import pulls in everything behind it", () => {
  // y 50 + shared entry 10 + deep 400 + deeper 500 = 960
  expect(run(c("docs/y.ts")).lines).toBe(960);
  // x 300 + shared entry 10 + deep 400 (own package, one step) = 710
  expect(run(c("forms/x.ts")).lines).toBe(710);
});

test("tests to run follow the files, not the package list", () => {
  // deeper <- deep <- x <- forms entry, and deep <- y <- docs entry
  expect(run(c("forms/deeper.ts"))).toMatchObject({ minutes: 12, affected: ["docs", "forms"] });
  // Nobody outside docs uses y.
  expect(run(c("docs/y.ts")).minutes).toBe(8);
  // The shared entry carries a and b to everyone who takes either: 1 + 4 + 8
  const a = run(c("shared/a.ts"));
  expect([a.minutes, kinds(a)]).toEqual([13, ["verify"]]);
});

test("splitting the entry stops a change from reaching those who do not use it", () => {
  expect(run(c("shared/a.ts"), split)).toMatchObject({ minutes: 5, affected: ["forms", "shared"], reasons: [] });
  expect(run(c("shared/b.ts"), split)).toMatchObject({ minutes: 9, affected: ["docs", "shared"] });
});

test("closing a deep import cuts reading but can widen testing until the entry is split", () => {
  // y 50 + shared entry 10 + forms entry 10 = 70
  expect(run(c("docs/y.ts"), close).lines).toBe(70);
  // x now reaches docs, through the forms entry that docs has started to use: 4 + 8
  expect(run(c("forms/x.ts")).minutes).toBe(4);
  expect(run(c("forms/x.ts"), close).minutes).toBe(12);
  expect(run(c("forms/x.ts"), close, splitForms).minutes).toBe(4);
  // After the split deep is a public file, so it counts alone: 50 + 10 + 400
  expect(run(c("docs/y.ts"), close, splitForms).lines).toBe(460);
});

test("moving a file to its only user removes the second owner", () => {
  const both = c("shared/b.ts", "docs/y.ts");
  expect(kinds(run(both))).toEqual(["owners", "context", "verify"]);
  // docs only: b 200 + y 50 + deep 400 + deeper 500 = 1150 lines, 8 minutes
  expect(run(both, move)).toMatchObject({ owners: ["docs"], minutes: 8, lines: 1150 });
  expect(kinds(run(both, move))).toEqual(["context"]);
  // One fix alone frees nothing. Both together do.
  expect(kinds(run(both, move, close))).toEqual([]);
});

test("limits are inclusive", () => {
  const g = build(repo, []);
  expect(kinds(judge(g, c("docs/y.ts"), { ...policy, contextLines: 960 }))).toEqual([]);
  expect(kinds(judge(g, c("docs/y.ts"), { ...policy, contextLines: 959 }))).toEqual(["context"]);
  expect(kinds(judge(g, c("shared/a.ts"), { ...policy, verifyMinutes: 13 }))).toEqual([]);
});

test("a package without tests, a protected path and a path outside need a person", () => {
  expect(kinds(run(c("billing/index.ts")))).toEqual(["tests"]);
  expect(kinds(run(c("billing/index.ts"), { kind: "tests", id: "t", provider: "billing", imports: 0, days: 2 }))).toEqual([]);
  expect(kinds(run(c("docs/migrations/1.sql")))).toContain("protected");
  expect(kinds(run(c("ci.yml")))).toEqual(["outside"]);
  expect(kinds(run(c()))).toEqual(["outside"]);
});

test("a file the snapshot does not know counts as part of its package's entry", () => {
  // Same reach as the shared entry: 1 + 4 + 8
  expect(run(c("shared/new.ts")).minutes).toBe(13);
});

test("the plan finds the pair that only works together, within the days", () => {
  const changes = [c("shared/b.ts", "docs/y.ts"), { ...c("shared/b.ts", "docs/y.ts"), id: "2" }, c("shared/a.ts")];
  const fixes = [close, move, split];
  expect(freed(repo, changes, [close], policy).net).toBe(0);
  expect(freed(repo, changes, [move], policy).net).toBe(1); // a no longer reaches docs: 1 + 4
  // Not 3: once docs uses the forms entry, a reaches docs again through x, and 1 + 4 + 8 is over the limit.
  expect(bestPlan(repo, changes, fixes, policy, 2)).toMatchObject({ net: 2, days: 2 });
  // Splitting the forms entry as well removes that path.
  expect(bestPlan(repo, changes, [...fixes, splitForms], policy, 3)).toMatchObject({ net: 3, days: 3 });
  expect(bestPlan(repo, changes, fixes, policy, 2).fixes.map((f) => f.id).sort()).toEqual(["close", "move"]);
  expect(bestPlan(repo, changes, fixes, policy, 1)).toMatchObject({ net: 1, days: 1 });
  expect(bestPlan(repo, changes, fixes, policy, 0)).toMatchObject({ net: 0, days: 0, fixes: [] });
  expect(usualPlan(repo, changes, fixes, policy, 1).fixes.map((f) => f.id)).toEqual(["split"]); // most imports first
});

test("a fix that sends a change back to a person counts against the plan", () => {
  const p = { ...policy, verifyMinutes: 10 };
  // x: 4 minutes today, 12 once docs goes through the forms entry
  const r = freed(repo, [c("forms/x.ts")], [close], p);
  expect(r).toMatchObject({ net: -1, lost: ["forms/x.ts"] });
  expect(bestPlan(repo, [c("forms/x.ts")], [close], p, 5).fixes).toEqual([]);
});

test("code used by one package only is not told to move into it", () => {
  const one = { ...repo, files: repo.files.map((f) => (f.path === "docs/y.ts" ? { ...f, imports: [] } : f)) };
  expect(candidates(one).filter((f) => f.kind === "move")).toEqual([]);
});

test("the sample: the usual order spends more days and frees fewer changes", () => {
  const s = sample(), fixes = candidates(s.repo);
  const people = (budget: number) => s.changes.length - bestPlan(s.repo, s.changes, fixes, DEFAULT_POLICY, budget).free;
  expect([s.changes.length, people(0), people(2), people(5)]).toEqual([48, 28, 15, 11]); // the figures the README gives
  const best = bestPlan(s.repo, s.changes, fixes, DEFAULT_POLICY, 5), usual = usualPlan(s.repo, s.changes, fixes, DEFAULT_POLICY, 5);
  expect([best.net, best.days, best.fixes.length, usual.net]).toEqual([17, 3.5, 4, 3]);
  // Splitting the entry of forms on top of the best plan sends one change back to a person.
  const worse = freed(s.repo, s.changes, [...best.fixes, fixes.find((f) => f.id === "split forms")!], DEFAULT_POLICY);
  expect(s.changes.length - worse.free).toBe(12);
  // 440 to 443 touch migrations or auth, so no refactor may free them.
  for (const id of ["#440", "#441", "#442", "#443"]) expect(best.freed).not.toContain(id);
});

test("fixes are found in the graph", () => {
  const found = candidates(repo);
  expect(found.map((f) => f.id).sort()).toEqual(["close docs > forms", "move shared/a.ts > forms", "move shared/b.ts > docs", "split shared", "tests billing"]);
});

test("a test file the snapshot does not list widens no reach, but keeps its owner and its protection", () => {
  // y alone reaches docs only. A new test beside it must not count as a change to docs' entry.
  expect(run(c("docs/y.ts", "docs/y.test.ts"))).toMatchObject({ lines: 960, minutes: 8, reasons: [] });
  expect(kinds(run(c("docs/y.ts", "forms/new.test.ts")))).toEqual(["owners"]);
  expect(kinds(run(c("docs/y.ts", "docs/migrations/a.test.ts")))).toEqual(["protected"]);
  expect(kinds(run(c("docs/y.ts", "e2e/a.test.ts")))).toEqual(["outside"]);
});

test("a large repository gets a short list: the refactors that touch the most blocked changes", () => {
  const all = candidates(repo), many = [c("shared/a.ts"), c("docs/y.ts", "shared/b.ts"), c("billing/index.ts")];
  expect(shortlist(repo, many, all, policy)).toEqual(all); // small enough to look at each one
  const padded = { ...repo, files: [...repo.files, ...Array.from({ length: 3000 }, (_, i) => file(`forms/pad${i}.ts`, 1))] };
  const far = Array.from({ length: 40 }, (_, i): Fix => ({ kind: "tests", id: `far${i}`, provider: "nowhere", imports: 0, days: 1 }));
  const list = shortlist(padded, many, [...far, ...all], policy).map((f) => f.id);
  expect(list).toHaveLength(20);
  for (const id of ["split shared", "tests billing", "move shared/b.ts > docs"]) expect(list).toContain(id);
});
