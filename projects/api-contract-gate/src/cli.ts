#!/usr/bin/env node
// CI entry point: node dist/src/cli.js base.yaml head.yaml  (exit 0 pass, 1 block, 2 bad input)
import { readFileSync } from "node:fs";
import { runGate } from "./gate.js";

const [base, head] = process.argv.slice(2);
try {
  if (!base || !head) throw new Error("usage: contract-gate <base.yaml> <head.yaml>");
  const r = runGate(readFileSync(base, "utf8"), readFileSync(head, "utf8"));
  for (const c of r.changes) console.log(`${c.severity.padEnd(8)} ${c.message}`);
  for (const l of r.lint) console.log(`lint     ${l}`);
  for (const e of r.errors) console.log(`compile  ${e.team}:${e.line} ${e.message}`);
  console.log(`${r.verdict}: ${r.breaking} breaking change(s), ${r.brokenTeams.length} team(s) fail to compile`);
  process.exitCode = r.verdict === "PASS" ? 0 : 1;
} catch (e) {
  console.error((e as Error).message);
  process.exitCode = 2;
}
