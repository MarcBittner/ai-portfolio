import { execFileSync, spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { parseGitLog } from "../src/core/history.ts";
import { applyRequest, sampleRequests } from "../src/core/sample-requests.ts";
import { readStryker } from "../src/core/stryker.ts";
import { command, git, ROOT, sample, write } from "./helpers.ts";

const made: string[] = [];
const folder = () => { const path = mkdtempSync(join(tmpdir(), "merge-rights-")); made.push(path); return path; };
afterAll(() => { for (const path of made) rmSync(path, { recursive: true, force: true }); });

describe("the measurement for the first screen", () => {
  it("makes the folder it writes to, as on a fresh checkout", async () => {
    const out = join(folder(), "public/measured.json");
    const result = await command("sample", "--out", out);
    expect(result.status, result.stderr).toBe(0);
    expect(JSON.parse(readFileSync(out, "utf8"))).toHaveProperty("measuredAt");
  });
});

describe("the two files in a repository of somebody else", () => {
  const LIMITS = 'import { expect, it, vi } from "vitest";\nimport { late } from "./late";\nit("waits", () => { vi.useFakeTimers(); expect(late(2)).toBe(true); });\n';
  const install = () => {
    const repo = folder();
    git(repo, "init", "-q", "-b", "main");
    write(repo, { "package.json": '{"type":"commonjs"}', "src/calls/late.ts": "export const late = (n: number) => n > 1;\n", "src/calls/late.test.ts": LIMITS });
    for (const file of readdirSync(join(ROOT, "dist")).filter((name) => /^(cli|run-worker)\./.test(name))) cpSync(join(ROOT, "dist", file), join(repo, "tools/agent-merge-rights", file));
    git(repo, "add", "src", "package.json"); git(repo, "commit", "-qm", "All");
    return { repo, cli: join(repo, "tools/agent-merge-rights", readdirSync(join(repo, "tools/agent-merge-rights")).find((name) => name.startsWith("cli."))!) };
  };

  it("start although its package.json says commonjs, and say why a test cannot be used", () => {
    const { repo, cli } = install();
    const result = spawnSync("node", [cli, "rights", "--repo", repo], { encoding: "utf8" });
    expect(result.status, result.stderr).toBe(0);
    expect(result.stderr).toBe("");
    expect(result.stdout).toContain("This fails on the unchanged code: src/calls/late.test.ts > waits (Error: vi.useFakeTimers is not in the small engine");
  });

  it("finish although a wrong change fills the memory and ends its process", () => {
    const { repo, cli } = install();
    write(repo, {
      "src/calls/late.test.ts": 'import { expect, it } from "vitest";\nimport { blocks } from "./late";\nit("counts", () => { for (const end = performance.now() + 200; performance.now() < end;); expect(blocks(2)).toBe(32); });\n',
      "src/calls/late.ts": `export function blocks(n: number): number {\n  const all: number[] = [];\n  while (all.length !== n * 16) all.push(${Array(16).fill("all.length").join(", ")});\n  return all.length;\n}\n`,
    });
    const result = spawnSync("node", [cli, "rights", "--repo", repo], { encoding: "utf8" });
    expect(result.status, result.stderr.slice(0, 300)).toBe(0);
    expect(result.stdout).toMatch(/calls +\d+ of \d+/);
  });
});

describe("a Stryker report and a git log", () => {
  it("reads what git prints, merge commits too", () => {
    const repo = folder();
    git(repo, "init", "-q", "-b", "main");
    write(repo, { "src/a/one.ts": "1" });
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "First");
    git(repo, "checkout", "-qb", "topic"); write(repo, { "src/b/two words.ts": "2" }); git(repo, "add", "-A"); git(repo, "commit", "-qm", "Second");
    git(repo, "checkout", "-q", "main"); git(repo, "merge", "-q", "--no-ff", "-m", "Merge topic", "topic");
    const log = parseGitLog(git(repo, "log", "--first-parent", "-m", "--name-only"));
    expect(log.map(({ title, author, files }) => ({ title, author, files }))).toEqual([
      { title: "Merge topic", author: "Test", files: ["src/b/two words.ts"] }, { title: "First", author: "Test", files: ["src/a/one.ts"] },
    ]);
  });

  it("makes the table and the four files from a report", async () => {
    const repo = folder();
    git(repo, "init", "-q", "-b", "main");
    write(repo, sample());
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "All");
    const result = await command("rights", "--repo", repo, "--stryker", join(ROOT, "docs/stryker-report.json"), "--since", "90d");
    expect(result.status, result.stderr).toBe(0);
    expect(result.stdout).toMatch(/^In \d of 7 parts of this repository\. That covers \d+ % of the last 1 merge requests\./);
    expect(result.stdout).toContain("left out by the Stryker configuration");
    expect(readdirSync(join(repo, "agent-rights")).sort()).toEqual(["code-owners.txt", "gitlab-ci.yml", "next-tests.md", "rights.json"]);
    expect(readFileSync(join(repo, "agent-rights/gitlab-ci.yml"), "utf8")).toContain("--engine stryker");
  });

  it("does not let a comment hide a change", () => {
    const at = { start: { line: 1, column: 26 }, end: { line: 1, column: 30 } };
    const mutant = { id: "1", mutatorName: "BooleanLiteral", replacement: "false", location: at };
    const report = (reason: string) => JSON.stringify({ files: { "src/a/b.ts": { source: "export const f = () => { return true; }", mutants: [{ ...mutant, status: "Ignored", statusReason: reason }] } } });
    expect(readStryker(report("Ignored by user comment")).changes).toHaveLength(1);
    expect(readStryker(report('Ignored because of excluded mutation "BooleanLiteral"'))).toMatchObject({ changes: [], ignored: ["src/a/b.ts"] });
    expect(() => readStryker("{}")).toThrow("not a mutation report");
    expect(() => readStryker("hello")).toThrow("This file is not JSON");
  });
});

describe("the gate", () => {
  it("takes known content from the cache and says so", async () => {
    const repo = folder();
    git(repo, "init", "-q", "-b", "main");
    write(repo, sample()); git(repo, "add", "-A"); git(repo, "commit", "-qm", "All");
    git(repo, "checkout", "-qb", "work"); write(repo, applyRequest(sample(), sampleRequests[1]!)); git(repo, "commit", "-qam", "Work");
    const gate = () => command("gate", "--repo", repo, "--base", "main", "--head", "work", "--author", "x-agent", "--cache", join(repo, ".cache"));
    const [first, second] = [await gate(), await gate()];
    expect(first.stdout).not.toMatch(/^0 test runs/m);
    expect(second.stdout).toMatch(/^0 test runs/m);
    expect(second.status).toBe(first.status);
  });
});

describe.skipIf(spawnSync("rsync", ["--version"]).error)("the generated CI job under gitlab-ci-local", () => {
  const repo = folder();
  const small = Object.fromEntries(Object.entries(sample()).filter(([path]) => /^src\/(webhooks|metrics)\//.test(path)));

  beforeAll(() => {
    git(repo, "init", "-q", "-b", "main");
    git(repo, "remote", "add", "origin", "https://gitlab.com/example/example.git");
    write(repo, { ...small, ".gitignore": ".gitlab-ci-local\n.agent-gate*\n", ".gitlab-ci.yml": "include:\n  - local: agent-rights/gitlab-ci.yml\n" });
    mkdirSync(join(repo, "tools/agent-merge-rights"), { recursive: true });
    for (const file of ["cli.mjs", "run-worker.mjs"]) cpSync(join(ROOT, "dist", file), join(repo, "tools/agent-merge-rights", file));
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "Start");
    execFileSync("node", [join(ROOT, "dist/cli.mjs"), "rights", "--repo", repo]);
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "Rights");
    for (const id of ["correct", "loosened"]) {
      git(repo, "checkout", "-qb", id, "main");
      write(repo, applyRequest(small, sampleRequests.find((request) => request.id === id)!));
      git(repo, "commit", "-qam", id);
    }
  }, 60_000);

  function pipeline(branch: string) {
    git(repo, "checkout", "-q", branch);
    const set = { CI_PIPELINE_SOURCE: "merge_request_event", CI_MERGE_REQUEST_DIFF_BASE_SHA: git(repo, "rev-parse", "main"), GITLAB_USER_LOGIN: "coding-agent" };
    return spawnSync(join(ROOT, "node_modules/.bin/gitlab-ci-local"), ["--force-shell-executor", ...Object.entries(set).flatMap(([name, value]) => ["--variable", `${name}=${value}`]), "agent-merge-gate"], { cwd: repo, encoding: "utf8" });
  }

  it("passes for one branch and fails for another", () => {
    const good = pipeline("correct");
    expect(good.stdout + good.stderr).toContain("AN AGENT MAY MERGE");
    expect(good.status).toBe(0);
    const bad = pipeline("loosened");
    expect(bad.stdout + bad.stderr).toContain("BLOCKED");
    expect(bad.status).not.toBe(0);
  }, 60_000);
});
