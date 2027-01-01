/** The same check for a pipeline: exit 0 ship, 1 do not ship, 2 cannot be checked. */
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { compile } from './apex.js';
import { judgeFirm } from './check.js';
import { CannotCheck } from './errors.js';
import { counts, openStandIns } from './stand-ins.js';
import { count, dollars, summary, type FirmResult } from './summary.js';

try {
  const { values, positionals } = parseArgs({ options: { firms: { type: 'string', default: 'firms' } }, allowPositionals: true });
  if (positionals.length !== 1) throw new CannotCheck('Usage: node dist/cli.js [--firms DIR] path/to/Class.cls');
  const program = compile(readFileSync(positionals[0], 'utf8'));
  const dbs = openStandIns(values.firms);
  const results: FirmResult[] = counts.map((c, i) => {
    const verdict = judgeFirm(program, dbs[i]);
    const detail = verdict.stop ? `line ${verdict.stop.line}: ${verdict.stop.error}`
      : verdict.status === 'wrong' ? `${count(verdict.wrong.length)} matters billed wrong, ${dollars(verdict.cents)}` : verdict.reason ?? '';
    console.log(`${c.name.padEnd(8)}${verdict.status.padEnd(9)}${detail}`);
    return { name: c.name, waiting: c.waiting, verdict };
  });
  const { code, text } = summary(results);
  console.log(text);
  process.exitCode = code;
} catch (e) {
  console.log(`Cannot be checked. ${e instanceof Error ? e.message : e}`);
  process.exitCode = 2;
}
