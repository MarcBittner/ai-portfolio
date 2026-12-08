import * as fs from 'node:fs';
import * as path from 'node:path';
import { runEval, toMarkdown } from './eval';
import { createServer } from './server';

async function main() {
  const app = createServer(null);
  const port = await app.listen(0, '127.0.0.1');
  const rep = await runEval(port);
  const md = toMarkdown(rep);
  fs.writeFileSync(path.join(__dirname, '..', '..', 'eval-report.md'), md);
  process.stdout.write(md);
  await app.close();
  process.exit(rep.gate.ok ? 0 : 1);
}
main();
