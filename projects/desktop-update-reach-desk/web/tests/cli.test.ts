import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterAll, expect, it } from "vitest";
import { SAMPLE_INSTALLED } from "../src/core/samples.ts";
import { samples } from "./helpers.ts";

const root = mkdtempSync(join(tmpdir(), "reach-cli-"));
const csv = join(root, "installed.csv");
writeFileSync(csv, SAMPLE_INSTALLED);
afterAll(() => rmSync(root, { recursive: true, force: true }));

const run = (...args: string[]) =>
  spawnSync(process.execPath, ["--experimental-strip-types", "--no-warnings", "src/cli.ts", ...args], { encoding: "utf8", cwd: new URL("..", import.meta.url) });

it("stops the job, and --fix repairs the feed on disk so that it passes", () => {
  const dist = join(root, "dist");
  cpSync(join(samples, "two-mac-runners"), dist, { recursive: true });
  const args = [dist, "--installed", csv, "--day", "2026-01-21"];
  const held = run(...args);
  expect(held.stdout).toMatch(/Windows 1\.8\.6: GO, reaches 539 of 539/);
  expect(held.stdout).toMatch(/macOS 1\.8\.6: HOLD, reaches 602 of 740/);
  expect(held.status).toBe(1);
  expect(run(...args, "--fix").status).toBe(0);
  const again = run(...args);
  expect(again.stdout).toMatch(/macOS 1\.8\.6: GO, reaches 723 of 740/);
  expect(again.status).toBe(0);
});

it("does not say go when it has nothing to judge", () => {
  expect(run().status).toBe(2);
  mkdirSync(join(root, "empty"));
  expect(run(join(root, "empty"), "--installed", csv).status).toBe(2);
  expect(run(root, "--installed", join(root, "none.csv")).status).toBe(2);
});
