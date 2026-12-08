import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runEval } from "./eval";

(async () => {
  const r = await runEval();
  const pad = (s: string, n: number) => s.padEnd(n);
  console.log(pad("class", 62), "n  healed  abstained  wrong");
  for (const c of r.perClass) console.log(pad(c.label, 62), String(c.n).padEnd(3), String(c.healed).padEnd(7), String(c.abstained).padEnd(10), c.wrong);
  console.log(`total ${r.total.n}: healed ${r.total.healed}, abstained ${r.total.abstained}, wrong ${r.total.wrong}; pass ${r.total.pass}/${r.total.n}`);
  console.log(`dedupe: ${r.dedupe.vehicles} vehicles -> ${r.dedupe.merged} listings, false merges ${r.dedupe.falseMerges}, missed ${r.dedupe.missedMerges}`);
  for (const c of r.cases.filter((x) => !x.pass)) console.log(`FAIL ${c.feed} ${c.cls}: ${c.outcome} ${c.detail}`);
  const gate = JSON.parse(readFileSync(join(__dirname, "..", "..", "eval-baseline.json"), "utf8")) as { minPass: number };
  const bad = r.total.wrong > 0 || r.total.pass < gate.minPass || r.dedupe.falseMerges > 0 || r.dedupe.missedMerges > 0;
  console.log(bad ? `GATE FAILED (wrong must be 0, pass >= ${gate.minPass})` : "GATE OK");
  process.exit(bad ? 1 : 0);
})();
