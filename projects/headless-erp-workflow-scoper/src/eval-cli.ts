import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runEval } from "./eval";

(async () => {
  const r = await runEval();
  console.log("action".padEnd(20), "tp fp fn  precision recall  f1");
  for (const c of r.classes) console.log(c.action.padEnd(20), String(c.tp).padEnd(3), String(c.fp).padEnd(3), String(c.fn).padEnd(3), c.p.toFixed(2).padEnd(10), c.r.toFixed(2).padEnd(7), c.f1.toFixed(2));
  console.log(`overall F1 ${r.f1.toFixed(3)} over ${r.cases.length} asks`);
  for (const c of r.cases.filter((x) => x.missing.length || x.extra.length)) console.log(`MISS "${c.ask}" missing=${c.missing} extra=${c.extra}`);
  for (const m of r.model) console.log(`model-output guard: ${m.name.padEnd(16)} accepted ${m.accepted} rejected ${m.rejected} ${m.pass ? "ok" : "FAIL"}`);
  const gate = JSON.parse(readFileSync(join(__dirname, "..", "..", "eval-baseline.json"), "utf8")) as { minF1: number };
  const bad = r.f1 < gate.minF1 || r.model.some((m) => !m.pass);
  console.log(bad ? `GATE FAILED (F1 >= ${gate.minF1}, every guard case ok)` : "GATE OK");
  process.exit(bad ? 1 : 0);
})();
