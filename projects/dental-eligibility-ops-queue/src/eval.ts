import { runEval } from "./evalset.js";

const report = runEval();
console.log(JSON.stringify(report, null, 2));
process.exit(report.gate === "pass" ? 0 : 1);
