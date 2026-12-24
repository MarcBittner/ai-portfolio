// PHP is loaded by the worker at run time, so its files are served as they are instead of being bundled.
import { copyFileSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = join(dirname(fileURLToPath(import.meta.url)), '..');
const php = join(web, 'node_modules', 'php-wasm');
const sqlite = join(web, 'node_modules', 'php-wasm-sqlite');
const target = join(web, 'public', 'php');

rmSync(target, { recursive: true, force: true });
mkdirSync(target, { recursive: true });

const runtime = 'php8.3-web.mjs';
const wasm = readFileSync(join(php, runtime), 'utf8').match(/[0-9a-f]{40}\.wasm/)[0];
const helpers = ['PhpBase.mjs', 'OutputBuffer.mjs', '_Event.mjs', 'fsOps.mjs', 'resolveDependencies.mjs'];
for (const file of [runtime, wasm, ...helpers, 'LICENSE', 'NOTICE']) copyFileSync(join(php, file), join(target, file));
for (const file of ['php8.3-sqlite.so', 'php8.3-pdo-sqlite.so', 'libsqlite3.so']) copyFileSync(join(sqlite, file), join(target, file));
