import { describe, expect, it } from 'vitest';
import { parse, toCsv } from './csv';
import {
  addDays, breakEvenUnitCost, forecast, liveDecision, managerView, neededConfidence, notice, openItems, recordRate, recordView, stamp, testWork,
  totals, workKey, yourView, type Decisions, type Program, type Work,
} from './rules';
import { SAMPLE_CSV, SAMPLE_DATE } from './sample';

const work = (o: Partial<Work> = {}): Work => ({
  id: 'w1', name: 'Install', authority: 'signed', units: 10, accepted: 5, inProgress: 0, spent: 500_000, toGo: 500_000,
  unitsLast: 0, spentLast: 0, changeValue: 0, stopCost: 0, ...o,
});
const program = (o: Partial<Program> = {}): Program => ({
  id: 'p1', name: 'P', manager: 'M', type: 'FFP', signedValue: 1_200_000, fee: 0, allotted: 0, billed: 0, profitBooked: 0,
  quarterPlan: 0, burnMonth: 0, work: [work()], ...o,
});
const sample = () => {
  const r = parse(SAMPLE_CSV);
  if (!r.ok) throw new Error(r.errors.join('\n'));
  return r.programs;
};

describe('the test of a cost to go', () => {
  it('counts work in progress as half a unit', () => {
    // 4 accepted + 2 under way = 5 earned; 500k / 5 = 100k; 5 left = 500k
    const t = testWork(work({ accepted: 4, inProgress: 2 }));
    expect(t.rate).toEqual({ unitCost: 100_000, basis: 'job', count: 5 });
    expect(t.verdict).toBe('supported');
  });
  it('uses this quarter when three units were earned in it', () => {
    // 3 units for 200k this quarter, although the job average is 100k
    expect(recordRate(work({ unitsLast: 2, spentLast: 300_000 }))?.unitCost).toBeCloseTo(66_666.67, 1);
  });
  it('falls back to the whole job when only two units were earned this quarter', () => {
    expect(recordRate(work({ unitsLast: 3, spentLast: 100_000 }))).toEqual({ unitCost: 100_000, basis: 'job', count: 5 });
  });
  it('flags a low and a high figure, and lets a small gap pass', () => {
    expect(testWork(work({ toGo: 400_000 }))).toMatchObject({ verdict: 'low', gap: 100_000 });
    expect(testWork(work({ toGo: 650_000 }))).toMatchObject({ verdict: 'high', gap: -150_000 });
    expect(testWork(work({ toGo: 455_000 })).verdict).toBe('supported');
    expect(testWork(work({ toGo: 450_000 })).verdict).toBe('low');
  });
  it('says so when there is no record to test against', () => {
    expect(testWork(work({ accepted: 2, spent: 200_000 })).verdict).toBe('untested');
    expect(testWork(work({ accepted: 10, toGo: 0 })).verdict).toBe('done');
  });
  it('flags money still to go when every unit is accepted', () => {
    expect(testWork(work({ accepted: 10, toGo: 90_000 }))).toMatchObject({ verdict: 'high', gap: -90_000 });
  });
});

describe('what a cost overrun does to profit, by contract type', () => {
  const at = (p: Program, toGo: number) => forecast(p, () => toGo, () => 0);
  it('fixed price: profit is earned with cost, and the whole loss is booked at once', () => {
    // half done: half of 1.2M less 500k
    expect(at(program(), 500_000)).toMatchObject({ profitToDate: 100_000, profitTotal: 200_000, lossBookedNow: false });
    // estimate 1.3M against 1.2M: all 100k now, though the job is not finished
    expect(at(program({ profitBooked: 100_000 }), 800_000)).toMatchObject({ profitToDate: -100_000, quarter: -200_000, lossBookedNow: true });
  });
  it('cost plus: the fee stays, it is only earned more slowly', () => {
    const p = program({ type: 'CPFF', fee: 80_000, allotted: 900_000, signedValue: 3_000_000 });
    expect(at(p, 500_000)).toMatchObject({ profitToDate: 40_000, profitTotal: 80_000 });
    expect(at(p, 1_500_000)).toMatchObject({ profitToDate: 20_000, profitTotal: 80_000 });
  });
  it('cost plus: cost above the money allotted is not revenue', () => {
    const p = program({ type: 'CPFF', fee: 80_000, allotted: 450_000, signedValue: 2_000_000 });
    expect(at(p, 500_000).profitToDate).toBe(-50_000);
  });
  it('time and materials: more hours add profit until the ceiling, then take it away', () => {
    const p = program({ type: 'T&M', billed: 600_000, signedValue: 1_200_000 });
    expect(at(p, 400_000).profitTotal).toBeCloseTo(180_000);
    expect(at(p, 600_000).profitTotal).toBeCloseTo(100_000);
    expect(at(p, 800_000).profitTotal).toBeCloseTo(-100_000);
  });
});

describe('unsigned change work', () => {
  const extra = work({ id: 'w2', name: 'Extra', authority: 'unsigned', units: 0, accepted: 0, spent: 100_000, toGo: 200_000, changeValue: 400_000, stopCost: 50_000 });
  const p = program({ work: [work(), extra] });
  const on = stamp(extra);
  it('is counted by the manager and not by the record, while its cost stays', () => {
    expect(managerView(p).profitTotal).toBe(300_000); // 1.6M - 1.3M
    expect(recordView(p).profitTotal).toBe(-100_000); // 1.2M - 1.3M
  });
  it('stopping swaps the cost to go for the stop cost', () => {
    expect(yourView(p, { 'p1/w2': { kind: 'stop', on } }).profitTotal).toBe(50_000); // 1.2M - 1.15M
    expect(yourView(p, { 'p1/w2': { kind: 'keep', reason: 'x', on } }).profitTotal).toBe(-100_000);
    expect(yourView(p, { 'p1/w2': { kind: 'signed', mod: 'P00007', on } }).profitTotal).toBe(300_000);
  });
  it('gives the confidence at which keeping and stopping are worth the same', () => {
    const need = neededConfidence(extra);
    expect(need).toBe(0.75);
    const keep = (q: number) => q * extra.changeValue - extra.toGo;
    const stop = (q: number) => q * (extra.changeValue - extra.toGo) - extra.stopCost;
    expect(keep(need)).toBeCloseTo(stop(need));
    expect(keep(0.8)).toBeGreaterThan(stop(0.8));
    expect(keep(0.7)).toBeLessThan(stop(0.7));
  });
  it('never says stop when stopping costs more than finishing', () => {
    expect(neededConfidence({ ...extra, stopCost: 250_000 })).toBe(0);
  });
});

describe('funding notices', () => {
  // 365k a month x 12 / 365 = 12k a day
  const cpff = (spent: number) => program({ type: 'CPFF', fee: 1, allotted: 4_000_000, signedValue: 9e6, burnMonth: 365_000, work: [work({ spent, toGo: 0 })] });
  it('cost plus: due 60 days before cost reaches 75% of the money allotted', () => {
    // 3.0M is 75%; 1.2M away = 100 days; less 60 = 40
    expect(notice(cpff(1_800_000))).toMatchObject({ clause: 'FAR 52.232-22', dueIn: 40, state: 'later' });
    expect(notice(cpff(2_280_000))).toMatchObject({ dueIn: 0, state: 'soon' });
    expect(notice(cpff(2_400_000))).toMatchObject({ dueIn: -10, state: 'late' });
  });
  it('time and materials: due 30 days before billing reaches 85% of the ceiling', () => {
    // billed 1.1 x cost: 13.2k a day; ceiling 2M, 85% = 1.7M; 600k away = 45 days; less 30 = 15
    const p = program({ type: 'T&M', billed: 1_100_000, signedValue: 2_000_000, burnMonth: 365_000, work: [work({ spent: 1_000_000 })] });
    expect(notice(p)).toMatchObject({ clause: 'FAR 52.232-7', dueIn: 15, runsOutIn: 68, state: 'soon' });
  });
  it('fixed price needs none, nor does a program that spends nothing', () => {
    expect(notice(program({ burnMonth: 1 }))).toBeNull();
    expect(notice({ ...cpff(1), burnMonth: 0 })).toBeNull();
  });
});

describe('the sample division', () => {
  const by = (n: string) => sample().find((p) => p.name.startsWith(n))!;
  it('the tower program turns from profit into a loss', () => {
    const p = by('North');
    const t = testWork(p.work[1]!);
    expect(t).toMatchObject({ left: 22, managerUnitCost: 200_000, recordToGo: 6_160_000, gap: 1_760_000, verdict: 'low' });
    expect(t.rate).toEqual({ unitCost: 280_000, basis: 'quarter', count: 7 });
    expect(managerView(p).profitTotal).toBe(2_710_000);
    expect(recordView(p)).toMatchObject({ profitTotal: -712_000, quarter: -1_662_000 });
  });
  it('stopping the unsigned work there saves 450,000', () => {
    const p = by('North');
    const ds: Decisions = {};
    for (const w of p.work.slice(1, 3)) ds[workKey(p, w)] = { kind: 'record', on: stamp(w) };
    ds[workKey(p, p.work[3]!)] = { kind: 'keep', reason: '', on: stamp(p.work[3]!) };
    expect(yourView(p, ds).quarter).toBe(-1_662_000);
    ds[workKey(p, p.work[3]!)] = { kind: 'stop', on: stamp(p.work[3]!) };
    expect(yourView(p, ds).quarter).toBe(-1_212_000);
  });
  it('the console manager is right although the job average says otherwise', () => {
    const w = by('Dispatch').work[0]!;
    expect(w.spent / 56).toBe(60_000);
    expect(testWork(w).verdict).toBe('supported');
  });
  it('managers are above plan, the record is below zero', () => {
    const t = totals(sample(), {});
    expect(t.plan).toBe(1_400_000);
    expect(Math.round(t.manager / 1000)).toBe(1484);
    expect(Math.round(t.record / 1000)).toBe(-288);
    expect(t.yours).toBe(t.manager);
  });
  it('has seven open items, one of them a late notice', () => {
    const open = openItems(sample(), {}, SAMPLE_DATE);
    expect(open.map((i) => i.key)).toEqual(['p1/w2', 'p1/w3', 'p1/w4', 'p2/w1', 'p3//notice', 'p4/w1', 'p4//notice']);
    expect(notice(by('Network'))).toMatchObject({ state: 'late', dueIn: -69 });
    expect(notice(by('Radio'))).toMatchObject({ state: 'soon', dueIn: 8 });
  });
});

describe('decisions', () => {
  it('stop counting when the figures under them change', () => {
    const p = program({ work: [work({ toGo: 300_000 })] });
    const w = p.work[0]!;
    const ds: Decisions = { 'p1/w1': { kind: 'record', on: stamp(w) } };
    expect(openItems([p], ds, SAMPLE_DATE)).toEqual([]);
    const changed = { ...p, work: [{ ...w, toGo: 200_000 }] };
    expect(liveDecision(changed, changed.work[0]!, ds)).toBeNull();
    expect(openItems([changed], ds, SAMPLE_DATE)[0]).toMatchObject({ key: 'p1/w1', reopened: true });
  });
  it('own unit cost is used for the units left', () => {
    const p = program();
    expect(yourView(p, { 'p1/w1': { kind: 'own', unitCost: 120_000, reason: 'r', on: stamp(p.work[0]!) } }).estimate).toBe(1_100_000);
  });
  it('break-even unit cost', () => {
    const f = managerView(program());
    expect(breakEvenUnitCost(f, 500_000, 5)).toBe(140_000); // (1.2M - 500k) / 5
  });
  it('dates', () => {
    expect(addDays('2026-12-31', 8)).toBe('2027-01-08');
    // a monthly cost of a few cents puts the last day beyond what a date can hold
    expect(addDays('2026-12-31', 2e8)).toBe('9999-12-31');
    expect(addDays('2026-12-31', -2e8)).toBe('0001-01-01');
  });
});

describe('reading a table', () => {
  const errs = (t: string) => { const r = parse(t); return r.ok ? [] : r.errors; };
  it('survives a round trip', () => {
    const p = sample();
    p[0]!.name = 'A "quoted", name';
    expect(parse(toCsv(p))).toEqual({ ok: true, programs: p });
  });
  it('reads tabs, dollar signs, thousands and brackets', () => {
    const t = SAMPLE_CSV.replace(/,/g, '\t').replace(/16200000/g, '$16,200,000').replace(/\t950000\t500000/g, '\t(950,000)\t500000');
    const r = parse(t);
    expect(r.ok && r.programs[0]).toMatchObject({ signedValue: 16_200_000, profitBooked: -950_000 });
  });
  it('names the line and the column of a fault', () => {
    expect(errs(SAMPLE_CSV.replace('5200000', 'about 5M'))).toEqual(['Line 3: spent "about 5M" is not a number.', 'Line 3: spent_last is more than spent.']);
    expect(errs('')).toEqual(['The table is empty.']);
    expect(errs('a,b\n1,2')[0]).toContain('Missing: program');
    expect(errs(SAMPLE_CSV.split('\n')[0]!)).toEqual(['There are column names but no rows under them.']);
  });
  it('refuses rows of one program that disagree, and impossible units', () => {
    expect(errs(SAMPLE_CSV.replace('FFP,16200000', 'FFP,16300000'))).toContain('Line 3: signed_value for "North Sector Tower Refresh" differs from line 2.');
    expect(errs(SAMPLE_CSV.replace(',42,18,4,', ',42,40,4,'))).toEqual(['Line 3: accepted plus in_progress is more than units.']);
  });
});
