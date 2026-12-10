import { baselineFor, gate, pct } from "./evals";

const g = gate("v2", baselineFor("v2"));
console.log(`labelled lines: ${g.cases}`);
console.log("lane        n   v1 recall  v2 recall  v2 precision");
g.candidate.perLane.forEach((l, i) =>
  console.log(`${l.lane.padEnd(10)} ${String(l.total).padStart(2)}   ${pct(g.current.perLane[i].recall).padStart(8)}  ${pct(l.recall).padStart(9)}  ${l.precision === null ? "-" : pct(l.precision)}`),
);
console.log(`overall: v1 ${pct(g.current.accuracy)}  v2 ${pct(g.candidate.accuracy)}  gate: ${g.ship ? "SHIP" : "BLOCK " + g.regressions.join("; ")}`);
const t = gate("v3", baselineFor("v3"));
console.log(`v3 against v2: ${t.ship ? "SHIP" : "BLOCK " + t.regressions.join("; ")}`);
process.exit(g.ship ? 0 : 1);
