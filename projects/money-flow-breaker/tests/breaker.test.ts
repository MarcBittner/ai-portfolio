import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';
import { ALL_KINDS, caseId, explore, isWrong, parseCaseId, runCase } from 'money-flow-breaker';
import { giftFlow, SAFE_VERSION } from 'gift-flow';
import { describe, expect, test } from 'vitest';
import refund from '../examples/refund.flow.js';
import { transfer } from './fixtures/transfer.js';

const run = promisify(execFile);
const safe = giftFlow('safe', SAFE_VERSION);
const cli = (...args: string[]) =>
  run('npx', ['breaker', ...args]).then(
    ({ stdout }) => ({ code: 0, stdout, stderr: '' }),
    (e: { code: number; stdout: string; stderr: string }) => e,
  );
/** Slow workers are left out: this flow keeps no lease, so a second worker is always wrong for it. */
const unleased = (id: string) => !id.includes('slow worker');

describe('finding the places', () => {
  test('one more step in the flow gives more cases, without a list to edit', async () => {
    const [one, two] = await Promise.all([explore(transfer({ planted: false })), explore(transfer({ planted: false, steps: 2 }))]);
    const names = (e: typeof one) => new Set(e.cases.map((c) => c.breaks[0]!.point));
    expect([...names(one)]).toEqual(['transfer/write 1 down', 'transfer/send 1', 'transfer/finish 1']);
    expect([...names(two)].filter((n) => !names(one).has(n))).toEqual(['transfer/write 2 down', 'transfer/send 2', 'transfer/finish 2']);
    expect(two.cases.length).toBe(2 * one.cases.length);
  });
  test('every id can be read back', async () => {
    const e = await explore(transfer({ planted: true }), { pairs: true });
    for (const c of [...e.cases, ...e.smallest]) expect(caseId(parseCaseId(c.id))).toBe(c.id);
    for (const kind of ALL_KINDS) {
      const id = `a/write it down: twice: ${kind} (time 2) [main]`;
      expect(parseCaseId(id).breaks[0]).toEqual({ point: 'a/write it down: twice', kind, nth: 2 });
      expect(caseId(parseCaseId(id))).toBe(id);
    }
  });
});

describe('a planted fault', () => {
  test('that needs two breaks is found, with the shortest sequence', async () => {
    const e = await explore(transfer({ planted: true }), { pairs: true });
    expect(e.smallest.filter((c) => c.breaks.length === 1 && unleased(c.id))).toEqual([]);
    const pairs = e.smallest.filter((c) => unleased(c.id)).map((c) => c.id);
    expect(pairs).toContain('transfer/send 1: crash after the call + transfer/ask about 1: reply lost [main]');
    expect(pairs.every((id) => id.includes('ask about 1: re'))).toBe(true);
  });
  test('is gone when the flow does not guess', async () => {
    const e = await explore(transfer({ planted: false }), { pairs: true });
    expect(e.smallest.filter((c) => unleased(c.id))).toEqual([]);
  });
  test('a pair is reported as one break when one is enough', async () => {
    const e = await explore(refund, { pairs: true });
    expect(e.pairs!.wrong).toBeGreaterThan(0);
    expect(e.smallest.every((c) => c.breaks.length === 1)).toBe(true);
  });
});

test('a break ends the worker: no catch and no finally runs after it', async () => {
  const ran: string[] = [];
  const flow = transfer({ planted: false });
  const watched: typeof flow = {
    ...flow,
    async open(env) {
      const world = await flow.open(env);
      return { ...world, work: async (w) => { try { return await world.work(w); } catch (e) { ran.push('catch'); throw e; } finally { ran.push(w.id); } } };
    },
  };
  const r = await runCase(watched, parseCaseId('transfer/send 1: crash after the call [main]'));
  expect(r.verdict).toBe('fine');
  expect(ran).toEqual(['Worker 2']);
});

describe('the command', () => {
  test('ends with 1 and the shortest sequence when a case fails', async () => {
    const { code, stdout } = await cli('examples/refund.flow.ts', '--pairs');
    expect(code).toBe(1);
    expect(stdout).toContain('refund/send the money: crash after the call');
    expect(stdout).toMatch(/\*\* Worker 1 dies/);
    expect(stdout).toContain('their list shows 50.00, our records show 25.00');
  });
  test('sees the same steps as a run in this process, a lost reply included', async () => {
    const id = 'charge/create the charge: reply lost [account]';
    const [{ stdout }, here] = await Promise.all([cli('packages/flows/src/gift.safe.ts', '--case', id, '--json'), runCase(safe, parseCaseId(id))]);
    const names = (r: Pick<typeof here, 'points'>) => r.points.map((p) => p.name);
    expect(names(here)).toContain('charge/plan another try: charge');
    expect(names(JSON.parse(stdout) as typeof here)).toEqual(names(here));
  });
  test('ends with 2 when there is no flow in the file', async () => {
    const { code, stderr } = await cli('tests/fixtures/transfer.ts');
    expect(code).toBe(2);
    expect(stderr).toContain('no default export');
  });
});

test('the two MCP tools answer over stdio, through the SDK client', async () => {
  const client = new Client({ name: 'test', version: '1.0.0' });
  await client.connect(new StdioClientTransport({ command: process.execPath, args: ['packages/breaker/bin/breaker.js', 'mcp', 'examples/refund.flow.ts'] }));
  const { tools } = await client.listTools();
  expect(tools.map((t) => t.name)).toEqual(['explore_flow', 'replay_case']);
  expect(tools.every((t) => t.annotations?.readOnlyHint)).toBe(true);
  const text = async (name: string, args: Record<string, unknown>) => {
    const r = await client.callTool({ name, arguments: args });
    return { isError: r.isError === true, text: (r.content as { text: string }[])[0]!.text };
  };
  const all = await text('explore_flow', {});
  const direct = await explore(refund);
  expect(all.text).toContain(`${direct.wrong} of ${direct.cases.length} breaks go wrong`);
  const id = direct.cases.find((c) => isWrong(c.verdict))!.id;
  expect(all.text).toContain(id);
  expect((await text('replay_case', { case: id })).text).toMatch(/^CASE .*\nRESULT +twice/);
  expect((await text('replay_case', { case: 'nonsense' })).isError).toBe(true);
  await client.close();
});
