import { open } from './db';
import { advance, claim } from './engine';
import { writer } from './model';

const name = process.argv[2];
const db = open();
const SLOTS = 4;
let busy = 0, wake: (() => void) | undefined;

process.on('message', () => wake?.());
process.on('disconnect', () => process.exit(0));

const die = (): never => { process.kill(process.pid, 'SIGKILL'); throw new Error('unreachable'); };

async function loop() {
  for (;;) {
    let run;
    try { run = busy < SLOTS ? await claim(db, name) : undefined; } catch (e) { console.error('claim failed:', (e as Error).message); }
    if (run) {
      busy += 1;
      void advance(db, run, { write: writer, die })
        .catch((e) => console.error(`run ${run.id} stopped, it is taken up again after its lease:`, e.message))
        .finally(() => { busy -= 1; wake?.(); });
      continue;
    }
    await new Promise<void>((r) => { const t = setTimeout(r, 1000); wake = () => { clearTimeout(t); r(); }; });
  }
}
void loop();
process.send?.('ready');
