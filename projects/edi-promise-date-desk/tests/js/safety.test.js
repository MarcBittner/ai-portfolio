'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const edi = require('../../web/edi_checks.js');
const desk = require('../../web/desk_plan.js');

const served = JSON.parse(fs.readFileSync(process.env.SERVED));
const personal = JSON.parse(fs.readFileSync(process.env.PERSONAL));

test('no name, birth date or member number reaches the shown line or the two texts', () => {
  const results = {};
  for (const t of served) {
    results[t.key] = edi.checkFile(t.text, t.rules, { sampleNumbers: true });
  }
  let output = '';
  for (const row of desk.plan(served, results, {}).rows) {
    output += desk.clientNote(row) + desk.developerTicket(row) + desk.reason(row);
    for (const cause of row.causes) {
      output += edi.shownLine(results[row.key].file, cause.first).map((p) => p.text).join('*');
      output += cause.first.found + cause.first.expected;
    }
  }
  for (const value of personal) {
    assert.ok(!new RegExp(`\\b${value}\\b`).test(output), value);
  }
});

test('a member number and a birth date on the deciding line are covered', () => {
  const file = { element: '*', segments: [['NM1', 'IL', '1', '<script>alert(1)</script>', 'NOLA', '', '', '', 'MI', 'ZZ123'],
    ['DMG', 'D8', '19800230', 'F']] };
  const name = edi.shownLine(file, { at: 0, element: 9 });
  const born = edi.shownLine(file, { at: 1, element: 2 });
  const text = [...name, ...born].map((p) => p.text).join('*');
  assert.ok(!/script|NOLA|ZZ123|19800230/.test(text), text);
});

test('the page puts text from a file into the page as text only', () => {
  const page = fs.readFileSync(path.join(__dirname, '..', '..', 'web', 'page.js'), 'utf8');
  assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function/.test(page));
});
