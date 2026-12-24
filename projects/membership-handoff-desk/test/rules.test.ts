import { describe, expect, it } from 'vitest';
import { DEFAULT_RULES, seedMembers } from '../src/domain.js';
import { draftRules, firstObject, readByRules, validate } from '../src/draft.js';
import { impact } from '../src/standing.js';

const EXAMPLE = 'Send renewal reminders at 90, 30 and 7 days. Give credential holders 10 percent off renewal.';

describe('plain-words rule changes', () => {
  it('reads the example without a model', () => {
    expect(readByRules(EXAMPLE).patch).toEqual({ reminderDays: [90, 30, 7], credentialDiscountPct: 10 });
  });

  it('asks when the request is vague', () => {
    const d = readByRules('Give people a bit more time and remind them earlier.');
    expect(d.patch).toEqual({});
    expect(d.questions.length).toBeGreaterThan(0);
  });

  it('drops unknown rules and out-of-limit values, and flags numbers nobody said', () => {
    const d = validate({ changes: { price: 1, graceDays: 400, credentialDiscountPct: 25 } }, '25 percent for holders', 'model');
    expect(d.patch).toEqual({ credentialDiscountPct: 25 });
    expect(d.warnings).toHaveLength(2);
  });

  it('holds back a number the request never said, and ignores values already in force', () => {
    const d = validate({ changes: { reminderDays: [90, 30], graceDays: 30 } }, 'give people more time', 'model', DEFAULT_RULES);
    expect(d.patch).toEqual({});
    expect(d.warnings).toEqual(['Held back reminderDays: 90 is not a number in the request.']);
    expect(d.questions).toHaveLength(1);
  });

  it('shows who is affected before anything changes', () => {
    const changes = impact(seedMembers(), DEFAULT_RULES, { ...DEFAULT_RULES, reminderDays: [90, 30, 7] });
    expect(changes.map((c) => c.member)).toContain('M-1001');
  });

  it('reads the first object out of a sloppy model reply', () => {
    expect(firstObject('{"questions":[`Which {plan}?`]}, {"x":1}')).toEqual({ questions: ['Which {plan}?'] });
  });

  it('falls back when the model call fails or returns junk', async () => {
    process.env.LLM_GATEWAY_URL = 'http://gateway.invalid';
    const down = await draftRules(EXAMPLE, DEFAULT_RULES, 'v', (async () => new Response('', { status: 429 })) as typeof fetch);
    expect(down.reader).toBe('rule-based reader');
    const junk = await draftRules(EXAMPLE, DEFAULT_RULES, 'v', (async () => Response.json({ choices: [{ message: { content: 'sure!' } }] })) as typeof fetch);
    expect(junk.reader).toBe('rule-based reader');
    delete process.env.LLM_GATEWAY_URL;
  });
});
