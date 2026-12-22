import { runEvals } from "./evals";
import { IMAGES } from "./images";

const expected: Record<string, boolean> = { "2026.12.1": true, "2026.12.2": true, "2026.12.3-open-net": false, "2026.12.4-leaky": true };
let wrong = 0;
for (const image of Object.values(IMAGES)) {
  const results = runEvals(image);
  const pass = results.every((r) => r.pass);
  if (pass !== expected[image.version]) wrong++;
  console.log(`${image.version}: ${results.filter((r) => r.pass).length}/${results.length} ${pass === expected[image.version] ? "as expected" : "UNEXPECTED"}`);
}
if (wrong) process.exit(1);
