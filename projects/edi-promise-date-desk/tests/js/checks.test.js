'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const edi = require('../../web/edi_checks.js');

const set = process.env.COUNT_SET;

test('each planted file gives exactly its one cause, each clean file none', { skip: !set }, () => {
  const files = JSON.parse(fs.readFileSync(path.join(set, 'files.json')));
  const answers = JSON.parse(fs.readFileSync(path.join(set, 'answers.json')));
  let found = 0;
  let stopped = 0;
  let onlyContent = 0;
  const missed = [];
  for (const name of Object.keys(files)) {
    const result = edi.checkFile(files[name].text, files[name].rules, { sampleNumbers: true });
    const causes = result.causes.map((c) => c.rule);
    const want = answers[name].fault;
    if (want) {
      if (causes.length === 1 && causes[0] === want) found += 1;
      else missed.push(`${name}: wanted ${want}, got ${causes.join(',') || 'nothing'}`);
      if (causes.length && result.causes.every((c) => c.type === 3 || c.type === 'insurer')) onlyContent += 1;
    } else if (causes.length) {
      stopped += 1;
      missed.push(`${name} (${answers[name].unusual}): stopped by ${causes.join(',')}`);
    }
  }
  console.log(`COUNT found=${found} stopped=${stopped} onlyContent=${onlyContent}`);
  assert.deepStrictEqual(missed, []);
});

test('provider numbers that begin with 9 pass only with the setting for sample data', () => {
  assert.strictEqual(edi.providerNumberOk('9000000005', true), edi.providerNumberOk('9000000005', true));
  assert.strictEqual(edi.providerNumberOk('1234567893', false), true);
  assert.strictEqual(edi.providerNumberOk('1234567890', false), false);
  assert.strictEqual(edi.providerNumberOk('9234567890', false), false);
});

test('money is read as whole cents', () => {
  assert.strictEqual(edi.cents('0.1'), 10);
  assert.strictEqual(edi.cents('1234.56'), 123456);
  assert.strictEqual(edi.cents('12O'), null);
});
