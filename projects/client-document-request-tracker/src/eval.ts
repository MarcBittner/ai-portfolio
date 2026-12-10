import { scorecard } from "./evals";

const s = scorecard();
for (const c of s.classes) console.log(`${c.verdict.padEnd(10)} ${c.correct}/${c.cases}`);
for (const m of s.misses) console.log(`miss: ${m.name} wanted ${m.want}, got ${m.got}`);
console.log(`false accepts: ${s.falseAccepts}`);
process.exitCode = s.falseAccepts ? 1 : 0;
