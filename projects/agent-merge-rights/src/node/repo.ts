import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { parseGitLog } from "../core/history.ts";
import type { MergeRequest } from "../core/rights.ts";
import { readStryker } from "../core/stryker.ts";
import type { Measurement } from "../engine/measure.ts";
import { isCode } from "../engine/paths.ts";
import type { Files } from "../engine/types.ts";

const MANY = 1024 * 1024 * 1024;
export const git = (repo: string, ...args: string[]): string => execFileSync("git", ["-C", repo, ...args], { encoding: "utf8", maxBuffer: MANY, stdio: ["pipe", "pipe", "pipe"] });

/** The gate's own bundle is on the fixed list. Compiling it would only cost time. */
const isRead = (path: string) => isCode(path) && !path.startsWith("tools/agent-merge-rights/");

export function workingTree(repo: string): Files {
  const paths = git(repo, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0").filter((path) => path && isRead(path));
  return Object.fromEntries(paths.filter((path) => existsSync(join(repo, path))).map((path) => [path, readFileSync(join(repo, path), "utf8")]));
}

export function codeAt(repo: string, revision: string): Files {
  const entries = git(repo, "ls-tree", "-r", "-z", revision).split("\0").flatMap((line) => {
    const [about, path] = line.split("\t");
    const [, type, id] = about!.split(" ");
    return path && type === "blob" && isRead(path) ? [{ path, id: id! }] : [];
  });
  const output = execFileSync("git", ["-C", repo, "cat-file", "--batch"], { input: entries.map(({ id }) => id).join("\n"), maxBuffer: MANY });
  const files: Files = {};
  let at = 0;
  for (const { path } of entries) {
    const headerEnd = output.indexOf(10, at);
    const size = Number(output.subarray(at, headerEnd).toString().split(" ")[2]);
    files[path] = output.subarray(headerEnd + 1, headerEnd + 1 + size).toString("utf8");
    at = headerEnd + size + 2;
  }
  return files;
}

/** Both sides of a merge request. For files that are not code only the fact that they changed is kept. */
export function bothSides(repo: string, base: string, head: string): { before: Files; after: Files; start: string } {
  const start = git(repo, "merge-base", base, head).trim();
  const before = codeAt(repo, start);
  const after = codeAt(repo, head);
  for (const path of git(repo, "diff", "--name-only", "--no-renames", "-z", start, head).split("\0").filter((path) => path && !isRead(path))) {
    before[path] = "old";
    after[path] = "new";
  }
  return { before, after, start };
}

/** Everybody a request names as its author: commit authors and co-author lines. */
export const authorsOf = (repo: string, start: string, head: string): string[] =>
  git(repo, "log", "--format=%an <%ae>%n%(trailers:key=Co-authored-by,valueonly)", `${start}..${head}`).split("\n").filter(Boolean);

export function mergedSince(repo: string, since: string): MergeRequest[] {
  const age = /^(\d+)([dwm])$/.exec(since);
  const when = age ? `${age[1]} ${{ d: "days", w: "weeks", m: "months" }[age[2]!]} ago` : since;
  return parseGitLog(git(repo, "log", "--first-parent", "-m", "--name-only", "--no-renames", `--since=${when}`));
}

/** The same content is never measured twice. Results with an unstable test are not kept. */
export async function cached(folder: string | undefined, engine: string, files: Files, only: string[], measure: () => Promise<Measurement>): Promise<Measurement> {
  if (!folder) return measure();
  const hash = createHash("sha256").update(JSON.stringify([1, engine, Object.entries(files).sort(([a], [b]) => (a < b ? -1 : 1)), [...only].sort()])).digest("hex");
  const path = join(folder, `${hash}.json`);
  if (existsSync(path)) {
    const known = JSON.parse(readFileSync(path, "utf8")) as Measurement;
    return { ...known, runs: { ...known.runs, unchanged: 0, done: 0 } };
  }
  const measured = await measure();
  if (measured.unstable.length === 0) {
    mkdirSync(folder, { recursive: true });
    writeFileSync(path, JSON.stringify(measured));
  }
  return measured;
}

/** Runs the project's own Stryker on a copy of the repository that holds exactly these files. */
export function runStryker(repo: string, start: string, files: Files, only: string[]): Measurement {
  const copy = mkdtempSync(join(tmpdir(), "agent-gate-"));
  try {
    git(repo, "worktree", "add", "--detach", "--force", copy, start);
    const old = codeAt(repo, start);
    for (const path of Object.keys(old)) if (!(path in files)) rmSync(join(copy, path));
    for (const [path, text] of Object.entries(files)) {
      if (!isRead(path) || old[path] === text) continue;
      mkdirSync(dirname(join(copy, path)), { recursive: true });
      writeFileSync(join(copy, path), text);
    }
    const packages = resolve(repo, "node_modules");
    if (existsSync(packages) && !existsSync(join(copy, "node_modules"))) symlinkSync(packages, join(copy, "node_modules"));
    const result = spawnSync("npx", ["--no-install", "stryker", "run", "--mutate", only.join(","), "--reporters", "json"], { cwd: copy, encoding: "utf8", maxBuffer: MANY });
    const report = join(copy, "reports/mutation/mutation.json");
    if (existsSync(report)) return readStryker(readFileSync(report, "utf8"));
    const said = `${result.stdout ?? ""}${result.stderr ?? ""}`;
    if (!/failed tests in the initial test run/i.test(said)) throw new Error(`Stryker made no report.\n${said.slice(-2000)}`);
    return { ...readStryker('{"files":{}}'), failing: [{ key: "Stryker's first run of all tests", file: "", error: "at least one test fails" }] };
  } finally {
    git(repo, "worktree", "remove", "--force", copy);
  }
}
