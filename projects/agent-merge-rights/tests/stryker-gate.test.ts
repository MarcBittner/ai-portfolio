import { existsSync, mkdtempSync, rmSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, describe, expect, it } from "vitest";
import { command, git, ROOT, sample, write } from "./helpers.ts";

const repo = mkdtempSync(join(tmpdir(), "merge-rights-"));
afterAll(() => rmSync(repo, { recursive: true, force: true }));

describe("the gate with the project's own Stryker", () => {
  it("blocks a test that is skipped", async () => {
    git(repo, "init", "-q", "-b", "main");
    const small = Object.fromEntries(Object.entries(sample()).filter(([path]) => /^src\/webhooks\/delivery/.test(path)));
    write(repo, {
      ...small, ".gitignore": "node_modules\n", "package.json": '{"type":"module"}',
      "stryker.config.json": JSON.stringify({ testRunner: "vitest", plugins: ["@stryker-mutator/vitest-runner"], coverageAnalysis: "perTest", concurrency: 4 }),
    });
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "Start");
    symlinkSync(join(ROOT, "node_modules"), join(repo, "node_modules"));
    git(repo, "checkout", "-qb", "work"); 
    const test = "src/webhooks/delivery.test.ts";
    write(repo, { [test]: small[test]!.replace('it("tries again only', 'it.skip("tries again only') });
    git(repo, "commit", "-qam", "Work");
    const result = await command("gate", "--repo", repo, "--base", "main", "--head", "work", "--author", "x-agent", "--engine", "stryker");
    expect(result.stdout, result.stderr).toContain("BLOCKED");
    expect(result.status).toBe(1);
    expect(existsSync(join(repo, "reports"))).toBe(false);
    expect(git(repo, "worktree", "list").split("\n")).toHaveLength(1);
  }, 120_000);
});
