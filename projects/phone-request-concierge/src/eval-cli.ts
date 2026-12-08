import { runEval } from "./eval";

const r = runEval();
const pct = (x: number) => (x * 100).toFixed(1) + "%";
for (const x of [...r.fields, ...r.safety]) console.log(`${x.label.padEnd(34)} ${x.correct}/${x.total}  ${pct(x.rate)}`);
console.log(`reliability single ${pct(r.reliability.single)}  failover ${pct(r.reliability.failover)}  goal ${pct(r.reliability.slo)}`);
for (const g of r.gates) console.log(`${g.pass ? "PASS" : "FAIL"}  ${g.name}`);
process.exit(r.pass ? 0 : 1);
