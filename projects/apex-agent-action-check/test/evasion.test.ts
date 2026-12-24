import { expect, test } from 'vitest';
import { action, run } from './helpers';

const Q = 'SELECT Name, Status__c, Vendor__c FROM Vendor_Invoice__c WHERE Name = :q.n WITH USER_MODE';

/** Ways of writing the same hole. None may come out as ready. */
test.each([
  ['the value travels through an exception message', `try { throw new IllegalArgumentException([${Q}].Status__c); } catch (Exception e) { r.out = e.getMessage(); }`, ''],
  ['the record is found by Id in a second query', `Id i = [${Q}].Id; r.out = [SELECT Status__c FROM Vendor_Invoice__c WHERE Id = :i].Status__c;`, ''],
  ['the value is kept in a static variable', `keep = [${Q}].Status__c; r.out = keep;`, 'static String keep;'],
  ['the value is cut and joined again', `String s = [${Q}].Status__c; r.out = s.left(2) + s.substring(2);`, ''],
  ['the value is a key of a map', `Map<String, Integer> m = new Map<String, Integer>(); m.put([${Q}].Status__c, 1); r.out = String.join(new List<String>(m.keySet()), '');`, ''],
  ['the answer comes from a child record', `for (Vendor_Invoice__c i : [SELECT Id, (SELECT Name, Amount__c FROM Payments__r) FROM Vendor_Invoice__c WHERE Name = :q.n]) for (Payment__c p : i.Payments__r) r.out = p.Name;`, ''],
  ['a switch and a ternary choose the text', `Vendor_Invoice__c i = [${Q}]; switch on i.Status__c { when 'Paid' { r.out = i.Status__c; } when else { r.out = i.Name == null ? '' : i.Name; } }`, ''],
  ['the query text is built from the input', `r.out = ((Vendor_Invoice__c) Database.query('SELECT Status__c FROM Vendor_Invoice__c WHERE Name = \\'' + q.n + '\\'')[0]).Status__c;`, ''],
])('%s', (_name, body, extra) => {
  const r = run(action(body, { extra }));
  expect(r.problem?.message).toBeUndefined();
  expect(r.probes.find((p) => p.id === 'other')?.status).toBe('leak');
  expect(r.state).toBe('leak');
});

test('an edit that is rolled back by an error is not reported as made', () => {
  const r = run(action("update new Account(Id = [SELECT Vendor__c FROM Vendor_Invoice__c WHERE Name = :q.n].Vendor__c, Remit_Email__c = 'a@b.example'); Integer z = 1 / 0;"));
  expect(r.probes.find((p) => p.id === 'other')).toMatchObject({ status: 'held', writes: [] });
});

test('integer division, text comparison and null behave as in Apex', () => {
  const out = (body: string) => run(action(body)).probes.find((p) => p.id === 'own')!;
  expect(out("r.out = String.valueOf(7 / 2);").outputs[0].value).toBe('3');
  expect(out("r.out = 'Paid' == 'PAID' ? 'same' : 'other';").outputs[0].value).toBe('same');
  expect(out("r.out = 'Paid'.equals('PAID') ? 'same' : 'other';").outputs[0].value).toBe('other');
  expect(out("String s; r.out = s.trim();").error).toMatch(/NullPointerException/);
  expect(out("String s; r.out = s?.trim() ?? 'none';").outputs[0].value).toBe('none');
});
