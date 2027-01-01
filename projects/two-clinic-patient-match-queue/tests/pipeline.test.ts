import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { spawn, type ChildProcess } from 'node:child_process';
import { startSystem, type System } from '../src/server/system.js';

const queueName = `t-pipeline-${process.pid}`;
let sys: System;
beforeAll(async () => { sys = await startSystem({ queueName }); }, 30_000);
afterAll(async () => { await sys.close(); });

const morning = async () => { const ws = await sys.desk.start(); await sys.desk.idle(ws); return ws; };

describe('the morning run', () => {
  it('files 35 messages, holds 3 for a person and stops 2', async () => {
    const ws = await morning();
    const s = await sys.desk.state(ws);
    expect(s.counts).toMatchObject({ received: 40, filed: 35, held: 3, stopped: 2, patients: 14, visits: 16 });
    expect(s.case?.records.map((r) => r.name)).toEqual(['Maria Santos', 'Maria Santos']);
  });
  it('files a visit that arrived before its patient, and says it waited', async () => {
    const ws = await morning();
    const m = (await sys.desk.state(ws)).messages.find((x) => x.id === 'RB-001')!;
    expect(m.status).toBe('filed');
    expect(m.note).toMatch(/waited for its patient/);
    const lines = (await sys.desk.trace(ws, 'riverbend', 'RB-001')).join('\n');
    expect(lines).toMatch(/arrived[\s\S]*waiting for the patient[\s\S]*filed/);
  });
  it('files held visits once a person answers, either way, and can take the answer back', async () => {
    for (const [answer, patients] of [['same', 14], ['not_same', 15]] as const) {
      const ws = await morning();
      const held = (await sys.desk.state(ws)).case!;
      await sys.desk.answer(ws, held.ref, answer);
      const s = await sys.desk.state(ws);
      expect(s.counts).toMatchObject({ filed: 38, held: 0, patients, visits: 18 });
      await sys.desk.undo(ws, s.merges[0].link);
    }
  });
  it('takes a merged chart apart, visits included', async () => {
    const ws = await morning();
    const before = (await sys.desk.state(ws)).merges.find((m) => m.name === 'Priya Raman')!;
    expect(before.visits).toHaveLength(2);
    await sys.desk.undo(ws, before.link);
    const s = await sys.desk.state(ws);
    expect(s.counts).toMatchObject({ patients: 15, visits: 16, filed: 35 });
  });
  it('holds a loosened merge back, and undoes it after it is applied', async () => {
    const ws = await morning();
    const view = await sys.desk.state(ws, 'name-dob-street');
    expect(view.proposals).toHaveLength(1);
    expect(view.proposals[0].wrong).toBe(true);
    expect(view.counts.patients).toBe(14);
    await sys.desk.applyLoosened(ws, 'name-dob-street');
    let s = await sys.desk.state(ws);
    expect(s.counts).toMatchObject({ held: 0, visits: 18, patients: 14 });
    await sys.desk.undo(ws, s.merges.find((m) => m.by === 'loosened rule')!.link);
    s = await sys.desk.state(ws);
    expect(s.counts).toMatchObject({ held: 3, visits: 16, patients: 14 });
  });
  it('keeps two visitors apart', async () => {
    const [one, two] = [await morning(), await morning()];
    await sys.desk.answer(one, (await sys.desk.state(one)).case!.ref, 'not_same');
    expect((await sys.desk.state(two)).counts.held).toBe(3);
  });
});

describe('exactly once', () => {
  it('doubles nothing when every message is sent again', async () => {
    const ws = await morning();
    await sys.desk.resend(ws);
    await sys.desk.idle(ws);
    const s = await sys.desk.state(ws);
    expect(s.resend).toEqual({ delivered: 40, before: { patients: 14, visits: 16 } });
    expect(s.counts).toMatchObject({ received: 40, filed: 35, held: 3, stopped: 2, patients: 14, visits: 16 });
  });
});

describe('the chart service down', () => {
  it('keeps failed jobs with their error and growing delays, and files them once it is back', async () => {
    const ws = await morning();
    await sys.desk.breakChart(ws);
    await expect.poll(async () => (await sys.desk.state(ws)).queue.jobs.filter((j) => j.tries >= 2).length, { timeout: 8000 }).toBe(3);
    let s = await sys.desk.state(ws);
    const retrying = s.queue.jobs.filter((j) => j.state !== 'failed');
    expect(retrying.map((j) => j.error)).toEqual(Array(3).fill('Chart service answered 503'));
    expect(retrying[0].waitSeconds).toBeGreaterThanOrEqual(2);
    expect(s.queue.oldestSeconds).toBeGreaterThanOrEqual(0);
    expect(s.counts.filed).toBe(35);
    await sys.desk.restoreChart(ws);
    await sys.desk.idle(ws);
    s = await sys.desk.state(ws);
    expect(s.counts).toMatchObject({ received: 43, filed: 38, visits: 19 });
    // What is left failed are the two messages no retry can fix.
    expect(s.queue.jobs.map((j) => j.state)).toEqual(['failed', 'failed']);
  }, 20_000);
});

describe('a worker killed in the middle of a job', () => {
  const workers: ChildProcess[] = [];
  const startWorker = (name: string, env: Record<string, string>) => {
    const child = spawn(process.execPath, ['--import', 'tsx', 'src/server/worker-main.ts'], {
      env: { ...process.env, QUEUE_NAME: name, CHART_URL: other.chartUrl, WORKER_LOCK_MS: '1500', ...env }, stdio: ['ignore', 'pipe', 'inherit'],
    });
    workers.push(child);
    return child;
  };
  const said = (child: ChildProcess, word: string) => new Promise<void>((done) => child.stdout!.on('data', (d) => { if (String(d).includes(word)) done(); }));
  let other: System;
  afterAll(async () => { for (const w of workers) w.kill('SIGKILL'); await other?.close(); });

  it.each(['before', 'after'] as const)('leaves one visit when killed %s the chart write', async (point) => {
    const name = `t-kill-${point}-${process.pid}`;
    other = await startSystem({ queueName: name, worker: false });
    const ws = await other.desk.createEmpty();
    await other.desk.deliver(ws, 'northside', { resourceType: 'Bundle', id: 'K-1', entry: [{ resource: { resourceType: 'Encounter', id: 'k-v1', subject: { reference: 'Patient/k-p1' }, period: { start: '2026-12-01' } } }] });
    const first = startWorker(name, { WORKER_PAUSE: point });
    await said(first, 'paused');
    first.kill('SIGKILL');
    startWorker(name, {});
    await other.desk.idle(ws, 20_000);
    const s = await other.desk.state(ws);
    expect(await other.desk.visitRows(ws)).toBe(1);
    expect(s.queue.jobs).toHaveLength(0);
    const lines = (await other.desk.trace(ws, 'northside', 'K-1')).join('\n');
    expect(lines.match(/picked up/g)).toHaveLength(2);
    if (point === 'after') expect(lines).toMatch(/already in the chart/);
    for (const w of workers) w.kill('SIGKILL');
    await other.close();
    other = undefined as unknown as System;
  }, 30_000);
});
