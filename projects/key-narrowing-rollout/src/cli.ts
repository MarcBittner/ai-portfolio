import { readFileSync, statSync, writeFileSync } from "node:fs";
import { analyseExport, COLUMNS, CsvError, grantsFile, MAX_BYTES, type Column, type Mapping } from "./csv.ts";

const usage = `narrow <audit.csv> [--out grants.json] [--keys key-ids.txt] [--map "time=created_at"]...

Reads an audit export and proposes, per key, the smallest set of permissions that covers what it did.
Columns: ${COLUMNS.join(", ")}. Nothing leaves this machine.`;
const fail = (m: string): never => { console.error(m); process.exit(2); };

const args = process.argv.slice(2), mapping: Mapping = {};
let file = "", out = "", keys: string[] = [];
const value = () => args.shift() ?? fail(usage);
while (args.length) {
  const a = args.shift()!;
  if (a === "--help" || a === "-h") { console.log(usage); process.exit(0); }
  else if (a === "--out") out = value();
  else if (a === "--keys") keys = readFileSync(value(), "utf8").split(/\r?\n/);
  else if (a === "--map") {
    const [to, from] = value().split("=");
    if (!COLUMNS.includes(to as Column) || !from) fail(`--map needs one of: ${COLUMNS.join(", ")}, then = and the name in your file.`);
    mapping[to as Column] = from;
  } else if (a.startsWith("-") || file) fail(usage);
  else file = a;
}
if (!file) fail(usage);
try {
  if (statSync(file).size > MAX_BYTES) console.error("Note: the page takes files up to 5 MB; here there is no limit.");
  const r = analyseExport(readFileSync(file, "utf8"), mapping, keys);
  if (r.missing.length) fail(`No column for: ${r.missing.join(", ")}.\nYour file has: ${r.columns.join(", ")}.\nUse --map "${r.missing[0]}=<name in your file>".`);
  console.log(`${r.rows} rows, ${r.from} to ${r.to} (${r.days} days), ${r.keys.length} keys`);
  for (const s of r.skipped) console.log(`  ${s.rows} rows left out: ${s.reason}`);
  for (const k of r.keys) {
    console.log(`\n${k.key}  ${k.calls} calls, last ${k.lastUsed}, ${k.search} search`);
    for (const g of k.grants) console.log(`  grant ${g.action} on ${g.kind === "all" ? "all" : g.resources.slice(0, 4).join(", ") + (g.kind === "environment" ? "*" : "") + (g.resources.length > 4 ? ` and ${g.resources.length - 4} more` : "")}  (${g.calls} calls, ${g.kind === "list" && g.resources.length > 1 ? "least seen name on " : ""}${g.sure.days} ${g.sure.days === 1 ? "day" : "days"})`);
    if (k.once.length) console.log(`  seen on one day only: ${k.once.length}. Ask the owner.`);
    if (k.rare.length) console.log(`  too rare to prove: ${k.rare.length}. Ask the owner.`);
    for (const o of k.offers) console.log(`  ${o.grant.action}: ${o.covers} names start with ${o.grant.resources[0]}: a list will be out of date`);
  }
  if (r.unused.length) console.log(`\nRevoke, do not narrow:\n${r.unused.map((u) => `  ${u.key}: ${u.why}`).join("\n")}`);
  for (const n of r.notes) console.log(`\nNote: ${n}`);
  if (out) { writeFileSync(out, JSON.stringify(grantsFile(r), null, 2) + "\n"); console.log(`\nWritten: ${out}`); }
} catch (e) { fail(e instanceof CsvError ? e.message : `Cannot read ${file}: ${(e as Error).message}`); }
