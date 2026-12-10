import { gate } from "./evals";

gate("model-v1").then((g) => {
  for (const r of g.rows) console.log(`${r.name.padEnd(40)} ${r.passed}/${r.total}`);
  console.log(`gate: ${g.ship ? "PASS" : "FAIL"}`);
  process.exitCode = g.ship ? 0 : 1;
});
