import { ROLE_LABEL, ROLES } from "./domain.js";
import { CASES } from "./eval-cases.js";
import { classify } from "./roles.js";

// Runs with no network. Gate is per role, so one strong class cannot hide a weak one.
let failed = false;
for (const role of ROLES) {
  const cases = CASES.filter(([, r]) => r === role);
  const right = cases.filter(([text]) => classify(text).role === role).length;
  console.log(`${ROLE_LABEL[role].padEnd(22)} ${right}/${cases.length}`);
  if (right < cases.length - 1) failed = true;
}
if (failed) {
  console.error("eval gate failed: a role misses more than one case");
  process.exit(1);
}
