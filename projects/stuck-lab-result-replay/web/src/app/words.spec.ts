import { Incident } from './api';
import { clock, repairLabel, verdict, whyNot } from './words';

const base: Incident = {
  phase: 'LIVE', cause: 'BAD_RECORD', canRepair: true, since: '2027-01-01T14:02:00', waiting: 318, stuckPartitions: [2],
  partitions: [], history: [], blocker: null, exitCode: null, evidence: null, aside: null, proof: null, runbook: null,
  record: { correlationId: 'LAB-000061', partition: 2, offset: 20, field: 'Observation.valueQuantity.value', expected: 'a number', found: 'the text "<0.01"', body: '{}' },
};

describe('what the page says', () => {
  it('names the partition, the time it stopped and how much waits', () => {
    expect(verdict(base).headline).toBe('Stuck: partition 2 has not moved since 14:02:00, 318 results waiting');
    expect(verdict(base).detail).toContain('Observation.valueQuantity.value holds the text "<0.01" where a number belongs');
    expect(repairLabel(base)).toBe('Set this record aside and replay');
  });

  it('offers the repair that fits each cause', () => {
    expect(repairLabel({ ...base, cause: 'CONSUMER_DOWN' })).toBe('Restart the storing program and replay');
    expect(repairLabel({ ...base, cause: 'DATABASE_BLOCKED' })).toBe('End the blocking session and replay');
  });

  it('says why the button cannot be pressed', () => {
    expect(whyNot({ ...base, cause: 'HEALTHY', canRepair: false })).toBe('No stop found yet, so there is nothing to repair.');
    expect(whyNot(base)).toBe('');
  });

  it('never claims success when the count does not balance', () => {
    const proof = { sent: 10, stored: 8, setAside: 1, held: 0, redelivered: 0, doubles: 0, missing: 1, balanced: false };
    expect(verdict({ ...base, phase: 'PROVEN', proof }).headline).toBe('The count does not balance');
  });

  it('prints a clock time with leading zeros', () => {
    expect(clock('2027-01-01T04:05:06')).toBe('04:05:06');
  });
});
