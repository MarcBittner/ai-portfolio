import { evaluate } from "./eval";

evaluate().then((r) => {
  console.table(r.faults);
  console.log(`triage: ${r.triage.filter((t) => t.ok).length}/${r.triage.length} labelled messages`);
  for (const t of r.triage.filter((x) => !x.ok)) console.log(`  miss: "${t.message}" expected ${t.expected}, got ${t.got}`);
  console.log(`reply gate: ${r.replyGate.filter((g) => g.rejectedBecause).length}/${r.replyGate.length} bad drafts rejected`);
  console.log(r.pass ? "PASS" : "FAIL");
  process.exit(r.pass ? 0 : 1);
});
