import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { applyRequest, sampleRequests } from "../src/core/sample-requests.ts";
import { command, git, ROOT, sample, write } from "./helpers.ts";

const EXPECTED = { correct: "merge", weak: "person", loosened: "blocked", ci: "person", replicas: "person" } as const;
const base = sample();

describe("the same five through the command", () => {
  const repo = mkdtempSync(join(tmpdir(), "merge-rights-"));
  afterAll(() => rmSync(repo, { recursive: true, force: true }));
  beforeAll(() => {
    git(repo, "init", "-q", "-b", "main");
    write(repo, base);
    git(repo, "add", "-A");
    git(repo, "commit", "-qm", "Start");
    execFileSync("node", [join(ROOT, "dist/cli.mjs"), "rights", "--repo", repo], { cwd: repo });
    git(repo, "add", "-A");
    git(repo, "commit", "-qm", "Rights");
    for (const request of sampleRequests) {
      git(repo, "checkout", "-q", "-b", request.id, "main");
      write(repo, applyRequest(base, request));
      git(repo, "commit", "-qam", request.title);
    }
  }, 120_000);

  const cli = (branch: string, author = "coding-agent", ...more: string[]) => command("gate", "--repo", repo, "--base", "main", "--head", branch, "--author", author, ...more);

  it.concurrent.each(Object.entries(EXPECTED))("%s ends as %s", async (id, outcome) => {
    const metrics = join(repo, `${id}.txt`);
    const result = await cli(id, "coding-agent", "--metrics", metrics);
    expect(result.status, result.stdout + result.stderr).toBe({ merge: 0, blocked: 1, person: 2 }[outcome]);
    expect(readFileSync(metrics, "utf8")).toContain(`decision="${outcome}"} 1`);
  }, 60_000);

  it("reads the rights from the target branch, never from the request", async () => {
    git(repo, "checkout", "-q", "-b", "grants-itself", "weak");
    const path = join(repo, "agent-rights/rights.json");
    writeFileSync(path, readFileSync(path, "utf8").replaceAll('"person"', '"agents"'));
    git(repo, "commit", "-qam", "Grant");
    const result = await cli("grants-itself");
    expect(result.status).toBe(2);
    expect(result.stdout).toContain("rights");
  }, 60_000);

  it("leaves a person's own request to the ordinary review", async () => {
    const result = await cli("weak", "maria");
    expect(result.status).toBe(0);
    expect(result.stdout).toContain("not made by an agent");
  });
});
