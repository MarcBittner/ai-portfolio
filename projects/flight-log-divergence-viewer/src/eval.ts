import { DETECTORS, type Detector } from "./analyze";
import { gate } from "./evals";

for (const d of Object.keys(DETECTORS) as Detector[]) {
  const g = gate(d);
  console.log(`\n${d}: ${DETECTORS[d].note}`);
  for (const r of g.rows) console.log(`  ${r.title.padEnd(28)} ${r.correct}/${r.total}${r.medianDelay === null ? "" : `  median ${r.medianDelay} s after onset`}`);
  console.log(`  ${g.ships ? "SHIP" : "BLOCK: " + g.failing.join(", ")}`);
}
if (!gate("sustained").ships) process.exit(1);
