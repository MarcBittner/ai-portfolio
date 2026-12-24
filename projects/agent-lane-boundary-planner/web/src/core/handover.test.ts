import { expect, test } from "vitest";
import { agentsFile, entryEdits, exportsBlock, fileMoves, pathsIn, rewrites } from "./handover";
import { candidates } from "./plan";
import { DEFAULT_POLICY, sample } from "./sample";

const { repo } = sample();
const fix = (id: string) => candidates(repo).find((f) => f.id.startsWith(id))!;

test("a close rewrites the deep imports to the entry", () => {
  expect(rewrites(repo, [fix("close documents > forms")])).toEqual([
    { file: "packages/documents/src/classify.ts", names: ["schema"], from: "packages/forms/src/schema.ts", to: "packages/forms/src/index.ts" },
    { file: "packages/documents/src/attach.ts", names: ["mapping"], from: "packages/forms/src/mapping.ts", to: "packages/forms/src/index.ts" },
  ]);
});

test("a move names the new place of the file and the imports that follow it", () => {
  const move = fix("move packages/shared/src/feeTable.ts");
  expect(fileMoves(repo, [move])).toEqual([{ from: "packages/shared/src/feeTable.ts", to: "packages/billing/src/feeTable.ts" }]);
  expect(rewrites(repo, [move])).toEqual([
    { file: "packages/billing/src/fees.ts", names: ["cents"], from: "packages/shared/src/index.ts", to: "packages/shared/src/index.ts" },
    { file: "packages/billing/src/fees.ts", names: ["feeFor"], from: "packages/shared/src/index.ts", to: "packages/billing/src/feeTable.ts" },
  ].filter((r) => r.from !== r.to));
  expect(agentsFile(repo, [move], "billing", DEFAULT_POLICY)).toContain("packages/billing/src/feeTable.ts (now packages/shared/src/feeTable.ts)");
});

test("a split rewrites each name to its own file and lists the subpaths", () => {
  const split = fix("split shared");
  const r = rewrites(repo, [split]).filter((x) => x.file === "packages/projects/src/timeline.ts");
  expect(r.map((x) => [x.names, x.to])).toEqual([
    [["addDays"], "packages/shared/src/dates.ts"], [["ProjectStatus"], "packages/shared/src/projectTypes.ts"]]);
  const block = JSON.parse(exportsBlock(repo, [split])!.text);
  expect(block.exports["./dates"]).toBe("./src/dates.ts");
  expect(block.exports["."]).toBe("./src/index.ts");
  expect(exportsBlock(repo, [])).toBeNull();
});

test("the agent file lists what to read, what to run and when to stop", () => {
  const t = agentsFile(repo, [], "documents", DEFAULT_POLICY);
  for (const part of ["packages/documents/", "@documents", "packages/shared/src/index.ts (24 lines)", "packages/forms/src/schema.ts", "api, documents", "20 test minutes"]) expect(t).toContain(part);
  // After the close the agent reads the entry, not the internals.
  const after = agentsFile(repo, [fix("close documents > forms")], "documents", DEFAULT_POLICY);
  expect(after).toContain("packages/forms/src/index.ts (14 lines)");
  expect(after).not.toContain("packages/forms/src/schema.ts");
});

test("paths come from a diff or a plain list", () => {
  expect(pathsIn("a/b.ts\n\n  c.ts \na/b.ts")).toEqual(["a/b.ts", "c.ts"]);
  expect(pathsIn("diff --git a/x/old.ts b/x/new.ts\n--- a/x/old.ts\n+++ b/x/new.ts\n@@ -1 +1 @@\n-a\n+b\ndiff --git a/y.ts b/y.ts\ndeleted file mode 100644\n--- a/y.ts\n+++ /dev/null\n-gone")).toEqual(["x/old.ts", "x/new.ts", "y.ts"]);
});

test("entries that must change are listed: a close adds a name, a move takes one away", () => {
  expect(entryEdits(repo, [fix("close documents > forms"), fix("move packages/shared/src/feeTable.ts")])).toEqual([
    "packages/shared/src/index.ts: stop exporting { feeFor }, it moves to billing",
    "packages/forms/src/index.ts: also export { schema } from packages/forms/src/schema.ts",
    "packages/forms/src/index.ts: also export { mapping } from packages/forms/src/mapping.ts",
  ]);
  expect(entryEdits(repo, [])).toEqual([]);
});

test("the agent file names packages that reach past the entry among the tests to run", () => {
  // documents imports the schema of forms directly, api uses the entry: api 6 + documents 4 + forms 4.
  expect(agentsFile(repo, [], "forms", DEFAULT_POLICY)).toContain("At most: api, documents, forms (14 test minutes)");
});

test("a path that git wrote in quotes is not lost", () => {
  expect(pathsIn('diff --git a/x.ts b/x.ts\n--- a/x.ts\n+++ b/x.ts\ndiff --git "a/auth/\\303\\251.ts" "b/auth/\\303\\251.ts"\n')).toEqual(["x.ts", "auth/\\303\\251.ts"]);
});
