import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runEval } from "./eval";

(async () => {
  const r = await runEval();
  console.log("class".padEnd(54), "n   pass  abstained  wrong");
  for (const c of r.perClass) console.log(c.label.padEnd(54), String(c.n).padEnd(3), String(c.pass).padEnd(5), String(c.abstained).padEnd(10), c.wrong);
  console.log(`total ${r.total.n}: pass ${r.total.pass}, wrong ${r.total.wrong}`);
  for (const c of r.cases.filter((x) => x.outcome !== "pass")) console.log(`FAIL ${c.cls}#${c.seed}: ${c.detail}`);
  const gate = JSON.parse(readFileSync(join(__dirname, "..", "..", "eval-baseline.json"), "utf8")) as { minPass: number };
  const bad = r.total.wrong > 0 || r.total.pass < gate.minPass;
  console.log(bad ? `GATE FAILED (wrong must be 0, pass >= ${gate.minPass})` : "GATE OK");
  process.exit(bad ? 1 : 0);
})();
