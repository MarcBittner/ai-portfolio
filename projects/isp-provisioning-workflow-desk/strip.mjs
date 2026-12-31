// The browser gets the TypeScript with its types blanked out; --check fails when the served files are stale.
import { readFileSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';

const check = process.argv.includes('--check');
if (!stripTypeScriptTypes) {
  console.log('node has no stripTypeScriptTypes, skipped');
  process.exit(0);
}
for (const name of ['engine', 'ui']) {
  const js = stripTypeScriptTypes(readFileSync(`src-ts/${name}.ts`, 'utf8')).replace(/[ \t]+$/gm, '');
  const path = `src/desk/static/${name}.js`;
  if (!check) writeFileSync(path, js);
  else if (readFileSync(path, 'utf8') !== js) {
    console.error(`${path} is stale: run npm run strip`);
    process.exit(1);
  }
}
