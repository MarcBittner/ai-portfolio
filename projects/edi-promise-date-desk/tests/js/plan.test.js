'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const edi = require('../../web/edi_checks.js');
const desk = require('../../web/desk_plan.js');

const data = path.join(__dirname, '..', '..', 'data');
const tickets = JSON.parse(fs.readFileSync(path.join(data, 'tickets.json')));
const results = {};
for (const t of tickets) {
  results[t.key] = edi.checkFile(fs.readFileSync(path.join(data, 'files', t.file), 'utf8'), t.rules, { sampleNumbers: true });
}
const plan = (owners) => desk.plan(tickets, results, owners || {});
const row = (p, key) => p.rows.find((r) => r.key === key);

test('the file adds its hours to the hours the ticket claims', () => {
  const alder = row(plan(), 'alder');
  assert.strictEqual(alder.claimedHours, 6);
  assert.strictEqual(alder.repairHours, 5);
  assert.strictEqual(alder.hours, 11);
});

test('Monday: two dates do not hold, the rescuable one on top', () => {
  const p = plan();
  assert.deepStrictEqual(p.rows.filter((r) => r.state !== 'holds').map((r) => r.key), ['alder', 'fir']);
  assert.strictEqual(desk.headline(p), 'Five of seven dates hold. Two do not: call Alder Creek Hospital today.');
});

test('one developer rescues the client and breaks a bigger one', () => {
  const after = plan({ alder: 'Ben' });
  assert.strictEqual(desk.moved(plan(), after), 'Alder Creek Hospital now holds. Birch Valley Medical Center slips by two days.');
  assert.strictEqual(after.rows[0].key, 'birch');
});

test('a developer new to the kind of file needs half as long again and harms nobody', () => {
  const after = plan({ alder: 'Chi' });
  assert.strictEqual(row(after, 'alder').hours, 16.5);
  assert.strictEqual(row(after, 'alder').state, 'holds');
  assert.strictEqual(desk.moved(plan(), after), 'Alder Creek Hospital now holds.');
});

test('a developer who is away from Wednesday finishes after the holiday', () => {
  const after = plan({ alder: 'Dee' });
  assert.strictEqual(row(after, 'alder').keep, '2027-01-19');
});

test('nobody can speed up a file the sender has to send again', () => {
  for (const person of desk.PEOPLE.map((p) => p.name)) {
    const fir = row(plan({ fir: person }), 'fir');
    assert.strictEqual(fir.keep, '2027-01-15', person);
    assert.strictEqual(fir.nobody, true);
  }
});

test('a cause the table does not know gets no hours and no date', () => {
  const odd = tickets.map((t) => t.key === 'cedar' ? { ...t, rules: [{ kind: 'INS-SOMETHING-NEW', value: 1 }] } : t);
  const found = { ...results, cedar: edi.checkFile(fs.readFileSync(path.join(data, 'files', 'cedar.edi'), 'utf8'),
    odd.find((t) => t.key === 'cedar').rules, { sampleNumbers: true }) };
  const cedar = row(desk.plan(odd, found, {}), 'cedar');
  assert.strictEqual(cedar.state, 'estimate');
  assert.strictEqual(cedar.keep, null);
});

test('the two texts name no other client and no developer in the client note', () => {
  const p = plan();
  for (const r of p.rows) {
    const note = desk.clientNote(r);
    const others = tickets.filter((t) => t.key !== r.key).map((t) => t.client);
    for (const word of [...others, ...desk.PEOPLE.map((x) => x.name)]) {
      assert.ok(!new RegExp(`\\b${word}\\b`).test(note), `${r.key}: ${word}`);
    }
    assert.ok(!/undefined|null|NaN/.test(note + desk.developerTicket(r)));
  }
  assert.ok(desk.developerTicket(row(p, 'alder')).includes('14 claims'));
});
