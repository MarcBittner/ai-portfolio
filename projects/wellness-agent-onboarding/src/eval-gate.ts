import { OWN } from './clients.ts';
import { evaluate } from './evals.ts';

let failed = 0;
for (const id of ['gym', 'spa'] as const)
  for (const r of evaluate(id, OWN[id], null)) {
    console.log(`${r.pass ? 'pass' : 'FAIL'} ${id} ${r.id}: want ${r.want}, got ${r.got}`);
    if (!r.pass) failed++;
  }
process.exit(failed ? 1 : 0);
