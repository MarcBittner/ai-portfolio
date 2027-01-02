import { describe, expect, it } from 'vitest';
import { record } from '../src/core/record.js';
import { play } from '../src/core/view.js';
import { answer, NOT_STOPPED } from '../src/server/api.js';
import { openStore } from '../src/server/store.js';

const RUN = 'query($split: Split!) { afternoon(split: $split) { runId headline sales { outcome reason } } }';
const SEND = 'mutation($runId: ID!) { sendPlan(runId: $runId) { sentAt owner record } }';

describe('the GraphQL door', () => {
  const store = openStore(':memory:');
  const ask = async (query: string, variables: object) => (await answer(store, { query, variables })) as any;

  it('shows the three kinds of decision on the afternoon of the page', async () => {
    const { data } = await ask(RUN, { split: 'bidders' });
    expect(new Set(data.afternoon.sales.map((s: any) => s.outcome))).toEqual(new Set(['reopen', 'stand', 'person']));
    expect(data.afternoon.sales[0].outcome).toBe('reopen');
    expect(data.afternoon.headline).toMatch(/^Stopped at \d+:\d\d PM\. Because of the new version, \d+ bids on \d+ houses were wrongly turned away/);
  });

  it('sending twice gives one plan', async () => {
    const { data } = await ask(RUN, { split: 'bidders' });
    const first = await ask(SEND, { runId: data.afternoon.runId });
    await new Promise((r) => setTimeout(r, 5));
    const second = await ask(SEND, { runId: data.afternoon.runId });
    expect(second.data).toEqual(first.data);
    expect(store.sentCount()).toBe(1);
  });

  it('refuses a run that is unknown or was not stopped', async () => {
    expect((await ask(SEND, { runId: 'nope' })).errors[0].message).toContain('no such run');
    const runId = store.add('bidders', null);
    expect((await ask(SEND, { runId })).errors[0].message).toBe(NOT_STOPPED);
  });

  it('two visitors get their own runs', async () => {
    const a = await ask(RUN, { split: 'houses' });
    const b = await ask(RUN, { split: 'houses' });
    expect(a.data.afternoon.runId).not.toBe(b.data.afternoon.runId);
  });

  it('does not run many fields in one request', async () => {
    const many = '{ a: afternoon(split: bidders) { runId } b: afternoon(split: houses) { runId } }';
    expect((await ask(many, {})).errors[0].message).toBe('Send one operation with one field.');
  });

  it('the same seed gives the same record, with no null or undefined in it', () => {
    const text = record(play('bidders'));
    expect(record(play('bidders'))).toBe(text);
    expect(text).not.toMatch(/null|undefined|NaN/);
    expect(text).toContain('Carry the front door time through the queue');
  });
});
