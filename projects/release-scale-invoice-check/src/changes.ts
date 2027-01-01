/** 60 changes to billing code, from six kinds with varied numbers: 30 built with a fault and 30 without. */
import { sourceOf } from './versions.js';

export interface Change { id: number; kind: string; number: string; faulty: boolean; source: string }

const swap = (source: string, from: string | RegExp, to: string) => {
  if (typeof from === 'string' ? !source.includes(from) : !from.test(source)) throw new Error(`no ${from} to replace`);
  return source.replace(from, to);
};

export function changes(): Change[] {
  const all = sourceOf('BillWholeMonth');
  const entries = sourceOf('BillWholeMonthByEntries');
  const matters = sourceOf('BillWholeMonthByMatter');
  const out: Change[] = [];
  const add = (kind: string, number: string, faulty: boolean, source: string) => out.push({ id: out.length + 1, kind, number, faulty, source });
  const size = (n: number) => swap(matters, '(), 50)', `(), ${n})`);

  for (const tail of ['', 'ORDER BY Matter__c', 'LIMIT 200000', 'LIMIT 100000', 'LIMIT 75000', 'LIMIT 60000', 'LIMIT 45000', 'LIMIT 30000']) {
    add('All in one run', tail || 'no limit', true, tail ? swap(all, 'Billed__c = false\n', `Billed__c = false\n            ${tail}\n`) : all);
  }

  const each = `for (Matter__c m : MATTERS) {
            for (Time_Entry__c e : [
                SELECT Matter__c, Hours__c, Rate__c, Matter__r.Discount_Percent__c
                FROM Time_Entry__c
                WHERE Matter__c = :m.Id AND Billed__c = false
            ]) {
                entries.add(e);
            }
        }
        insert draft(entries);`;
  const loop = (over: string) => `List<Time_Entry__c> entries = new List<Time_Entry__c>();\n        ${each.replace('MATTERS', over)}`;
  for (const n of [250, 300, 400, 500]) {
    const body = swap(size(n), /List<Time_Entry__c> entries = \[[\s\S]*?\];\n        insert draft\(entries\);/, loop('matters'));
    add('A query for each matter in a loop', `portions of ${n} matters`, true, body);
  }
  for (const tail of ['', ' LIMIT 150', ' LIMIT 500']) {
    const body = swap(all, /List<Time_Entry__c> entries = \[[\s\S]*?\];\n        insert draft\(entries\);/,
      loop(`[SELECT Id FROM Matter__c WHERE Id IN (SELECT Matter__c FROM Time_Entry__c WHERE Billed__c = false)${tail}]`));
    add('A query for each matter in a loop', tail.trim() || 'no limit', true, body);
  }

  for (const n of [200, 300, 500, 750, 1000, 1500, 2000]) add('Portions by time entries', `${n}`, true, swap(entries, '(), 2000)', `(), ${n})`));
  add('Portions by time entries', '2000, no ORDER BY', true, swap(entries, '\n            ORDER BY Matter__c', ''));

  for (const n of [600, 800, 1000, 1200, 1500, 1800, 2000]) add('Portions by matters, too many in one', `${n}`, true, size(n));

  for (const n of [1, 5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 90, 100, 150, 200]) add('Portions by matters that fit', `${n}`, false, size(n));

  const words: [string, (s: string) => string][] = [
    ['a comment added', (s) => swap(s, '    public void finish', '    // Nothing to tidy up after the last portion.\n    public void finish')],
    ['entries renamed', (s) => s.replace(/\bentries\b/g, 'openEntries')],
    ['matters renamed', (s) => s.replace(/\bmatters\b/g, 'portion')],
    ['conditions swapped', (s) => swap(s, 'Matter__c IN :matters AND Billed__c = false', 'Billed__c = false AND Matter__c IN :matters')],
    ['bill renamed', (s) => s.replace(/\bbill\b/g, 'draftBill')],
  ];
  for (const n of [25, 50, 100]) for (const [what, rewrite] of words) add('A harmless change of text', `${n}, ${what}`, false, rewrite(size(n)));
  return out;
}
