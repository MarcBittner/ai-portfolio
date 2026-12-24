import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";
import type { Entry } from "./importers/types.js";
import { ROOT } from "./paths.js";
import { readRates, samplePeople } from "./sample/generate.js";

/** Writes the sample as two files. `--faultless` keeps every fault of the new supplier out, so both hold the same data. */
const { values } = parseArgs({ options: { out: { type: "string" }, only: { type: "string", default: "all" }, faultless: { type: "boolean", default: false } } });
if (!values.out) throw new Error("--out <directory> is needed");
const rates = readRates(join(ROOT, "sample/rates.json"));
// An account that shows no direction is refused, which is a difference too.
if (values.faultless) rates.chance_per_person.second_account_without_evidence = 0;
const people = [...samplePeople(rates, { only: values.only, faultless: values.faultless })];
mkdirSync(values.out, { recursive: true });
const write = (name: string, entries: Entry[]) =>
  writeFileSync(join(values.out!, name), JSON.stringify({ format: entries[0]!.format, people: entries.map(({ person, fetched_at, payload }) => ({ person, fetched_at, payload })) }));
write("current.json", people.map((p) => p.current));
write("new.json", people.map((p) => p.next));
