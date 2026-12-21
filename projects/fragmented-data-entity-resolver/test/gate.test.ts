import { runEval } from "../lib/engine/evaluate";
import { worldFromSeed } from "../lib/seed";

describe.each(["sports", "customer"] as const)("accuracy gate: %s", (kind) => {
  it("meets every floor", () => {
    const r = runEval(worldFromSeed(kind));
    const lines = Object.entries(r.modes).map(([m, row]) => `${m.padEnd(30)} P=${row.overall.precision.toFixed(3)} R=${row.overall.recall.toFixed(3)} F1=${row.overall.f1.toFixed(3)}`);
    console.log(`${kind}\n${lines.join("\n")}\ngrey zone ${JSON.stringify(r.grey_zone)}`);
    expect(r.gate_failures).toEqual([]);
  });
});
