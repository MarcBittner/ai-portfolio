import { evaluate } from "./eval.js";

const rows = evaluate();
console.table(rows.map(({ change, ...row }) => row));
const last = rows[rows.length - 1]!;
if (last.wronglyMerged || last.wrongFacts) {
  console.error("eval failed: the shipped variant merged different events or printed a wrong fact");
  process.exit(1);
}
