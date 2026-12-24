// Runs the review on the sample and stores the result for the first screen, next to the samples themselves.
import fs from "node:fs";
import { PGlite } from "@electric-sql/pglite";
import { defaults } from "../src/core/job.ts";
import { review } from "../src/core/review.ts";
import { extensions } from "../src/extensions.ts";
import { readApp } from "../src/node-files.ts";

const files = readApp("sample/grooming-app");
const result = await review({ app: "grooming-app", files, options: defaults() }, await PGlite.create({ extensions }));
if (result.stopped || result.counts.reached !== 6) throw new Error("The sample run is not the one that docs/SAMPLE.md describes.");

fs.mkdirSync("public/generated", { recursive: true });
fs.writeFileSync("public/generated/stored-run.json", JSON.stringify(result));
fs.writeFileSync("public/generated/samples.json", JSON.stringify({ sample: files, hanging: readApp("sample/hanging-schema") }));
process.exit(0); // the Postgres worker would keep the process alive
