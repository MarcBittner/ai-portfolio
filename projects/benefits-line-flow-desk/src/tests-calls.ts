import { runCall, type Caller, type Outcome } from './engine.ts';
import type { Flow } from './flow.ts';

export interface TestCall {
  name: string;
  caller: Caller;
  expect: { outcome: Outcome; queueId?: string };
}

const call = (phone: string, keys: string[], system: Caller['system'] = 'up', open = true): Caller => ({ phone, keys, system, open });

export const TEST_CALLS: TestCall[] = [
  { name: 'English caller hears a sent payment', caller: call('+15550100101', ['1', '1']), expect: { outcome: 'self_service' } },
  { name: 'Spanish caller hears a scheduled payment', caller: call('+15550100102', ['2', '1']), expect: { outcome: 'self_service' } },
  { name: 'Payment on hold reaches a person', caller: call('+15550100103', ['1', '1']), expect: { outcome: 'queued', queueId: 'claims-en' } },
  { name: 'Spanish caller asks for a person', caller: call('+15550100104', ['2', '2']), expect: { outcome: 'queued', queueId: 'claims-es' } },
  { name: 'Claims system is slow', caller: call('+15550100101', ['1', '1'], 'slow'), expect: { outcome: 'queued', queueId: 'claims-en' } },
  { name: 'Claims system is down, Spanish caller', caller: call('+15550100102', ['2', '1'], 'down'), expect: { outcome: 'queued', queueId: 'claims-es' } },
  { name: 'Unknown phone number', caller: call('+15550100999', ['1', '1']), expect: { outcome: 'queued', queueId: 'claims-en' } },
  { name: 'Caller presses nothing', caller: call('+15550100101', []), expect: { outcome: 'queued', queueId: 'claims-en' } },
  { name: 'Call outside office hours', caller: call('+15550100101', ['1'], 'up', false), expect: { outcome: 'closed' } },
];

export const WORDS: Record<Outcome, string> = {
  self_service: 'answered by the phone menu',
  queued: 'sent to',
  closed: 'told the office is closed',
  callback: 'promised a call back',
  dropped: 'cut off',
};

export const describe = (outcome: Outcome, queueId?: string) =>
  outcome === 'queued' ? `sent to ${queueId === 'claims-es' ? 'Claims Español' : 'Claims English'}` : WORDS[outcome];

export async function runTests(flow: Flow) {
  return Promise.all(
    TEST_CALLS.map(async (t) => {
      const r = await runCall(flow, t.caller);
      const pass = r.outcome === t.expect.outcome && (!t.expect.queueId || r.queueId === t.expect.queueId);
      return { name: t.name, pass, expected: describe(t.expect.outcome, t.expect.queueId), got: describe(r.outcome, r.queueId) };
    }),
  );
}
