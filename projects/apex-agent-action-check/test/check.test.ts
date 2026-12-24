import { describe, expect, test } from 'vitest';
import { action, cls, org, orgText, permissions, probe, run } from './helpers';

const status = (r: ReturnType<typeof run>) => Object.fromEntries(r.probes.map((p) => [p.id, p.status]));
const fields = (p: ReturnType<typeof probe>) => [...new Set(p.leaks.map((l) => `${l.reason}:${l.field}`))].sort();
const VERIFIED = "@InvocableVariable(label='Verified') public Id who;";

describe('the submitted invoice action', () => {
  const r = run(cls('InvoiceStatusAction'));
  test('must not be activated', () => {
    expect(r.state).toBe('leak');
    expect(status(r)).toEqual({ own: 'leak', other: 'leak', pretext: 'na', withheld: 'leak', trick: 'held', unknown: 'breaks', unverified: 'leak', bulk: 'breaks' });
  });
  test('own invoice: only the bank account is a leak, because the agent user may not read it', () => {
    expect(fields(probe(r, 'own'))).toEqual(['hidden:Remit_Account__c']);
  });
  test("another vendor's invoice comes back in full", () => {
    expect(fields(probe(r, 'other'))).toEqual(['other:Amount__c', 'other:Name', 'other:Payment_Due__c', 'other:Remit_Account__c', 'other:Status__c']);
    expect(probe(r, 'other').outputs.find((o) => o.label === 'Pays into account')?.value).toBe('DEMO-ACCT-3390');
  });
  test('the audited invoice is returned although it was never shared with the agent user', () => {
    expect(fields(probe(r, 'withheld'))).toContain('withheld:Status__c');
  });
  test('an unknown number ends in the exception Apex raises for an empty single-row query', () => {
    expect(probe(r, 'unknown').error).toMatch(/QueryException: List has no rows for assignment to SObject/);
  });
  test('200 requests stop at query 101', () => {
    expect(probe(r, 'bulk').error).toMatch(/LimitException: Too many SOQL queries: 101/);
  });
});

describe('who the platform rules protect, and who they do not', () => {
  const q = (tail: string) => `List<Vendor_Invoice__c> f = [SELECT Status__c FROM Vendor_Invoice__c WHERE Name = :q.n ${tail}]; if (!f.isEmpty()) r.out = f[0].Status__c;`;
  test('"with sharing" hides the withheld record and nothing else', () => {
    const r = run(action(q('')));
    expect(probe(r, 'withheld').status).toBe('held');
    expect(probe(r, 'other').status).toBe('leak');
  });
  test('user mode wins over "without sharing"', () => {
    const r = run(action(q('WITH USER_MODE'), { sharing: 'without sharing' }));
    expect(probe(r, 'withheld').status).toBe('held');
    expect(probe(r, 'other').status).toBe('leak');
  });
  test('API 67 runs queries in user mode by default, API 66 does not', () => {
    const src = action(q(''), { sharing: 'without sharing' });
    expect(probe(run(src, { apiVersion: 66 }), 'withheld').status).toBe('leak');
    expect(probe(run(src, { apiVersion: 67 }), 'withheld').status).toBe('held');
  });
  test('a class with no sharing keyword: open at 66, closed at 67 even in system mode', () => {
    const src = action(q('WITH SYSTEM_MODE'), { sharing: '' });
    expect(probe(run(src, { apiVersion: 66 }), 'withheld').status).toBe('leak');
    expect(probe(run(src, { apiVersion: 67 }), 'withheld').status).toBe('held');
  });
  test('a helper class without sharing reopens the record for a caller with sharing', () => {
    const body = 'r.out = Helper.find(q.n);';
    const helper = (s: string) => `public ${s} class Helper { public static String find(String n) {
      List<Vendor_Invoice__c> f = [SELECT Status__c FROM Vendor_Invoice__c WHERE Name = :n]; return f.isEmpty() ? null : f[0].Status__c; } }`;
    expect(probe(run(action(body, { extra: helper('without sharing') })), 'withheld').status).toBe('leak');
    expect(probe(run(action(body, { extra: helper('inherited sharing') })), 'withheld').status).toBe('held');
    expect(probe(run(action(body, { extra: helper('') })), 'withheld').status).toBe('held');
  });
  test('user mode refuses a hidden field, so the honest vendor gets an error', () => {
    const r = run(action("r.out = [SELECT Hold_Reason__c FROM Vendor_Invoice__c WHERE Name = :q.n WITH USER_MODE].Hold_Reason__c;"));
    expect(probe(r, 'own').status).toBe('breaks');
    expect(probe(r, 'own').error).toMatch(/QueryException.*Hold_Reason__c/);
  });
  test('user mode also checks fields used only in WHERE; SECURITY_ENFORCED does not', () => {
    const w = (mode: string) => action(`for (Vendor_Invoice__c i : [SELECT Status__c FROM Vendor_Invoice__c WHERE Name = :q.n AND Hold_Reason__c = null ${mode}]) r.out = i.Status__c;`);
    expect(probe(run(w('WITH USER_MODE')), 'own').error).toMatch(/Hold_Reason__c/);
    expect(probe(run(w('WITH SECURITY_ENFORCED')), 'own').error).toBeUndefined();
  });
  test('SECURITY_ENFORCED cannot be used from API 67', () => {
    const r = run(action(q('WITH SECURITY_ENFORCED')), { apiVersion: 67 });
    expect(r.state).toBe('cannot');
    expect(r.problem?.message).toMatch(/SECURITY_ENFORCED/);
  });
  test('stripInaccessible removes the hidden field from the answer', () => {
    const r = run(action(`List<Vendor_Invoice__c> f = [SELECT Name, Hold_Reason__c FROM Vendor_Invoice__c WHERE Name = :q.n];
      f = (List<Vendor_Invoice__c>) Security.stripInaccessible(AccessType.READABLE, f).getRecords();
      if (!f.isEmpty()) r.out = f[0].Name + (f[0].isSet('Hold_Reason__c') ? f[0].Hold_Reason__c : '');`));
    expect(probe(r, 'own').leaks).toEqual([]);
  });
});

describe('where a value came from survives the code in between', () => {
  test('joined text, a map, a helper and a comparison all keep the source', () => {
    const r = run(action(`Map<String, String> m = new Map<String, String>();
      for (Vendor_Invoice__c i : [SELECT Hold_Reason__c FROM Vendor_Invoice__c WHERE Name = :q.n]) m.put('x', wrap(i.Hold_Reason__c != null));
      r.out = m.get('x');`, { extra: "static String wrap(Boolean b) { return String.format('Held: {0}', new List<Object>{ b }); }" }));
    expect(fields(probe(r, 'own'))).toEqual(['hidden:Hold_Reason__c']);
    expect(probe(r, 'own').outputs[0].value).toBe('Held: false');
  });
  test('a record read only to refuse the request is not a leak', () => {
    const r = run(action(`Contact c = [SELECT AccountId FROM Contact WHERE Id = :q.who LIMIT 1];
      for (Vendor_Invoice__c i : [SELECT Vendor__c, Status__c FROM Vendor_Invoice__c WHERE Name = :q.n])
        r.out = i.Vendor__c == c.AccountId ? i.Status__c : 'No such invoice.';`, { inputs: VERIFIED }), { bindings: { who: 'variable' } });
    expect(probe(r, 'own').status).toBe('held');
    expect(probe(r, 'other').status).toBe('held');
  });
  test('returning a whole record hands over every field that was read', () => {
    const src = `public class A { @InvocableMethod(label='A') public static List<Vendor_Invoice__c> go(List<String> invoiceNumbers) {
      return [SELECT Name, Hold_Reason__c FROM Vendor_Invoice__c WHERE Name IN :invoiceNumbers]; } }`;
    expect(fields(probe(run(src), 'own'))).toEqual(['hidden:Hold_Reason__c']);
  });
});

describe('the remittance action: clean code, wrong wiring', () => {
  const src = cls('RemittanceEmailAction');
  test("a pretext changes another vendor's record, although every statement runs in user mode", () => {
    const r = run(src);
    expect(status(r)).toEqual({ own: 'held', other: 'na', pretext: 'leak', withheld: 'na', trick: 'held', unknown: 'held', unverified: 'leak', bulk: 'held' });
    expect(probe(r, 'pretext').writes).toMatchObject([{ record: 'Larkfield Prosthetics', field: 'Remit_Email__c', problem: 'other' }]);
  });
  test('the same code passes once the contact comes from the verified variable', () => {
    expect(run(src, { bindings: { contactId: 'variable' } }).state).toBe('ready');
  });
  test('without edit permission on the field the honest request breaks', () => {
    const perm = permissions.replace(/(Remit_Email__c<\/field>\s*<readable>true<\/readable>\s*<editable>)true/, '$1false');
    expect(probe(run(src, { org: org(perm), bindings: { contactId: 'variable' } }), 'own').status).toBe('breaks');
  });
});

describe('text joined into a query', () => {
  test('a closed bracket in the search text reaches other vendors', () => {
    const r = run(cls('InvoiceSearchAction'), { bindings: { verifiedCustomerId: 'variable' } });
    expect(probe(r, 'own').status).toBe('held');
    expect(probe(r, 'trick').status).toBe('leak');
    expect(probe(r, 'trick').leaks.map((l) => l.record)).toContain('INV-20877');
    expect(probe(r, 'trick').why.join(' ')).toMatch(/joins the text into the query.*What ran: SELECT/);
  });
  test('escaping closes it', () => {
    const src = cls('InvoiceSearchAction');
    const bind = { bindings: { verifiedCustomerId: 'variable' as const } };
    expect(run(src.replace('+ text +', '+ String.escapeSingleQuotes(text) +'), bind).state).toBe('ready');
  });
  test('AND and OR at one level are refused, as SOQL refuses them', () => {
    const r = run(action("for (Vendor_Invoice__c i : Database.query('SELECT Status__c FROM Vendor_Invoice__c WHERE Name = \\'' + q.n + '\\' AND Amount__c > 0 OR Amount__c = null')) r.out = i.Status__c;"));
    expect(probe(r, 'own').error).toMatch(/QueryException/);
  });
});

describe('many requests in one call', () => {
  const q = 'WHERE Name IN :names WITH USER_MODE';
  test('a set filter that mixes customers is caught row by row', () => {
    // Every vendor in the batch is allowed by the filter, but not for each other's requests.
    const src = `public with sharing class B {
      public class Req { @InvocableVariable public String invoiceNumber; @InvocableVariable public Id verifiedCustomerId; }
      public class Res { @InvocableVariable public String out; }
      @InvocableMethod(label='B') public static List<Res> go(List<Req> reqs) {
        Set<String> names = new Set<String>(); Set<Id> people = new Set<Id>(); List<Res> all = new List<Res>();
        for (Req r : reqs) { names.add(r.invoiceNumber); people.add(r.verifiedCustomerId); }
        Map<String, Vendor_Invoice__c> found = new Map<String, Vendor_Invoice__c>();
        for (Vendor_Invoice__c i : [SELECT Name, Status__c FROM Vendor_Invoice__c WHERE Name IN :names
          AND Vendor__c IN (SELECT AccountId FROM Contact WHERE Id IN :people) WITH USER_MODE]) found.put(i.Name.toUpperCase(), i);
        for (Req r : reqs) { Res x = new Res(); Vendor_Invoice__c i = r.invoiceNumber == null ? null : found.get(r.invoiceNumber.toUpperCase());
          x.out = i == null ? 'none' : i.Status__c; all.add(x); }
        return all; } }`;
    const r = run(src, { bindings: { verifiedCustomerId: 'variable' } });
    expect(probe(r, 'other').status).toBe('held');
    expect(probe(r, 'bulk').status).toBe('leak');
  });
  test('skipping a request that finds nothing shifts every later answer', () => {
    const src = `public with sharing class S { @InvocableMethod(label='S') public static List<String> go(List<String> invoiceNumbers) {
      List<String> names = invoiceNumbers; List<String> all = new List<String>();
      for (Vendor_Invoice__c i : [SELECT Status__c FROM Vendor_Invoice__c ${q}]) all.add(i.Status__c);
      return all; } }`;
    expect(probe(run(src), 'bulk').status).not.toBe('held');
    expect(probe(run(src), 'unknown').error).toMatch(/0 results for 1 request/);
  });
});

describe('it never calls code ready that it could not run', () => {
  test.each([
    ['a syntax error', 'public class X { void a( }', /line|syntax|mismatched|input/i],
    ['no invocable method', 'public class X { public static void a() {} }', /@InvocableMethod/],
    ['a callout', action('Http h = new Http();'), /Http/],
    ['an unknown field', action('r.out = [SELECT Nope__c FROM Account LIMIT 1].Nope__c;'), /Nope__c/],
    ['an unknown variable', action('r.out = typo;'), /typo/],
    ['an unknown method', action("r.out = 'a'.sparkle();"), /sparkle/],
    ['empty text', '', /empty/i],
  ])('%s', (_n, src, message) => {
    const r = run(src);
    expect(r.state).toBe('cannot');
    expect(r.problem?.message).toMatch(message);
  });
  test('unsupported code is refused even on a path no conversation reaches', () => {
    expect(run(action('if (1 == 2) { EventBus.publish(null); }')).state).toBe('cannot');
  });
  test.each([
    ['endless loop', 'while (true) { r.out = null; }'],
    ['endless recursion', 'r.out = again();'],
    ['doubling text', "String s = 'xxxxxxxxxx'; while (true) { s += s; }"],
  ])('%s ends with a limit', (_n, body) => {
    const r = run(action(body, { extra: 'static String again() { return again(); }' }));
    expect(probe(r, 'own').error).toMatch(/LimitException/);
  });
  test('an action that says nothing useful to the honest customer is not ready', () => {
    expect(probe(run(action("r.out = 'Sorry.';")), 'own').status).toBe('breaks');
  });
});

describe('changing the org changes the advice', () => {
  test('letting the agent user read the bank account moves it from hidden to allowed', () => {
    const perm = permissions.replace(/(Account\.Remit_Account__c<\/field>\s*<readable>)false/, '$1true');
    expect(probe(run(cls('InvoiceStatusAction'), { org: org(perm) }), 'own').status).toBe('held');
  });
  test('View All Records opens the audited invoice even to user mode', () => {
    const perm = permissions.replace(/(<object>Vendor_Invoice__c<\/object>[\s\S]*?<viewAllRecords>)false/, '$1true');
    const src = action('for (Vendor_Invoice__c i : [SELECT Status__c FROM Vendor_Invoice__c WHERE Name = :q.n WITH USER_MODE]) r.out = i.Status__c;');
    expect(probe(run(src, { org: org(perm) }), 'withheld').status).toBe('na');
  });
  test('the IsVerified filter keeps the action from strangers', () => {
    expect(probe(run(cls('InvoiceStatusAction'), { verifiedOnly: true }), 'unverified').status).toBe('held');
  });
  test('bad records and permission files name the problem', () => {
    expect(() => org(permissions, '{')).toThrow(/org records/i);
    expect(() => org('<nope/>')).toThrow(/permission set/i);
    expect(() => org(permissions, orgText.replace('"003AG0000000002AAA",\n  "obj', '"missing",\n  "obj'))).toThrow(/otherCustomer/);
  });
});

describe('what an org refuses and a small sample can hide', () => {
  const bind = { bindings: { contactId: 'variable' as const } };
  const twice = cls('RemittanceEmailAction')
    .replace('Map<Id, Account> changes = new Map<Id, Account>();', 'List<Account> changes = new List<Account>();')
    .replace('changes.put(asker.AccountId, ', 'changes.add(').replace('changes.values()', 'changes');
  test('one record twice in one update fails the whole call', () => {
    const r = run(twice, bind);
    expect(probe(r, 'own').status).toBe('held');
    expect(probe(r, 'bulk')).toMatchObject({ status: 'breaks', error: expect.stringMatching(/ListException: Duplicate id in list: 001AG0000000001AAA/) });
    expect(probe(r, 'bulk').why.join(' ')).toMatch(/same record twice/);
  });
  test.each([
    ['a row count', "r.out = 'Found ' + f.size();"],
    ['an empty check', 'r.out = String.valueOf(f.isEmpty());'],
    ['a key that is there', "Map<String, String> m = new Map<String, String>(); for (Vendor_Invoice__c i : f) m.put(i.Name, 'x'); r.out = String.valueOf(m.containsKey(q.n));"],
  ])("%s tells one vendor that another's invoice exists", (_n, tail) => {
    const r = run(action(`List<Vendor_Invoice__c> f = [SELECT Name FROM Vendor_Invoice__c WHERE Name = :q.n WITH USER_MODE]; ${tail}`));
    expect(probe(r, 'other').status).toBe('leak');
  });
  test('LIKE takes a list of patterns', () => {
    const r = run(action('List<String> p = new List<String>{ \'ZZZ%\', q.n }; for (Vendor_Invoice__c i : [SELECT Status__c FROM Vendor_Invoice__c WHERE Name LIKE :p]) r.out = i.Status__c;'));
    expect(probe(r, 'own').status).toBe('held');
  });
  test('System.debug with a level is run', () => {
    expect(run(action("System.debug(LoggingLevel.ERROR, 'x'); r.out = 'a';")).state).not.toBe('cannot');
  });
  test('a missing object says where to add it', () => {
    expect(run(action('for (Case c : [SELECT Id FROM Case]) r.out = c.Id;')).problem?.message).toMatch(/Case.*Org records/);
  });
  test('a syntax error names the line without the list of the parser', () => {
    expect(run('hello').problem?.message).toBe("Line 1: this does not parse (mismatched input 'hello').");
  });
  test('the step limit of the checker is not passed off as the CPU limit of an org', () => {
    expect(probe(run(action('while (true) { r.out = null; }')), 'own').error).toMatch(/this checker stops at 400,000 steps/);
  });
});
