import { afterAll, describe, expect, test } from "bun:test";
import { cpSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { readFileSync } from "node:fs";
import { readRows } from "../src/proof/evaluate.ts";

const root = new URL("..", import.meta.url).pathname;
const dir = mkdtempSync(join(tmpdir(), "lesson-proof-"));
afterAll(() => rmSync(dir, { recursive: true }));
const run = (...args: string[]) => {
  const p = Bun.spawnSync(["bun", "run", "--silent", "lesson-proof", ...args], { cwd: root });
  const out = p.stdout.toString();
  return { code: p.exitCode, json: out ? JSON.parse(out) : null, err: p.stderr.toString() };
};

describe("lesson-proof", () => {
  test("check returns 1 on the drafts and names the lines", () => {
    const r = run("check", "lessons/", "--fail-on", "wrong");
    expect(r.code).toBe(1);
    expect(r.json).toMatchObject({ lessons: 40, wrong: 14, notChecked: 1, lessonsByVerdict: { passed: 29, failed: 10, needs_person: 1 } });
    expect(r.json.findings.find((f: { file: string }) => f.file.endsWith("child-07.json"))).toMatchObject({ line: "b2.say", kind: "voice" });
  });
  test("check returns 0 on the reserve lessons", () => {
    expect(run("check", "reserve/", "--fail-on", "not-checked")).toMatchObject({ code: 0, json: { lessons: 20, wrong: 0, notChecked: 0 } });
  });
  test("compare counts wrong lines by kind, and can fail when they went up", () => {
    const after = join(dir, "after");
    cpSync(join(root, "lessons"), after, { recursive: true });
    cpSync(join(root, "lessons/child-33.json"), join(after, "child-07.json"));
    const better = run("compare", "lessons/", after, "--fail-on", "worse");
    expect(better.code).toBe(0);
    expect(better.json.nowPass).toEqual(["child-07.json"]);
    expect(better.json.kinds.find((k: { kind: string }) => k.kind === "voice")).toMatchObject({ before: 2, after: 1 });
    expect(run("compare", after, "lessons/", "--fail-on", "worse").code).toBe(1);
  });
  test("a wrong command, a missing folder and a broken file return 2", () => {
    writeFileSync(join(dir, "broken.json"), "{");
    expect(run("chek").code).toBe(2);
    expect(run("check", "nowhere/").code).toBe(2);
    const b = run("check", join(dir, "broken.json"));
    expect(b.code).toBe(2);
    expect(b.err).toContain("not valid JSON");
  });
  test("the evaluation file has 280 lines, half of them wrong, 60 and 40 kept aside", () => {
    const rows = readRows(readFileSync(join(root, "eval/lines.csv"), "utf8"));
    const n = (set: string, label: string) => rows.filter((r) => r.set === set && r.label === label).length;
    expect([n("dev", "right"), n("dev", "wrong"), n("holdout", "right"), n("holdout", "wrong"), n("stories", "right"), n("stories", "wrong")]).toEqual([90, 90, 30, 30, 20, 20]);
  });
});
