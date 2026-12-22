import { runEvals } from "./evals.js";

const cases = await runEvals();
for (const c of cases) console.log(`${c.pass ? "PASS" : "FAIL"} ${c.group} · ${c.name} · ${c.got}`);
const failed = cases.filter((c) => !c.pass).length;
console.log(`${cases.length - failed}/${cases.length} passed`);
process.exit(failed ? 1 : 0);
