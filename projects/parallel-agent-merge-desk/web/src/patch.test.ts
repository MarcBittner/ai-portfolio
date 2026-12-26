import { expect, it } from "vitest";
import { fromPatch } from "./patch.ts";

const base = { "a.ts": "one\ntwo\nthree\n", "src/b.ts": "x\n" };

it("reads a git diff with a change, a new file and a deleted file", () => {
  const text = `diff --git a/a.ts b/a.ts
index 1..2 100644
--- a/a.ts
+++ b/a.ts
@@ -1,3 +1,3 @@
 one
-two
+2
 three
diff --git a/new.ts b/new.ts
new file mode 100644
--- /dev/null
+++ b/new.ts
@@ -0,0 +1 @@
+hello
diff --git a/src/b.ts b/src/b.ts
deleted file mode 100644
--- a/src/b.ts
+++ /dev/null
@@ -1 +0,0 @@
-x
`;
  expect(fromPatch(base, text)).toEqual({ "a.ts": "one\n2\nthree\n", "new.ts": "hello\n", "src/b.ts": null });
});

it("says what does not fit", () => {
  expect(() => fromPatch(base, "hello")).toThrow("no changed file");
  expect(() => fromPatch(base, "--- a/zz.ts\n+++ b/zz.ts\n@@ -1 +1 @@\n-x\n+y\n")).toThrow("zz.ts is not in the shared code");
  expect(() => fromPatch(base, "--- a/a.ts\n+++ b/a.ts\n@@ -1 +1 @@\n-nine\n+y\n")).toThrow("does not fit a.ts");
  expect(() => fromPatch(base, "--- a/rules.ts\n+++ b/rules.ts\n@@ -1 +1 @@\n-x\n+y\n")).toThrow("rules.ts");
});

it("a file that was only renamed is not dropped in silence", () => {
  const text = "diff --git a/a.ts b/c.ts\nsimilarity index 100%\nrename from a.ts\nrename to c.ts\n--- a/src/b.ts\n+++ b/src/b.ts\n@@ -1 +1 @@\n-x\n+y\n";
  expect(() => fromPatch(base, text)).toThrow("--no-renames");
});
