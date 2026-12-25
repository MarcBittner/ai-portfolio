import { afterEach, expect, test } from 'bun:test';
import { propose } from '../src/lib/server/agent';

const wire = { ref: 'W', date: '2026-10-28', payer: 'P', memo: 'onboarding and extra seats', cents: 393_568 };
const open = [
  { id: 'INV-1002', label: 'Onboarding', openCents: 185_000 },
  { id: 'INV-1003', label: '6 added seats', openCents: 211_068 }
];
const good = { applications: [{ invoice: 'INV-1002', cents: 185_000 }, { invoice: 'INV-1003', cents: 211_068 }], feeCents: 2_500 };
const says = (text: string) => async () => text;

test('without a model the rule finds the invoices that fit', async () => {
  const p = await propose(wire, open, null);
  expect(p).toMatchObject({ ...good, source: 'rule' });
});

test('a model answer that adds up is used and labelled', async () => {
  const p = await propose(wire, open, says('```json\n' + JSON.stringify(good) + '\n```'));
  expect(p).toMatchObject({ ...good, source: 'model' });
});

test('a model answer that does not add up, invents an invoice or is not JSON is thrown away', async () => {
  for (const bad of [
    JSON.stringify({ ...good, feeCents: 0 }),
    JSON.stringify({ applications: [{ invoice: 'INV-9', cents: 393_568 }], feeCents: 0 }),
    'null',
    'Looks fine to me'
  ]) {
    const p = await propose(wire, open, says(bad));
    expect(p).toMatchObject({ ...good, source: 'rule' });
    expect(p.note).toMatch(/rejected/i);
  }
});

test('a model that is down falls back to the rule and says so', async () => {
  const p = await propose(wire, open, async () => { throw new Error('down'); });
  expect(p.source).toBe('rule');
  expect(p.note).toMatch(/did not answer/i);
});

test('a dead address falls back to the rule', async () => {
  process.env.LLM_GATEWAY_URL = 'http://127.0.0.1:9';
  const p = await propose(wire, open);
  expect(p).toMatchObject({ ...good, source: 'rule' });
}, 20_000); // some machines never refuse a closed port, and the call gives up after 12 s

test('two matches that both fit are left to a person', async () => {
  const p = await propose({ ...wire, cents: 182_829 }, [open[0]!, { ...open[1]!, openCents: 329 }], null);
  expect(p.applications).toEqual([]);
  expect(p.options).toHaveLength(2);
});

test('the gateway is called at LLM_GATEWAY_URL', async () => {
  const server = Bun.serve({
    port: 0,
    fetch: async (req) => {
      const body = (await req.json()) as { model: string; messages: unknown[] };
      const ok = new URL(req.url).pathname === '/v1/chat/completions' && body.model && body.messages.length === 2 && req.headers.get('authorization') === 'Bearer test-key';
      return Response.json({ choices: [{ message: { content: ok ? JSON.stringify(good) : '' } }] });
    }
  });
  process.env.LLM_API_KEY = 'test-key';
  process.env.LLM_GATEWAY_URL = `http://127.0.0.1:${server.port}`;
  try {
    expect((await propose(wire, open)).source).toBe('model');
  } finally {
    server.stop(true);
  }
});

afterEach(() => {
  delete process.env.LLM_GATEWAY_URL;
  delete process.env.LLM_API_KEY;
});
