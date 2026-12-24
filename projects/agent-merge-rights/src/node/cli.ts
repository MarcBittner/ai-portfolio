import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { availableParallelism } from "node:os";
import { dirname, join, resolve } from "node:path";
import { parseArgs } from "node:util";
import { gate } from "../core/gate.ts";
import { parseGitLog } from "../core/history.ts";
import { metricsText } from "../core/metrics.ts";
import { buildPolicy, checkRule, defaultPolicy, isAgent, noPart, partOf, type Policy, readPolicy } from "../core/policy.ts";
import { headline, type MergeRequest, outlook, partReports } from "../core/rights.ts";
import { sentence } from "../core/sentences.ts";
import { readStryker } from "../core/stryker.ts";
import { ciJob, codeOwners, type EngineName, nextTests, rightsFile } from "../core/takeaway.ts";
import { compileProject } from "../engine/compile.ts";
import { measure, type Measurement } from "../engine/measure.ts";
import { isCode, isTestSupport } from "../engine/paths.ts";
import type { Files } from "../engine/types.ts";
import { authorsOf, bothSides, cached, git, mergedSince, runStryker, workingTree } from "./repo.ts";
import { nodeWorkers } from "./workers.ts";

const HELP = `Where may a coding agent merge without a person?

  cli.mjs rights --repo . [--stryker reports/mutation/mutation.json] [--since 90d] [--log file] [--owners @group] [--limit 0.8]
      Measures every part, prints the table and writes agent-rights/ (rights, code owners, CI job, next tests).
      Without --stryker the small built-in engine runs. It knows Vitest tests that need no fake timers, no snapshots and no DOM.
  cli.mjs gate --repo . --base <commit> --head <commit> --author <login> [--engine builtin|stryker] [--metrics file] [--cache folder]
      Exit 0: an agent may merge. Exit 1: blocked. Exit 2: a person must approve. Exit 3: the gate itself failed.
`;

const POLICY = "agent-rights/rights.json";
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    repo: { type: "string", default: "." }, stryker: { type: "string" }, since: { type: "string", default: "90d" }, log: { type: "string" }, owners: { type: "string" },
    limit: { type: "string" }, base: { type: "string" }, head: { type: "string", default: "HEAD" }, author: { type: "string" }, engine: { type: "string", default: "builtin" },
    metrics: { type: "string" }, cache: { type: "string" }, out: { type: "string" }, help: { type: "boolean", default: false },
  },
});
const repo = resolve(values.repo);

function builtin(files: Files, only?: string[]): Promise<Measurement> {
  return measure(files, {
    spawn: nodeWorkers(join(repo, "package.json")), compile: compileProject, workers: Math.min(4, availableParallelism()), limitMs: 1_000, ...(only ? { only } : {}),
    ...(process.stderr.isTTY ? { onProgress: (done: number, total: number) => void process.stderr.write(`\r${done} of ${total} wrong changes${done === total ? "\n" : ""}`) } : {}),
  });
}

const measureParts = (files: Files, policy: Policy) => builtin(files, Object.keys(files).filter((path) => isCode(path) && !isTestSupport(path) && partOf(path, policy)));

const cell = (text: string | number, width: number) => String(text).padEnd(width);

async function rights(): Promise<number> {
  const policyPath = join(repo, POLICY);
  const given = existsSync(policyPath) ? readPolicy(readFileSync(policyPath, "utf8")) : defaultPolicy();
  if (values.limit !== undefined) given.rule = { ...given.rule, limit: Number(values.limit) };
  checkRule(given.rule);
  const report = values.stryker && (existsSync(resolve(values.stryker)) ? resolve(values.stryker) : join(repo, values.stryker));
  const measured = report ? readStryker(readFileSync(report, "utf8")) : await measureParts(workingTree(repo), given);
  const requests = values.log ? parseGitLog(readFileSync(resolve(values.log), "utf8")) : mergedSince(repo, values.since);
  const parts = partReports(measured, given, requests);
  if (parts.length === 0) throw new Error(noPart(given));
  const view = outlook(parts, requests, given);
  const engine: EngineName = report ? "stryker" : "builtin";
  const policy: Policy = buildPolicy(given, parts, `${new Date().toISOString().slice(0, 10)} with ${report ? "a Stryker report" : "the built-in engine"}`);

  console.log(`${headline(parts, view)}\n`);
  const width = Math.max(4, ...parts.map((part) => part.name.length)) + 2;
  console.log(`${cell("Part", width)}${cell("Caught", 12)}${cell("Low end", 9)}${cell("Requests", 10)}${cell("Right", 24)}Worst change that got through`);
  for (const part of parts) {
    const share = requests.length ? `${Math.round((part.touching / requests.length) * 100)} %` : "-";
    const notes = [part.same.length ? `${part.same.length} marked as same behaviour` : "", part.ignored ? `${part.ignored} left out by the Stryker configuration` : ""].filter(Boolean);
    console.log(`${cell(part.name, width)}${cell(`${part.caught} of ${part.tried}`, 12)}${cell(`${Math.round(part.low * 100)} %`, 9)}${cell(share, 10)}${cell(part.right === "agents" ? "agents may merge" : "a person must approve", 24)}${part.worst?.sentence ?? "-"}`);
    if (part.verdict !== "allowed") console.log(`${cell("", width)}${part.why}`);
    if (notes.length) console.log(`${cell("", width)}${notes.join(", ")}`);
  }
  if (measured.runs.done) console.log(`\n${measured.runs.done} test runs in place of ${measured.runs.withoutPlan}, and ${measured.runs.unchanged} on the unchanged code. ${measured.seconds.toFixed(1)} s.`);
  console.log(`\n${nextTests(view)}`);
  const folder = resolve(values.out ?? join(repo, "agent-rights"));
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, "rights.json"), rightsFile(policy));
  writeFileSync(join(folder, "code-owners.txt"), codeOwners(policy, values.owners));
  writeFileSync(join(folder, "gitlab-ci.yml"), ciJob(engine));
  writeFileSync(join(folder, "next-tests.md"), nextTests(view));
  console.log(`Written: ${folder}/rights.json, code-owners.txt, gitlab-ci.yml, next-tests.md`);
  return 0;
}

async function runGate(): Promise<number> {
  if (!values.base) throw new Error("--base is missing");
  if (values.engine !== "builtin" && values.engine !== "stryker") throw new Error("--engine is builtin or stryker");
  const { before, after, start } = bothSides(repo, values.base, values.head);
  let policy: Policy;
  try {
    policy = readPolicy(git(repo, "show", `${start}:${POLICY}`));
  } catch (error) {
    if (!String(error).includes("exist")) throw error;
    console.log(`There is no ${POLICY} on the target branch, so no part has a right.`);
    policy = defaultPolicy();
  }
  const engine = (files: Files, only: string[]) =>
    cached(values.cache, values.engine, files, only, async () => (values.engine === "stryker" ? runStryker(repo, start, files, only) : builtin(files, only)));
  const author = [values.author, ...authorsOf(repo, start, values.head)].find((name) => isAgent(name, policy)) ?? values.author;
  const decision = await gate({ before, after, policy, author, measure: engine });

  const words = { merge: "AN AGENT MAY MERGE", person: "A PERSON MUST APPROVE", blocked: "BLOCKED", "not an agent": "NO DECISION" };
  console.log(words[decision.outcome]);
  for (const reason of decision.reasons) console.log(`- ${reason}`);
  if (decision.lost.length) console.log("\nNo longer caught:");
  for (const change of decision.lost) console.log(`  ${change.file}:${change.line}  ${sentence(change)}`);
  if (decision.wouldPass.length) console.log("\nWrong changes that would have passed there:");
  for (const change of decision.wouldPass) console.log(`  ${change.file}:${change.line}  ${sentence(change)}`);
  console.log(`\n${decision.testRuns} test runs, ${decision.seconds.toFixed(1)} s`);
  if (values.metrics) writeFileSync(resolve(values.metrics), metricsText([decision]));
  return { merge: 0, "not an agent": 0, blocked: 1, person: 2 }[decision.outcome];
}

/** Measures the sample at build time for the first screen, which labels it so. */
async function sample(): Promise<number> {
  const root = resolve(dirname(process.argv[1]!), "../sample");
  const files = Object.fromEntries(readdirSync(join(root, "src"), { recursive: true, encoding: "utf8" }).filter(isCode).map((path) => [`src/${path}`, readFileSync(join(root, "src", path), "utf8")]));
  const history = JSON.parse(readFileSync(join(root, "history.json"), "utf8")) as { requests: MergeRequest[] };
  const measured = await builtin(files);
  const parts = partReports(measured, defaultPolicy(), history.requests);
  console.log(headline(parts, outlook(parts, history.requests, defaultPolicy())));
  const out = resolve(values.out ?? "measured.json");
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, JSON.stringify({ measuredAt: new Date().toISOString(), measured }));
  return 0;
}

try {
  const command = positionals[0];
  if (values.help || !command) console.log(HELP);
  else if (command === "rights") process.exitCode = await rights();
  else if (command === "gate") process.exitCode = await runGate();
  else if (command === "sample") process.exitCode = await sample();
  else throw new Error(`Unknown command: ${command}\n${HELP}`);
} catch (error) {
  console.error(error instanceof Error ? error.message : error);
  process.exitCode = 3;
}
