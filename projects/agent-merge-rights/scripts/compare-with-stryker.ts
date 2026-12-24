/** Runs the real Stryker once on the sample, stores its report, and writes docs/COMPARED-WITH-STRYKER.md. */
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { compare } from "../src/core/compare.ts";
import { tell } from "../src/core/sentences.ts";
import { compileProject } from "../src/engine/compile.ts";
import { measure } from "../src/engine/measure.ts";
import { workingTree } from "../src/node/repo.ts";
import { nodeWorkers } from "../src/node/workers.ts";

const root = join(import.meta.dirname, "..");
const stored = join(root, "docs/stryker-report.json");
const version = (JSON.parse(readFileSync(join(root, "node_modules/@stryker-mutator/core/package.json"), "utf8")) as { version: string }).version;

if (!process.argv.includes("--stored") || !existsSync(stored)) {
  const copy = mkdtempSync(join(tmpdir(), "stryker-"));
  cpSync(join(root, "sample"), copy, { recursive: true });
  symlinkSync(join(root, "node_modules"), join(copy, "node_modules"));
  writeFileSync(join(copy, "stryker.config.json"), JSON.stringify({
    testRunner: "vitest", plugins: ["@stryker-mutator/vitest-runner"], coverageAnalysis: "perTest", reporters: ["json"], concurrency: 4, mutate: ["src/**/*.ts", "!src/**/*.test.ts"],
    mutator: { excludedMutations: ["ArrayDeclaration", "ArrowFunction", "ConditionalExpression", "MethodExpression", "ObjectLiteral", "OptionalChaining", "Regex", "UnaryOperator"] },
  }));
  const result = spawnSync(join(root, "node_modules/.bin/stryker"), ["run"], { cwd: copy, encoding: "utf8" });
  if (!existsSync(join(copy, "reports/mutation/mutation.json"))) throw new Error(`${result.stdout}\n${result.stderr}`);
  const report = JSON.parse(readFileSync(join(copy, "reports/mutation/mutation.json"), "utf8")) as { files: object; schemaVersion: string; thresholds: object };
  const { files, schemaVersion, thresholds } = report;
  writeFileSync(stored, JSON.stringify({ schemaVersion, thresholds, framework: { name: "StrykerJS", version }, storedOn: new Date().toISOString().slice(0, 10), files }));
  rmSync(copy, { recursive: true, force: true });
}

const text = readFileSync(stored, "utf8");
const about = JSON.parse(text) as { storedOn: string; framework: { version: string } };
const files = Object.fromEntries(Object.entries(workingTree(join(root, "sample"))).filter(([path]) => path.startsWith("src/")));
const ours = await measure(files, { spawn: nodeWorkers(), compile: compileProject, workers: 4, limitMs: 1_000 });
const { pairs, oursAlone, theirsAlone } = compare(ours, text);
const differ = pairs.filter((pair) => !pair.agree);
const share = ((pairs.length - differ.length) / pairs.length) * 100;

const kinds = [...new Set(pairs.map((pair) => pair.ours.kind))].sort();
const lines = [
  "# Compared with Stryker", "",
  `Stryker ${about.framework.version} with its Vitest runner ran once on \`sample/\` on ${about.storedOn}. Its report is stored in \`docs/stryker-report.json\`. \`npm run compare\` runs it again and writes this file. A test compares a new run of the built-in engine with the stored report.`, "",
  `**${pairs.length - differ.length} of ${pairs.length} changes that both tools make have the same result: ${share.toFixed(1)} %.**`, "",
  "| Kind | Compared | Same result |", "| --- | ---: | ---: |",
  ...kinds.map((kind) => { const of = pairs.filter((pair) => pair.ours.kind === kind); return `| ${kind} | ${of.length} | ${of.filter((pair) => pair.agree).length} |`; }), "",
  "## Differences", "",
  ...(differ.length ? differ.map(({ ours: one, theirs }) => `- ${one.file}:${one.line}: ${tell(one)}. Built-in: ${one.result}. Stryker: ${theirs.result}, with \`${theirs.after.replace(/\s+/g, " ").slice(0, 80)}\`.`) : ["None."]), "",
  "## What is not compared", "",
  `- ${oursAlone} changes only the built-in engine makes. Stryker does not change numeric constants and does not remove single calls. The wrong timeouts of this demo are therefore not in a Stryker report: Stryker shows the same gap through \`>=\` that becomes \`>\`.`,
  `- ${theirsAlone} changes only Stryker makes, mostly empty texts and empty blocks of functions that return something.`,
  "- Two kinds are paired by place, not by text. For a state name the built-in engine takes another state, Stryker an empty text. For an early return Stryker empties the function.",
  "- Kinds of Stryker that have no counterpart were switched off for this run: arrays, objects, arrow functions, whole conditions, method names, optional chaining, regular expressions, signs.", "",
];
writeFileSync(join(root, "docs/COMPARED-WITH-STRYKER.md"), lines.join("\n"));
console.log(`${share.toFixed(1)} % of ${pairs.length}, ${differ.length} differ`);
