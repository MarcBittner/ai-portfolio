// The pipeline step: exits 1 when the change named in CHANGE would break a shipped app version.
import { check } from './contract.js';

const result = check(process.env.CHANGE ?? 'add-promotions', process.env.KEEP_OLD === '1');
for (const app of result.apps) {
  console.log(`${app.breaks.length ? 'BREAKS' : 'ok    '} ${app.label}${app.breaks.map((b) => ` ${b.path}: wants ${b.want}, got ${b.got}`).join(';')}`);
}
process.exit(result.ships ? 0 : 1);
