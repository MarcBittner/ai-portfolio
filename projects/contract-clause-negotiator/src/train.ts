import { writeFileSync } from "node:fs";
import { artifact, testDocs, trainRows } from "./data.ts";
import { evaluate, train } from "./ml.ts";

const model = train(trainRows());
const report = evaluate(testDocs(), model);
writeFileSync(artifact("model.json"), JSON.stringify(model));
writeFileSync(artifact("eval.json"), JSON.stringify(report));
const pct = (x: number) => (100 * x).toFixed(0).padStart(3);
for (const r of [...report.rows, { category: "MACRO", ...report.macro }])
  console.log(r.category.padEnd(36), "n", String(r.model.support).padStart(3), ...(["keyword", "bm25", "model"] as const).map((k) => `| ${k} R ${pct(r[k].recall)} P ${pct(r[k].precision)}`));
