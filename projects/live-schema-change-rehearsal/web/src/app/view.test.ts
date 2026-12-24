import { describe, expect, it } from 'vitest';
import type { Options, Result, Step } from './types';
import { estimateLine, firstLine, heldFor, strongestLock, time, verdict, versionCell, wayBack } from './view';

const options: Options = {
  rows: { requests: 4_200_000 }, mode: 'rolling', maxBlockSeconds: 2, longestQuerySeconds: 90,
  scanRowsPerSecond: 1_000_000, writeRowsPerSecond: 50_000, windowMinutes: 30,
};
const ok = { query: 'Open', ok: true, error: null };
const broken = { query: 'Open', ok: false, error: 'gone' };
const step = (over: Partial<Step>): Step => ({
  index: 1, unit: 1, afterRollout: false, inTransaction: true, sql: '', why: null, lockTimeoutSeconds: 0, concurrent: false,
  batchRows: 0, milliseconds: 1, error: null, locks: [], blocked: [], work: [], old: [ok], new: [ok], estimatedSeconds: 0, ...over,
});

describe('what a version sees at a step', () => {
  it('counts the wait to the end of the transaction', () => {
    const steps = [step({ blocked: ['Open'] }), step({ index: 2, estimatedSeconds: 84 }), step({ index: 3, unit: 2, estimatedSeconds: 9 })];
    expect(heldFor(steps[0], steps)).toBe(84);
    expect(versionCell(steps[0], steps, 'old', options)).toEqual({ text: '1 of 1 wait 84 s', tone: 'bad' });
  });

  it('calls a short lock a brief pause', () => {
    const s = step({ blocked: ['Open'], estimatedSeconds: 1.6 });
    expect(versionCell(s, [s], 'old', options).tone).toBe('wait');
  });

  it('puts a break before a wait, and does not blame a version that is gone', () => {
    const s = step({ blocked: ['Open'], old: [broken] });
    expect(versionCell(s, [s], 'old', options).text).toBe('1 of 1 break');
    expect(versionCell({ ...s, afterRollout: true }, [s], 'old', options)).toEqual({ text: 'cannot come back', tone: 'quiet' });
  });

  it('shows nobody waiting inside a maintenance window', () => {
    const s = step({ blocked: ['Open'], estimatedSeconds: 84 });
    expect(versionCell(s, [s], 'old', { ...options, mode: 'window' }).text).toBe('stopped');
  });
});

describe('texts', () => {
  it('shows the arithmetic of an estimate', () => {
    expect(estimateLine({ table: 'requests', rehearsalRows: 20_000, read: 0, written: 20_000, rewritten: false }, options))
      .toBe('requests: wrote 20,000 of 20,000 rehearsal rows, so 4,200,000 in production ÷ 50,000 per second = 84 s');
    expect(estimateLine({ table: 'requests', rehearsalRows: 20_000, read: 0, written: 0, rewritten: false }, options)).toBeNull();
  });

  it('writes times the way people say them', () => {
    expect([0.02, 0.1, 9.96, 88.2, 150, 7300].map(time)).toEqual(['0 s', '0.1 s', '10 s', '88 s', '2.5 min', '2 h']);
  });

  it('shortens a batch loop to the update inside it', () => {
    expect(firstLine('DO $$ BEGIN LOOP UPDATE t SET a = b\n WHERE id >= lo; COMMIT; END LOOP; END $$'))
      .toBe('Batches: UPDATE t SET a = b WHERE id >= lo');
  });

  it('names the strongest lock', () => {
    expect(strongestLock(step({ locks: [{ table: 'a', mode: 'RowExclusiveLock' }, { table: 'b', mode: 'AccessExclusiveLock' }] }))).toBe('ACCESS EXCLUSIVE');
    expect(strongestLock(step({}))).toBe('none');
  });

  it('says no with the number of reasons, and how long the way back is open', () => {
    const result = { ship: false, findings: [{}], steps: [], noWayBackAt: 12 } as unknown as Result;
    expect(verdict(result, { oldVersion: '4.6', newVersion: '4.7' }, 'rolling')).toBe('No. 1 reason to stop 4.7.');
    expect(wayBack(result)).toBe('until step 12');
    expect(wayBack({ ...result, noWayBackAt: null })).toBe('at every step');
  });
});
