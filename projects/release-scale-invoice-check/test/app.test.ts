import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { compile } from '../src/apex.js';
import { changes } from '../src/changes.js';
import { judgeFirm } from '../src/check.js';
import { firmDb } from '../src/data.js';
import { NAMES, countsOf, fullFirm, standIn } from '../src/firms.js';
import { ownTests } from '../src/own-tests.js';
import { sourceOf } from '../src/versions.js';

// These run the built program, as the container does: `npm run build` comes before `npm test`.
const root = fileURLToPath(new URL('..', import.meta.url));
const saved = JSON.parse(readFileSync(join(root, 'data/firm-counts.json'), 'utf8'));
let dir: string;
let server: ChildProcess;
const base = 'http://127.0.0.1:18233';

beforeAll(async () => {
  dir = mkdtempSync(join(tmpdir(), 'firms-'));
  expect(spawnSync(process.execPath, ['dist/build-data.js', dir], { cwd: root }).status).toBe(0);
  server = spawn(process.execPath, ['dist/server.js'], { cwd: root, env: { ...process.env, PORT: '18233', FIRMS_DIR: dir } });
  await new Promise((ready) => server.stdout!.once('data', ready));
}, 120_000);
afterAll(() => { server?.kill(); rmSync(dir, { recursive: true, force: true }); });

const lines = async (version: string) => (await (await fetch(`${base}/api/run?version=${version}`)).text()).trim().split('\n').map((l) => JSON.parse(l));

describe('the firms', () => {
  it('have the committed five counts, and each stand-in has them too', () => {
    for (let i = 0; i < NAMES.length; i++) {
      const full = fullFirm(i);
      expect(countsOf(full)).toEqual(saved.firms[i]);
      expect(countsOf(standIn(saved.firms[i], i))).toEqual(saved.firms[i]);
    }
  });
});

describe('the count', () => {
  it('has 60 changes, and their own tests let every one through', () => {
    const all = changes();
    expect(all).toHaveLength(60);
    expect(all.filter((c) => c.faulty)).toHaveLength(30);
    for (const c of all) expect(ownTests(compile(c.source))).toEqual({ passed: 14, total: 14 });
  });
  it('lets one faulty change through: big matters side by side, which five counts do not tell', () => {
    const source = changes().find((c) => c.kind === 'Portions by matters, too many in one' && c.number === '800')!.source;
    const at = (plan: ReturnType<typeof fullFirm>) => judgeFirm(source, firmDb(plan)).status;
    expect(at(standIn(saved.firms[11], 11))).toBe('right');
    expect(at(fullFirm(11))).toBe('stopped');
  }, 60_000);
});

describe('the running app', () => {
  it('answers /health', async () => expect((await fetch(`${base}/health`)).status).toBe(200));
  it('stops two firms as written and with an index, and ships in portions of matters', async () => {
    for (const version of ['written', 'index']) {
      const out = await lines(version);
      expect(out).toHaveLength(14);
      expect(out[13].done.text).toBe('Do not ship. 10 firms are fine. 2 are stopped: the platform lets one run read 50,000 records, and Firm L has 184,000 time entries to bill.');
    }
    const fixed = await lines('matters');
    expect([fixed[13].done.code, fixed[13].largest]).toEqual([0, 10_139]);
  }, 60_000);
  it('finds wrong money where the run ends green', async () => {
    const out = await lines('entries');
    expect(out[13].done.text).toBe('Do not ship: the invoices of 160 matters at 9 firms are wrong, off by $56,701.10 in all.');
  }, 60_000);
  it('runs only its own four versions and serves only its own files', async () => {
    expect((await fetch(`${base}/api/run?version=../x`)).status).toBe(422);
    expect((await fetch(`${base}/api/run`, { method: 'POST', body: 'x' })).status).toBe(405);
    expect((await fetch(`${base}/package.json`)).status).toBe(404);
  });
});

describe('the command for a pipeline', () => {
  const cli = (file: string) => spawnSync(process.execPath, ['dist/cli.js', '--firms', dir, file], { cwd: root }).status;
  it('exits 1 for do not ship, 0 for ship, 2 for cannot be checked', () => {
    expect(cli('force-app/main/default/classes/BillWholeMonth.cls')).toBe(1);
    expect(cli('force-app/main/default/classes/BillWholeMonthByMatter.cls')).toBe(0);
    const odd = join(dir, 'Odd.cls');
    writeFileSync(odd, sourceOf('BillWholeMonth').replace('insert draft(entries);', 'System.debug(entries);'));
    expect(cli(odd)).toBe(2);
    expect(cli(join(dir, 'Missing.cls'))).toBe(2);
  }, 60_000);
});
