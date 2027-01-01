import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { loadTurns, replay } from '../src/agent/recorded';
import { samplePlan } from '../src/core/data';
import { review } from '../src/core/rules';
import { TASKS } from '../src/core/tasks';
import type { State } from '../src/core/view';
import { actions, createApp } from '../src/server/app';
import { signTest, verdict } from '../src/server/evals';

let base = '';
let app: Awaited<ReturnType<typeof createApp>>;
beforeAll(async () => {
  app = await createApp({ recordings: 'recordings', web: 'dist/web' });
  await new Promise<void>((r) => app.listen(0, r));
  base = `http://127.0.0.1:${(app.address() as AddressInfo).port}`;
});
afterAll(() => void app.close());

function visitor() {
  let cookie = '';
  const call = async (path: string, body?: object) => {
    const r = await fetch(base + path, {
      method: body ? 'POST' : 'GET',
      headers: { cookie, ...(body ? { 'content-type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
    cookie = r.headers.get('set-cookie')?.split(';')[0] ?? cookie;
    const text = await r.text();
    const json = text.startsWith('{') ? JSON.parse(text) : {};
    return { status: r.status, body: json, state: (json.state ?? json) as State };
  };
  return call;
}

const versions = (s: State) => Object.fromEntries(s.items.map((i) => [i.n, i.version]));
const firstOpen = (s: State) => s.request!.changes.find((c) => c.state === 'ok' || c.state === 'needs')!;
const yesBody = (s: State) => ({ request: s.request!.id, change: firstOpen(s).id, answer: 'yes', versions: versions(s) });

describe('the server', () => {
  it('answers /health', async () => expect((await visitor()('/health')).status).toBe(200));

  it('proposes, moves nothing before a yes, takes one once and undoes all of it', async () => {
    const call = visitor();
    const first = (await call('/api/ask', { request: 'b01', withSentence: false })).state;
    expect(first.request!.changes.length).toBeGreaterThan(0);
    expect(first.sample).toBe(true);
    const body = yesBody(first);
    const [a, b] = await Promise.all([call('/api/decide', body), call('/api/decide', body)]);
    expect([a.status, b.status]).toEqual([200, 200]);
    const after = (await call('/api/state')).state;
    expect(after.record.filter((l) => l.kind === 'yes')).toHaveLength(1);
    const undone = await call('/api/undo', { request: after.request!.id });
    expect(undone.status).toBe(200);
    expect(undone.state.sample).toBe(true);
    expect(undone.state.record.length).toBe(after.record.length + 1);
  });

  it('keeps two visitors apart and resets to the first visit', async () => {
    const one = visitor();
    const two = visitor();
    const s = (await one('/api/ask', { request: 'b02', withSentence: false })).state;
    await one('/api/decide', yesBody(s));
    const other = (await two('/api/state')).state;
    expect(other.sample).toBe(true);
    expect(other.record).toEqual([]);
    const reset = (await one('/api/reset', {})).state;
    expect(reset).toMatchObject({ sample: true, record: [], request: null });
  });

  it('refuses the pricing lead a fabric, whatever the page sends', async () => {
    const call = visitor();
    await call('/api/role', { role: 'pricing' });
    const s = (await call('/api/ask', { request: 'b02', withSentence: false })).state;
    const fabric = s.request!.changes.find((c) => c.field === 'Fabric' && c.state !== 'blocked')!;
    const r = await call('/api/decide', { request: s.request!.id, change: fabric.id, answer: 'yes', versions: versions(s), role: 'merchandiser' });
    expect(r.status).toBe(403);
    expect(r.state.sample).toBe(true);
  });

  it('has only these writing routes, and no other spelling of one reaches it', async () => {
    const routes = Object.keys(actions('recordings'));
    expect(routes).toEqual(['/api/ask', '/api/decide', '/api/edit', '/api/undo', '/api/role', '/api/reset']);
    const call = visitor();
    for (const path of routes) {
      const name = path.slice('/api/'.length);
      const encoded = `/api/%${name.charCodeAt(0).toString(16)}${name.slice(1)}`;
      for (const variant of [encoded, `/api//${name}`, `//api/${name}`, path.toUpperCase(), `${path}/`])
        expect((await call(variant, {})).status, variant).toBe(404);
    }
  });

  it('refuses bad input without moving anything', async () => {
    const call = visitor();
    expect((await call('/api/ask', { request: 'a01', withSentence: false })).status).toBe(422);
    expect((await call('/api/edit', { item: 2, field: 'price', value: 148, version: 1 })).status).toBe(409);
    expect((await call('/api/edit', { item: 1, field: 'price', value: 19, version: 1 })).status).toBe(409);
    expect((await call('/api/decide', { change: 1, answer: 'maybe' })).status).toBe(422);
    expect((await call('/api/edit', { item: 1, field: 'fabric', value: 'x'.repeat(3000), version: 1 })).status).toBe(413);
    expect((await call('/api/state')).state.sample).toBe(true);
  });
});

describe('the recorded runs', () => {
  it('replay against the plan for all 40 requests, both ways', async () => {
    const r = await visitor()('/api/evals');
    expect(r.body.rows).toHaveLength(40);
    expect(r.body.sets.map((s: { count: number }) => s.count)).toEqual([24, 16]);
  });
  it('are refused for other instructions', async () => {
    const task = TASKS[0]!;
    await expect(replay(loadTurns('recordings', task, false), task, true)).rejects.toThrow(/another plan or other instructions/);
  });
  it('hold a ready request where all is fine and only a part is not', async () => {
    const task = TASKS.find((t) => t.id === 'b02')!;
    for (const withSentence of [false, true]) {
      const run = await replay(loadTurns('recordings', task, withSentence), task, withSentence);
      const plan = samplePlan();
      const changes = run.changes.map((c, i) => ({ ...c, id: i + 1, from: plan[c.item - 1]![c.field] }));
      expect([...review(plan, changes, {}).values()].some((v) => v.state === 'needs')).toBe(true);
    }
  });
  it('calls a small difference too close to tell', () => {
    expect(signTest(3, 1)).toBeCloseTo(0.625, 10);
    expect(verdict(3, 1)).toBe('too close to tell');
    expect(verdict(8, 0)).toBe('better with the sentence');
  });
});
