import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { ApexParserFactory } from '@apexdevtools/apex-parser';
import { configure } from '../src/lib/pricing.js';
import { newLedger, submit, mapAndResend, reconcile } from '../src/lib/erp.js';
import { review } from '../src/lib/review.js';
import { samples } from '../src/samples/index.js';

const base = { account: 'dist', area: 24000, membrane: 'tpo60', attachment: 'adhered', insulation: 'iso2', warranty: 20, repDiscount: 5 };

test('prices a roof system with the discounts applied in order', () => {
  const quote = configure(base);
  assert.equal(quote.squares, 264);
  assert.equal(quote.net, quote.waterfall.at(-1).running);
  assert.deepEqual(quote.approvals.length, 1);
});

test('blocks a 30 year warranty on a thin membrane', () => {
  assert.match(configure({ ...base, warranty: 30 }).errors[0], /80 mil/);
  assert.equal(configure({ ...base, warranty: 30, membrane: 'tpo80' }).errors.length, 0);
});

test('a lost reply books once when the ERP matches on the order key', () => {
  const ledger = newLedger();
  submit(ledger, configure(base), { scenario: 'lostReply' });
  assert.equal(ledger.erp.length, 1);
  assert.deepEqual(reconcile(ledger).issues, []);
});

test('a lost reply ships twice without the match, and reconciliation says so', () => {
  const ledger = newLedger();
  submit(ledger, configure(base), { scenario: 'lostReply', matchOnKey: false });
  assert.match(reconcile(ledger).issues[0], /2 sales orders/);
});

test('an unknown part waits for a person, then books', () => {
  const ledger = newLedger();
  const order = submit(ledger, configure(base), { scenario: 'badPart' });
  assert.equal(order.status, 'Needs a person');
  assert.equal(mapAndResend(ledger, order.key).status, 'Booked');
});

test('the partner handler is sent back for the right reasons', () => {
  const result = review(samples().delivered);
  assert.equal(result.verdict, 'Send back to the partner');
  const rules = result.findings.map((f) => f.rule).sort();
  assert.deepEqual(rules, ['calloutInLoop', 'dmlInLoop', 'emptyCatch', 'hardId', 'queryInLoop', 'sharing']);
});

test('the reworked handler has no findings', () => {
  assert.deepEqual(review(samples().reworked).findings, []);
});

test('a query in a for-each header is not a query inside the loop', () => {
  const result = review('public with sharing class A { void f() { for (Account a : [SELECT Id FROM Account]) { } } }');
  assert.deepEqual(result.findings, []);
});

test('all shipped Apex parses', () => {
  for (const dir of ['classes', 'triggers']) {
    const path = new URL(`../force-app/main/default/${dir}/`, import.meta.url);
    for (const file of readdirSync(path).filter((f) => /\.(cls|trigger)$/.test(f))) {
      const parser = ApexParserFactory.createParser(readFileSync(new URL(file, path), 'utf8'));
      let errors = 0;
      parser.removeErrorListeners();
      parser.addErrorListener({ syntaxError: () => { errors += 1; }, reportAmbiguity() {}, reportAttemptingFullContext() {}, reportContextSensitivity() {} });
      if (file.endsWith('.trigger')) parser.triggerUnit();
      else parser.compilationUnit();
      assert.equal(errors, 0, file);
    }
  }
});
