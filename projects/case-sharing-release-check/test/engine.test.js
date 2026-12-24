import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { loadWorkspace } from '../src/engine/org.js';
import { apexSharing, MetadataError } from '../src/engine/metadata.js';

const ws = loadWorkspace(fileURLToPath(new URL('../org', import.meta.url)));
const summary = ws.summary();
const change = (id) => summary.changes.find((c) => c.id === id);
const failed = (result) => result.checks.filter((c) => c.status !== 'pass').map((c) => c.title);

test('a manager sees a report owned case through the role hierarchy', () => {
  const answer = ws.access('mlee', '00001041');
  assert.equal(answer.canRead, true);
  assert.match(answer.reasons[0], /Role hierarchy/);
});

test('a peer branch does not see a private case', () => {
  assert.equal(ws.access('areyes', '00001041').canRead, false);
});

test('a portal user sees only the case they own today', () => {
  const seen = summary.cases.filter((c) => ws.access('twells', c.id).canRead).map((c) => c.id);
  assert.deepEqual(seen, ['00001046']);
});

test('sharing escalations with liaisons is blocked for the personal data case', () => {
  const result = ws.check('WI-219');
  assert.equal(result.verdict, 'BLOCKED');
  assert.deepEqual(result.gained.map((p) => p.caseId).sort(), ['00001043', '00001044']);
  assert.ok(result.checks[0].found.includes('Terry Wells on 00001044'));
  assert.match(result.evidence, /Result: BLOCKED/);
});

test('the narrower rule passes', () => {
  const result = ws.check('WI-219', change('WI-219').fixed);
  assert.equal(result.verdict, 'READY');
  assert.deepEqual(result.gained.map((p) => p.caseId), ['00001043']);
});

test('view all and without sharing are both caught', () => {
  const result = ws.check('WI-224');
  assert.equal(result.verdict, 'BLOCKED');
  assert.ok(failed(result).includes('No permission set newly bypasses record sharing'));
  assert.ok(failed(result).includes('Changed Apex that reads Case keeps sharing enforced'));
});

test('new intake without personal data is ready', () => {
  const result = ws.check('WI-212');
  assert.equal(result.verdict, 'READY');
  assert.ok(result.gained.every((p) => !p.pii));
});

test('staff gaining personal data needs review', () => {
  const [file] = change('WI-212').files;
  const result = ws.check('WI-212', { [file.path]: file.text.replace('<value>false</value>', '<value>true</value>') });
  assert.equal(result.verdict, 'NEEDS REVIEW');
});

test('an operation the check does not model is refused, not ignored', () => {
  const rules = change('WI-219').files[0];
  const unsupported = rules.text.replace(/equals/g, 'contains');
  assert.throws(() => ws.check('WI-219', { [rules.path]: unsupported }), MetadataError);
});

test('guest sharing rules are refused and an edited open class is flagged', () => {
  const [rules] = change('WI-219').files;
  const guest = rules.text.replace('</SharingRules>', '<sharingGuestRules><fullName>g</fullName></sharingGuestRules></SharingRules>');
  assert.throws(() => ws.check('WI-219', { [rules.path]: guest }), MetadataError);
  const apex = change('WI-224').files.find((f) => f.path.endsWith('.cls'));
  const result = ws.check('WI-224', { [apex.path]: apex.text.replace('without sharing', '') });
  assert.ok(result.checks.some((c) => c.found.includes('CaseExportService reads Case with no sharing declaration')));
});

test('broken XML and files outside the change are refused', () => {
  const [file] = change('WI-219').files;
  assert.throws(() => ws.check('WI-219', { [file.path]: '<SharingRules>' }), MetadataError);
  assert.throws(() => ws.check('WI-219', { 'roles/Adjudicator.role-meta.xml': '<Role/>' }), MetadataError);
});

test('sharing keywords in comments do not count', () => {
  assert.equal(apexSharing('// with sharing\npublic class A { List<Case> x = [SELECT Id FROM Case]; }').sharing, 'unstated');
});
