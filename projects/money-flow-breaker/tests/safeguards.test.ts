import { giftFlow, GUARDS, SAFE_VERSION, without } from 'gift-flow';
import type { GuardId } from 'gift-flow';
import { isWrong, parseCaseId, runCase } from 'money-flow-breaker';
import { describe, expect, test } from 'vitest';

/** For each safeguard one named case that needs it. */
const NEEDS: Record<GuardId, string> = {
  writeFirst: 'buy/move the money to the portfolio: crash after the call [account]',
  sameKey: 'charge/create the charge: reply lost [account]',
  askFirst: 'charge/create the charge: restart after three days [account]',
  messageOnce: 'charge/charge succeeded: message twice [account]',
  forwardOnly: 'buy/move the money to the portfolio: slow worker after the call [account]',
  askWhenSilent: 'handover/payout paid: message never comes [cash]',
};

describe('each safeguard is needed', () => {
  test.each(GUARDS.map((g) => [g.label, g.id] as const))('%s', async (_label, id) => {
    const which = parseCaseId(NEEDS[id]);
    const [off, on] = [await runCase(giftFlow('t', without(id)), which), await runCase(giftFlow('t', SAFE_VERSION), which)];
    expect(off.reached && on.reached).toBe(true);
    expect(isWrong(off.verdict)).toBe(true);
    expect(on.verdict).toBe('fine');
  });
});

describe('a slow worker', () => {
  test('that wakes up after its turn has its write refused, and the brokerage moved the money once', async () => {
    const r = await runCase(giftFlow('t', SAFE_VERSION), parseCaseId(NEEDS.forwardOnly));
    const texts = r.frames.map((f) => f.text);
    const refused = texts.indexOf("Worker 1's write is refused: the job has moved on without it");
    expect(refused).toBeGreaterThan(texts.indexOf('Worker 1 wakes up and goes on where it was'));
    expect(texts.indexOf('Worker 2 saves: write the answer down: purchase')).toBeLessThan(refused);
    expect(r.end.theirs.filter((x) => x.reference === 'gift-1/buy')).toHaveLength(1);
    expect(r.end.ours.filter((x) => x.reference === 'gift-1/buy')).toHaveLength(1);
  });
  test('that stood still before the request does not send it any more', async () => {
    const r = await runCase(giftFlow('t', SAFE_VERSION), parseCaseId('buy/move the money to the portfolio: slow worker before the call [account]'));
    expect(r.frames.some((f) => f.text.includes('its turn is over, so it does not send'))).toBe(true);
    expect(r.end.theirs.filter((x) => x.reference === 'gift-1/buy')).toHaveLength(1);
    expect(r.verdict).toBe('fine');
  });
});

test('a click before the 18th birthday is refused, in both versions', async () => {
  for (const guards of [SAFE_VERSION, without(...GUARDS.map((g) => g.id))]) {
    const r = await runCase(giftFlow('t', guards), parseCaseId('account/open my account: click too early [account]'));
    const early = r.frames.findIndex((f) => f.text.endsWith('(too early)'));
    expect(r.frames[early]!.at).toBe('2027-03-12T06:30:00.000Z');
    expect(r.frames[early + 1]!.text).toBe('Click: open my account');
    expect(r.verdict).toBe('fine');
  }
});
