import { describe, expect, it } from 'vitest';
import { MAX_ATTEMPTS, ingest, newWorkspace, reconcile, repair, replayDead, retry, sign } from '../src/pipeline.js';
import { sendTraffic } from '../src/traffic.js';

const ws0 = () => newWorkspace();
const send = (ws: ReturnType<typeof ws0>, id: string, type: string, member: string) => {
  const body = JSON.stringify({ id, type, member, at: '2027-03-01' });
  return ingest(ws, body, sign(ws.secret, body));
};
const find = (ws: ReturnType<typeof ws0>, id: string) => ws.members.find((m) => m.id === id)!;

describe('webhook intake', () => {
  it('rejects a bad signature and a malformed body', () => {
    const ws = ws0();
    expect(ingest(ws, '{}', 'nope').outcome).toBe('rejected');
    expect(ingest(ws, '{}', sign(ws.secret, '{}')).outcome).toBe('rejected');
    expect(ingest(ws, 'null', sign(ws.secret, 'null')).outcome).toBe('rejected');
    expect(ws.events).toHaveLength(0);
  });

  it('applies a repeated event once', () => {
    const ws = ws0();
    send(ws, 'a', 'renewal.paid', 'M-1002');
    const expires = find(ws, 'M-1002').expires;
    expect(send(ws, 'a', 'renewal.paid', 'M-1002').outcome).toBe('duplicate');
    expect(find(ws, 'M-1002').expires).toBe(expires);
  });

  it('holds an exam result that beats its order, then applies it', () => {
    const ws = ws0();
    expect(send(ws, 'x', 'exam.passed', 'M-2002').outcome).toBe('held');
    send(ws, 'o', 'order.paid', 'M-2002');
    expect(ws.held).toHaveLength(0);
    expect(find(ws, 'M-2002').credential).toBe(true);
  });

  it('keeps an exam result while the member system is still failing the order', () => {
    const ws = ws0();
    ws.faults.membership = 'timeout';
    send(ws, 'o', 'order.paid', 'M-2002');
    send(ws, 'x', 'exam.passed', 'M-2002');
    ws.faults.membership = 'ok';
    retry(ws);
    retry(ws);
    expect(find(ws, 'M-2002').credential).toBe(true);
    expect(reconcile(ws).gaps).toHaveLength(0);
  });

  it('asks instead of guessing when no rule covers a case', () => {
    const ws = ws0();
    expect(send(ws, 'l', 'exam.passed', 'M-1007').outcome).toBe('question');
    expect(send(ws, 'd', 'renewal.paid', 'M-1004').outcome).toBe('question');
    expect(find(ws, 'M-1007').credential).toBe(false);
  });
});

describe('delivery', () => {
  it('retries, gives up, and replays', () => {
    const ws = ws0();
    ws.faults.crm = 'timeout';
    send(ws, 'o', 'order.paid', 'M-2001');
    for (let i = 1; i < MAX_ATTEMPTS; i++) retry(ws);
    expect(ws.deliveries.find((d) => d.to === 'crm')!.status).toBe('dead');
    ws.faults.crm = 'ok';
    expect(replayDead(ws)).toBe(1);
    expect(reconcile(ws).gaps).toHaveLength(0);
  });

  it('finds records a system accepted and did not save, and resends them', () => {
    const ws = ws0();
    ws.faults.data = 'silent_drop';
    sendTraffic(ws);
    const { gaps } = reconcile(ws);
    expect(gaps.length).toBeGreaterThan(0);
    expect(gaps.every((g) => g.to === 'data' && g.sender === 'says delivered')).toBe(true);
    ws.faults.data = 'ok';
    repair(ws);
    expect(reconcile(ws).gaps).toHaveLength(0);
  });

  it('gives the morning traffic its stated results', () => {
    const ws = ws0();
    sendTraffic(ws);
    sendTraffic(ws);
    const count = (o: string) => ws.log.filter((l) => l.outcome === o).length;
    expect(ws.log.filter((l) => l.outcome !== 'released')).toHaveLength(12);
    expect([count('duplicate'), count('rejected'), count('held'), count('question'), count('released')]).toEqual([2, 2, 1, 2, 1]);
  });
});
