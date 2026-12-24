import { readFileSync } from "node:fs";
import { type Score, readRows, score } from "../proof/evaluate.ts";

/** bun run eval [--set dev|holdout|stories] [--show]. Exit code 1 when more wrong lines are passed than recorded here.
 *  The two were found at the only look at the first 60 lines kept aside, and they are left as they are. docs/QUESTIONS.md says what changed after that. */
const RECORDED: Record<string, number> = { dev: 0, holdout: 2, stories: 0 };
const args = process.argv.slice(2);
const only = args.includes("--set") ? args[args.indexOf("--set") + 1] : null;
const all = readRows(readFileSync(new URL("../../eval/lines.csv", import.meta.url), "utf8"));
const sets = only ? [only] : ["dev", "holdout", "stories"];

const print = (name: string, s: Score) => {
  console.log(`${name}: ${s.lines} lines (${s.wrong} wrong, ${s.right} right)`);
  console.log(`  wrong lines passed:   ${s.wrongPassed} of ${s.wrong}`);
  console.log(`  right lines stopped:  ${s.rightStopped} of ${s.right}`);
  console.log(`  lines not checked:    ${s.notChecked} of ${s.lines} (${s.notCheckedWrong} of them wrong)`);
};
let worse = false;
for (const name of sets) {
  const { score: s, judged } = score(all.filter((r) => r.set === name));
  print(name, s);
  if (s.wrongPassed > RECORDED[name]!) worse = true;
  if (args.includes("--show") && name === "dev") {
    for (const j of judged) {
      const bad = j.got.verdict === "not_checked" || (j.label === "wrong") !== (j.got.verdict === "wrong");
      if (bad) console.log(`  ${j.id} ${j.kind} g${j.grade} is ${j.label}${j.mistake ? ` (${j.mistake})` : ""}, got ${j.got.verdict}\n     ${j.line}\n     ${j.context}\n     ${j.got.reason ?? ""}`);
    }
  }
}
if (!only) print("all", score(all).score);
process.exit(worse ? 1 : 0);
