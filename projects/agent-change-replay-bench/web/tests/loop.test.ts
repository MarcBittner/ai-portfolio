import { describe, expect, it } from 'vitest';
import { judge } from '../bench/judge';
import { runBench } from '../bench/run';
import { PAGE, RESOLVER, firstRound } from '../bench/sample';
import { START, causes, check, php, settle, shop } from './setup';

describe('round 1: the change the agent calls finished', () => {
  it('passes every test the agent wrote and still has three defects', async () => {
    const j = await check(firstRound);
    expect(j.agentTests).toMatchObject({ passed: 5, total: 5 });
    expect(j.status).toBe('send-back');
    expect(causes(j)).toEqual(['other-buyer', 'after-change', 'rule']);
  });
  it('shows whose entry leaked, from the real page and the real trace', async () => {
    const leak = (await check(firstRound)).findings[0]!;
    expect(leak).toMatchObject({ layer: 'cache', file: PAGE });
    const step = leak.example.steps[leak.example.failedStep]!;
    expect(step).toMatchObject({ who: 'pine-street-dental', expected: '$10.60', served: '$9.80', php: '$10.60', graphql: '$10.60', cold: '$10.60' });
    expect(step.html).toContain('Signed in as Pine Street Dental');
    expect(leak.why).toContain('Harbor Clinics');
  });
  it('explains both date errors by one slip in the PHP', async () => {
    const dates = (await check(firstRound)).findings.find((f) => f.cause === 'rule')!;
    expect(dates).toMatchObject({ layer: 'php', file: RESOLVER });
    expect(dates.why).toMatch(/UTC/);
    expect(dates.why).toMatch(/last day/);
  });
});

describe('the loop with the agent', () => {
  it('finds the defect round 2 brought in and the one the date error was hiding, then asks the client', async () => {
    const { rounds, last } = await settle(START);
    expect(rounds.map((r) => r.status)).toEqual(['send-back', 'send-back', 'ask-client']);
    expect(causes(rounds[1]!)).toEqual(['after-outage', 'past-midnight']);
    expect(last.questions).toMatchObject([{ rule: 'higherContract', taken: 'contract' }]);
    expect(last.questions[0]!.example).toMatchObject({ who: 'harbor-clinics', sku: 'LMP-7', prices: { contract: '$262.00', lower: '$249.00' } });
  });
  it('is ready when the client confirms what the code does, and goes back when the client does not', async () => {
    const { files } = await settle(START);
    expect((await check(files, { ...START, higherContract: 'contract' })).status).toBe('ready');
    const other = await check(files, { ...START, higherContract: 'lower' });
    expect(other.status).toBe('send-back');
    expect(other.findings).toHaveLength(1);
    expect(other.findings[0]).toMatchObject({ layer: 'php', cause: 'rule' });
  });
  it('ends at ready for every set of answers the client can give', async () => {
    for (const lastDay of ['yes', 'no'] as const) for (const calendar of ['store', 'utc'] as const) for (const higherContract of ['contract', 'lower'] as const) {
      const { last } = await settle({ lastDay, calendar, higherContract });
      expect([lastDay, calendar, higherContract, last.status, causes(last)]).toEqual([lastDay, calendar, higherContract, 'ready', []]);
    }
  });
  it('changes its verdict when a settled answer changes, without running the code again', async () => {
    const { files } = await settle({ ...START, higherContract: 'contract' });
    const seen = await runBench(files, shop, await php());
    expect(judge(seen, shop, { ...START, higherContract: 'contract' }).status).toBe('ready');
    expect(judge(seen, shop, { ...START, higherContract: 'contract', lastDay: 'no' }).findings[0]!.why).toMatch(/last day/);
  });
});
