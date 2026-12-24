import { execFile, execFileSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { compileProject } from "../src/engine/compile.ts";
import { measure, type Measurement } from "../src/engine/measure.ts";
import type { Files } from "../src/engine/types.ts";
import { nodeWorkers } from "../src/node/workers.ts";

export const ROOT = fileURLToPath(new URL("..", import.meta.url));
export const SAMPLE = join(ROOT, "sample");

export function readTree(root: string): Files {
  const files: Files = {};
  for (const entry of readdirSync(root, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const path = join(entry.parentPath, entry.name);
    files[relative(root, path)] = readFileSync(path, "utf8");
  }
  return files;
}

export const sample = (): Files => readTree(SAMPLE);

export function run(files: Files, only?: string[]): Promise<Measurement> {
  return measure(files, { spawn: nodeWorkers(), compile: compileProject, workers: 4, limitMs: 1_000, ...(only ? { only } : {}) });
}

export const git = (cwd: string, ...args: string[]): string =>
  execFileSync("git", ["-c", "user.name=Test", "-c", "user.email=test@example.test", ...args], { cwd, encoding: "utf8", stdio: "pipe" }).trim();

export function write(root: string, files: Files): void {
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  }
}

export function command(...args: string[]): Promise<{ status: number; stdout: string; stderr: string }> {
  return new Promise((resolve) => {
    execFile("node", [join(ROOT, "dist/cli.mjs"), ...args], { encoding: "utf8" }, (error, stdout, stderr) => resolve({ status: error ? Number(error.code) : 0, stdout, stderr }));
  });
}
