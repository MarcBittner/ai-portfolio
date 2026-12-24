// Cases where a wrong "passes" would be worse than no answer. Worked out by hand.
import { describe, expect, it } from 'vitest';
import { analyze, runSave } from '../src/engine/analyze';
import { applyFix, candidateFixes } from '../src/engine/fixes';
import { newChangeSet, parseSaves } from '../src/engine/input';
import { decisionRecord } from '../src/engine/record';
import { sampleRelease } from '../src/engine/sample';
import type { Fields, Release, Save, SourceFile } from '../src/engine/types';

const ALL = ['safety', 'helpdesk', 'dataquality', 'reporting'];

const only = (...files: SourceFile[]): Release => {
  const r = sampleRelease();
  r.changeSets.push({ id: 'mine', team: 'Mine', mustShip: false, files });
  return r;
};
const save = (values: Fields, before: Fields | null = null): Save => ({
  id: 's', name: 's', owner: 'production', object: 'Case', user: { profile: 'P', permissions: [] }, before,
  values, expect: { result: 'saved' },
});
const flow = (name: string, start: string, rest: string, when = 'RecordAfterSave', on = 'Create'): SourceFile => ({
  path: `flows/${name}.flow-meta.xml`,
  text: `<Flow><status>Active</status><start><connector><targetReference>Go</targetReference></connector>${start}<object>Case</object><recordTriggerType>${on}</recordTriggerType><triggerType>${when}</triggerType></start>${rest}</Flow>`,
});
const update = (field: string, value: string, extra = '') =>
  `<recordUpdates><name>Go</name>${extra}<inputReference>$Record</inputReference><inputAssignments><field>${field}</field><value><stringValue>${value}</stringValue></value></inputAssignments></recordUpdates>`;
const equals = (field: string, value: string) =>
  `<filterLogic>and</filterLogic><filters><field>${field}</field><operator>EqualTo</operator><value><stringValue>${value}</stringValue></value></filters>`;
const trigger = (name: string, events: string, body: string): SourceFile => ({
  path: `triggers/${name}.trigger`, text: `trigger ${name} on Case (${events}) { for (Case c : Trigger.new) { ${body} } }`,
});

describe('flow settings that decide whether it writes', () => {
  it('honours the conditions on the update element', () => {
    const r = only(flow('F', '', update('Priority', 'Low', equals('Origin', 'Web'))));
    expect(runSave(r, save({ Subject: 'x', Origin: 'Phone' }), ['mine']).record.Priority).toBeUndefined();
    expect(runSave(r, save({ Subject: 'x', Origin: 'Web' }), ['mine']).record.Priority).toBe('Low');
  });

  it('runs once when it asks for a record that changed to meet the conditions', () => {
    const start = `<doesRequireRecordChangedToMeetCriteria>true</doesRequireRecordChangedToMeetCriteria>${equals('Status', 'Closed')}`;
    const r = only(flow('F', start, update('Priority', 'Low'), 'RecordBeforeSave', 'Update'));
    const before = { Subject: 'x', Status: 'Closed', Priority: 'High' };
    expect(runSave(r, save({ Subject: 'y' }, before), ['mine']).record.Priority).toBe('High');
    expect(runSave(r, save({ Status: 'Closed' }, { ...before, Status: 'New' }), ['mine']).record.Priority).toBe('Low');
  });

  it('does not commit an after-save assignment that no update element writes', () => {
    const assign = '<assignments><name>Go</name><assignmentItems><assignToReference>$Record.Priority</assignToReference><operator>Assign</operator><value><stringValue>Low</stringValue></value></assignmentItems></assignments>';
    const out = runSave(only(flow('F', '', assign)), save({ Subject: 'x', Priority: 'High' }), ['mine']);
    expect(out.record.Priority).toBe('High');
    expect(out.overwrites).toEqual([]);
  });
});

describe('the second save', () => {
  it('compares with what the first save stored, on an update too', () => {
    const r = only(
      flow('F', '', update('Priority', 'Low'), 'RecordAfterSave', 'Update'),
      trigger('T', 'before update', "if (Trigger.oldMap.get(c.Id).Status == 'New' && c.Priority == 'Low') { c.addError('old status'); }"),
    );
    // First save: Status New -> Working. In the second save the old Status is Working.
    expect(runSave(r, save({ Status: 'Working' }, { Subject: 'x', Status: 'New', Priority: 'High' }), ['mine']).status).toBe('saved');
  });

  it('runs the update flows that the first save did not', () => {
    const r = only(
      flow('A', '', update('Priority', 'Low')),
      flow('B', '', '<customErrors><name>Go</name><customErrorMessages><errorMessage>no</errorMessage></customErrorMessages></customErrors>', 'RecordAfterSave', 'Update'),
    );
    expect(runSave(r, save({ Subject: 'x' }), ['mine']).errors).toEqual(['no']);
  });

  it('will not pick an order for two update triggers that disagree', () => {
    const r = only(
      flow('F', '', update('Origin', 'Web')),
      trigger('One', 'before update', "c.Priority = 'Low';"),
      trigger('Two', 'before update', "c.Priority = 'High';"),
    );
    expect(runSave(r, save({ Subject: 'x' }), ['mine']).verdict).toBe('unknown');
  });

  it('keeps the order two flows state', () => {
    const at = (f: SourceFile, n: number) => ({ ...f, text: f.text.replace('<Flow>', `<Flow><triggerOrder>${n}</triggerOrder>`) });
    const r = only(
      at(flow('B', '', update('Priority', 'Low'), 'RecordBeforeSave'), 1),
      at(flow('A', '', update('Priority', 'High'), 'RecordBeforeSave'), 2),
      flow('C', '', update('Origin', 'Web'), 'RecordBeforeSave'),
    );
    const out = runSave(r, save({ Subject: 'x' }), ['mine']);
    expect([out.verdict, out.record.Priority]).toEqual(['pass', 'High']);
  });
});

describe('what counts as proved', () => {
  it('a refusal is not certain when unread Apex ran before it', () => {
    const r = only({ path: 'triggers/Fill.trigger', text: 'trigger Fill on Case (before insert) { Handler.fillCenter(Trigger.new); }' });
    const out = runSave(r, r.saves[0], ['safety', 'dataquality', 'mine']);
    expect([out.status, out.verdict]).toEqual(['blocked', 'unknown']);
  });

  it('a change that no save runs is not called ready', () => {
    const r = only({ path: 'triggers/Acc.trigger', text: "trigger Acc on Account (before insert) { for (Account a : Trigger.new) { a.Name = 'x'; } }" });
    const a = analyze(r, ['safety', 'mine']);
    expect(a.uncovered).toEqual([{ set: 'mine', name: 'Acc' }]);
    expect(a.decision).toBe('review');
    expect(decisionRecord(r, a, [])).toContain('No save runs Acc (Mine)');
    expect(analyze(r, ['safety']).uncovered).toEqual([]);
  });

  it('refuses an empty list of saves', () => {
    expect(() => parseSaves('[]', sampleRelease())).toThrow(/at least one/i);
  });
});

describe('files a real project folder holds', () => {
  const src = trigger('T', 'before insert', "c.Subject = 'x';");
  const meta = (status: string) => ({ path: 'triggers/T.trigger-meta.xml', text: `<ApexTrigger><apiVersion>62.0</apiVersion><status>${status}</status></ApexTrigger>` });

  it('reads the companion files and package.xml', () => {
    const r = only(src, meta('Active'), { path: 'package.xml', text: '<Package><version>62.0</version></Package>' });
    expect(analyze(r, ['mine']).findings.map((f) => f.standard)).toEqual(['one-trigger']);
  });

  it('does not run a trigger its companion file switches off', () => {
    expect(runSave(only(src, meta('Inactive')), save({ Subject: 'y' }), ['mine']).record.Subject).toBe('y');
  });

  it('places a bare field file under the object too', () => {
    expect(newChangeSet(sampleRelease(), 'A', 'Asset', [{ path: 'X__c.field-meta.xml', text: '' }]).files[0].path).toBe('objects/Asset/fields/X__c.field-meta.xml');
  });
});

describe('standards', () => {
  const found = (file: SourceFile) => analyze(only(file), ['mine']).findings.map((f) => f.standard);
  const query = (body: string) => ({ path: 'classes/Q.cls', text: `public with sharing class Q { void go(String name, String other) { ${body} } }` });

  it('asks for a fault path only after the save, where one can exist', () => {
    expect(found(flow('F', '', update('Priority', 'Low'), 'RecordBeforeSave'))).toEqual([]);
    expect(found(flow('F', '', update('Priority', 'Low')))).toEqual(['fault-path']);
  });

  it('is not fooled by one escaped value beside an unescaped one', () => {
    const escaped = "String safe = String.escapeSingleQuotes(name); String q = 'SELECT Id FROM Case WHERE Subject = \\'' + safe + '\\''; ";
    expect(found(query(`${escaped} Database.query(q);`))).toEqual([]);
    expect(found(query(`${escaped} q += ' AND Status = \\'' + other + '\\''; Database.query(q);`))).toEqual(['soql-injection']);
    expect(found(query("Database.query('SELECT Id FROM Case WHERE Subject = \\'' + String.escapeSingleQuotes(name) + '\\'');"))).toEqual([]);
  });
});

describe('the decision record', () => {
  it('names the edits the decision depends on, with who has to do what', () => {
    let r = sampleRelease();
    const fix = candidateFixes(r, ALL, 'feed')[0];
    r = applyFix(r, fix);
    const text = decisionRecord(r, analyze(r, ALL), [{ set: fix.set, title: fix.title, consequence: fix.consequence, preview: fix.preview, paths: fix.files.map((f) => f.path) }]);
    expect(text).toContain('Data Quality: Let the Integration profile skip');
    expect(text).toContain('customPermissions/Skip_Center_Required_On_High.customPermission-meta.xml');
    expect(text).toContain('Assign Skip_Center_Required_On_High');
    expect(decisionRecord(sampleRelease(), analyze(sampleRelease(), ALL), [])).toContain('- None. The change sets are as their teams sent them.');
  });
});

describe('parts it cannot run', () => {
  it.each([
    ['a flow with a loop', flow('F', '', '<loops><name>Go</name></loops>')],
    ['a flow that updates other records', flow('F', '', '<recordUpdates><name>Go</name><object>Account</object></recordUpdates>')],
    ['an unknown formula function', { path: 'objects/Case/validationRules/R.validationRule-meta.xml', text: '<ValidationRule><active>true</active><errorConditionFormula>REGEX(Subject, "x")</errorConditionFormula></ValidationRule>' }],
    ['a local variable in Apex', { path: 'triggers/T.trigger', text: 'trigger T on Case (before insert) { Integer i = 0; }' }],
  ])('%s is not a pass', (_, file) => {
    expect(runSave(only(file), save({ Subject: 'x' }), ['mine']).verdict).toBe('unknown');
  });
});
