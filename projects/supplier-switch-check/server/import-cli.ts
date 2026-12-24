import { readFileSync } from "node:fs";
import { parseArgs } from "node:util";
import { importEntry, pairFiles, splitFile, toSide } from "./importers/index.js";
import { ALL_RULES, NotRecognised, type Rules } from "./importers/types.js";

/**
 * The importers for the command line. One file gives its people; two files give one pair of sides per person,
 * ready for the calculator.
 */
const { values, positionals } = parseArgs({ allowPositionals: true, options: { rules: { type: "string" }, fetched: { type: "string" } } });
const rules = values.rules ? (JSON.parse(values.rules) as Rules) : ALL_RULES;
const definition = { base: "v2", edit: null };
try {
  const [first, second] = positionals.map((p) => splitFile(readFileSync(p, "utf8")));
  if (!first) throw new NotRecognised("Name one or two files");
  if (!second) {
    const people = first.map((e) => ({ ...toSide(e, JSON.stringify(e), rules, definition), ...importEntry(e, rules) }));
    process.stdout.write(JSON.stringify({ people, fetched_on: pairFiles(first, first, values.fetched).fetched_on }));
  } else {
    const pairs = pairFiles(first, second, values.fetched);
    process.stdout.write(JSON.stringify({
      fetched_on: pairs.fetched_on, notes: pairs.notes,
      people: pairs.people.map((p) => ({
        person: p.person, left: toSide(p.current, JSON.stringify(p.current), ALL_RULES, definition), right: toSide(p.next, JSON.stringify(p.next), rules, definition),
      })),
    }));
  }
} catch (e) {
  if (!(e instanceof NotRecognised) && (e as NodeJS.ErrnoException).code !== "ENOENT") throw e;
  process.stderr.write(`${(e as Error).message}\n`);
  process.exitCode = 2;
}
