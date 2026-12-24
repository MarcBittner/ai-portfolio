import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { writeCiTest } from "./ci-test.ts";
import { fixesSql, writeNote } from "./core/note.ts";
import { defaults } from "./core/job.ts";
import { supervise, without } from "./supervise.ts";
import type { Job, Result } from "./core/types.ts";
import { readApp } from "./node-files.ts";
import { openNodeWorker } from "./node-worker.ts";

const USAGE = `Usage: node cli.mjs <folder or schema.sql> [options]
  --json                 print the result object instead of the note
  --out <folder>         write the note, the fixes and the test there
  --owner <table>        the customer table, if the tool picks the wrong one
  --shared <a,b>         tables that everyone may read
  --private <a,b>        tables without a path to a customer that are private
  --server-only          browsers do not reach the database directly
Exit code: 0 nothing reached, 1 something reached, 2 the review could not run or finish.`;

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { json: { type: "boolean" }, out: { type: "string" }, owner: { type: "string" }, shared: { type: "string" }, private: { type: "string" }, "server-only": { type: "boolean" } },
});
const [target] = positionals;
if (!target || !fs.existsSync(target)) {
  console.error(USAGE);
  process.exit(2);
}

const names = (text = ""): string[] => text.split(",").filter(Boolean);
const options = defaults();
for (const name of names(values.shared)) options.answers[name] = "shared";
for (const name of names(values.private)) options.answers[name] = "private";
if (values.owner) options.owner = values.owner;
if (values["server-only"]) options.direct = false;
let job: Job = {
  app: path.basename(path.resolve(target)),
  files: fs.statSync(target).isDirectory() ? readApp(target) : { "schema.sql": fs.readFileSync(target, "utf8") },
  options,
};

let result: Result;
for (let round = 0; ; round++) {
  result = await supervise(openNodeWorker, job, (event) => { if (event.type === "stage" && !values.json) console.error(`${event.label} ...`); });
  const next = without(job, result.stopped);
  if (!next || round === 5) break;
  console.error(`Stopped at ${result.stopped!.key}: ${result.stopped!.reason} Continuing without it.\n  ${result.stopped!.sql.slice(0, 300)}`);
  job = next;
}
if (values.out) {
  fs.mkdirSync(values.out, { recursive: true });
  fs.writeFileSync(path.join(values.out, "risk-note.md"), writeNote(result));
  fs.writeFileSync(path.join(values.out, "tenant-fixes.sql"), fixesSql(result));
  fs.writeFileSync(path.join(values.out, "tenant-isolation.test.mjs"), writeCiTest(result));
}
fs.writeSync(1, values.json ? JSON.stringify(result) : writeNote(result));
process.exit(result.stopped || !result.owner ? 2 : result.counts.reached ? 1 : 0);
