import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { judgeFirm } from '../src/check.js';
import { firmDb, type FirmPlan } from '../src/data.js';

const cls = (name: string) => readFileSync(new URL(`../force-app/main/default/classes/${name}.cls`, import.meta.url), 'utf8');
const firm = (sizes: number[], discount = 10): FirmPlan =>
  ({ name: 'Test firm', total: sizes.reduce((a, b) => a + b, 0) + 100, sizes, discounts: sizes.map(() => discount), seed: 7 });
const run = (name: string, plan: FirmPlan) => judgeFirm(cls(name), firmDb(plan));

const small = firm([60, 45, 30, 25, 18, 12, 7, 3]);
const big = firm(Array.from({ length: 1500 }, () => 40)); // 60,000 entries to bill

describe('the change and its repairs', () => {
  it('is right at a small firm, whichever version', () => {
    for (const name of ['BillWholeMonth', 'BillWholeMonthIndexed', 'BillWholeMonthByEntries', 'BillWholeMonthByMatter']) {
      const r = run(name, small);
      expect([name, r.status, r.wrong.length]).toEqual([name, 'right', 0]);
    }
  });
  it('is stopped at record 50,001 at a big firm, with the line that was running', () => {
    const r = run('BillWholeMonth', big);
    expect(r.status).toBe('stopped');
    expect(r.stop).toMatchObject({ error: 'System.LimitException: Too many query rows: 50001', records: 50_000, line: 4 });
    expect(r.stop!.code).toContain('List<Time_Entry__c> entries = [');
  });
  it('is stopped all the same with an index', () => {
    expect(run('BillWholeMonthIndexed', big).stop).toMatchObject({ records: 50_000 });
  });
  it('finishes in portions of entries but bills a cut matter twice and loses discount', () => {
    // 1,500 matters of 40 entries divide evenly into portions of 2,000; one more entry cuts matters in two.
    expect(run('BillWholeMonthByEntries', firm([1, ...big.sizes])).status).toBe('wrong');
    const cut = run('BillWholeMonthByEntries', firm([1990, 400]));
    expect(cut.wrong).toHaveLength(1);
    expect(cut.wrong[0].billed).toHaveLength(2);
    expect(cut.wrong[0].cents).toBeGreaterThan(0);
  });
  it('recovers in portions of 50 matters', () => {
    const r = run('BillWholeMonthByMatter', big);
    expect([r.status, r.wrong.length, r.largest]).toEqual(['right', 0, 2000]);
  });
  it('stops at the 101st query of one run', () => {
    const source = `public class Loop {
      @AuraEnabled public static void run() {
        for (Matter__c m : [SELECT Id FROM Matter__c]) {
          List<Time_Entry__c> e = [SELECT Hours__c FROM Time_Entry__c WHERE Matter__c = :m.Id AND Billed__c = false];
        }
      }
    }`;
    const r = judgeFirm(source, firmDb(firm(Array.from({ length: 120 }, () => 2))));
    expect(r.stop).toMatchObject({ error: 'System.LimitException: Too many SOQL queries: 101', line: 4 });
  });
  it('never passes what it does not know', () => {
    for (const body of ['System.debug(1);', 'update new List<Time_Entry__c>();', 'try { } catch (Exception e) { }', 'while (true) { }',
      'List<Time_Entry__c> e = [SELECT COUNT() FROM Time_Entry__c];', 'Integer i = Limits.getQueries();', 'this is not Apex']) {
      const r = judgeFirm(`public class X { public static void run() { ${body} } }`, firmDb(small));
      expect([body, r.status]).toEqual([body, 'unknown']);
    }
  });
});
