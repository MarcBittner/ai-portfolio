/** node src/cli.ts <folder>: the same rehearsal for a pipeline. Exit 0 go, 1 hold, 2 wrong input. */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { PGlite } from "@electric-sql/pglite";
import { changeRecord, fingerprints } from "./core/record.ts";
import { rehearse } from "./core/rehearse.ts";
import { InputError, type Bundle } from "./core/types.ts";

export const FILES: Record<keyof Bundle, string> = {
  running: "running.yaml", candidate: "candidate.yaml", destination: "destination.yaml", schema: "schema.sql",
  migrations: "migrations.sql", runningQueries: "running-queries.sql", candidateQueries: "candidate-queries.sql",
};

const folder = process.argv[2];
if (!folder) {
  console.error(`Usage: node src/cli.ts <folder with ${Object.values(FILES).join(", ")}>`);
  process.exit(2);
}
try {
  const bundle = Object.fromEntries(Object.entries(FILES).map(([k, f]) => [k, readFileSync(join(folder, f), "utf8")])) as unknown as Bundle;
  const report = await rehearse(await PGlite.create(), bundle);
  console.log(changeRecord(report, await fingerprints(bundle), [], null, new Date().toISOString()));
  process.exit(report.verdict.go ? 0 : 1);
} catch (e) {
  console.error(e instanceof InputError ? `${FILES[e.file]}${e.line ? `, line ${e.line}` : ""}: ${e.message}` : String((e as Error).message ?? e));
  process.exit(2);
}
