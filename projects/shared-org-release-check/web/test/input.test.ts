import { describe, expect, it } from 'vitest';
import { analyze, runSave } from '../src/engine/analyze';
import { MAX_BYTES, newChangeSet, parseSaves, savesText } from '../src/engine/input';
import { candidateFixes } from '../src/engine/fixes';
import { sampleRelease } from '../src/engine/sample';

describe('the reader\'s own input', () => {
  it('places uploaded files by their suffix, with the object for a bare validation rule', () => {
    const set = newChangeSet(sampleRelease(), 'Assets', 'Case', [
      { path: 'Lock.validationRule-meta.xml', text: '<ValidationRule><active>true</active><errorConditionFormula>ISPICKVAL(Status, "Closed")</errorConditionFormula><errorMessage>no</errorMessage></ValidationRule>' },
    ]);
    expect(set.files[0].path).toBe('objects/Case/validationRules/Lock.validationRule-meta.xml');
    const r = sampleRelease();
    r.changeSets.push(set);
    expect(analyze(r, ['assets']).results.find((x) => x.saveId === 'nightly')!.blockers).toEqual(['Lock']);
  });

  it('refuses empty, oversized, nameless and too many', () => {
    const r = sampleRelease();
    expect(() => newChangeSet(r, ' ', 'Case', [{ path: 'a.cls', text: 'x' }])).toThrow(/team/i);
    expect(() => newChangeSet(r, 'A', 'Case', [])).toThrow(/file/i);
    expect(() => newChangeSet(r, 'A', 'Case', [{ path: 'a.cls', text: 'x'.repeat(MAX_BYTES + 1) }])).toThrow(/too large/i);
    for (let i = 0; i < 6; i++) r.changeSets.push(newChangeSet(r, 'Team', 'Case', [{ path: 'a.cls', text: 'class A {}' }]));
    expect(new Set(r.changeSets.map((c) => c.id)).size).toBe(10);
    expect(() => newChangeSet(r, 'A', 'Case', [{ path: 'a.cls', text: 'x' }])).toThrow(/10/);
  });

  it('round-trips the saves and says what is wrong with a bad edit', () => {
    const r = sampleRelease();
    expect(parseSaves(savesText(r.saves), r)).toEqual(r.saves);
    expect(() => parseSaves('{', r)).toThrow(/JSON/);
    expect(() => parseSaves('{"a":1}', r)).toThrow(/list/);
    expect(() => parseSaves('[{"id":"x"}]', r)).toThrow(/name/);
    expect(() => parseSaves(savesText([{ ...r.saves[0], owner: 'nobody' }]), r)).toThrow(/owner/);
  });

  it('survives odd files without throwing', () => {
    const r = sampleRelease();
    for (const path of ['x.trigger', 'x.flow-meta.xml', 'objects/Case/validationRules/x.validationRule-meta.xml', 'x.permissionset-meta.xml', 'x.bin']) {
      for (const text of ['', '\u0000\u0001', "'", '<a', 'trigger X on Case (before insert) { if (', '<Flow/>', '((((']) {
        r.changeSets[0].files = [{ path, text }];
        expect(() => analyze(r, ['safety'])).not.toThrow();
      }
    }
    r.changeSets[0].files = [{ path: 'objects/Case/validationRules/x.validationRule-meta.xml', text: `<ValidationRule><errorConditionFormula>${'('.repeat(20000)}</errorConditionFormula></ValidationRule>` }];
    expect(analyze(r, ['safety']).decision).not.toBe('go');
  });
});

describe('edges of the order of execution', () => {
  it('shows the stored values as old values in the second save', () => {
    const r = sampleRelease();
    r.changeSets[0].files.push({
      path: 'triggers/Keep.trigger',
      text: "trigger Keep on Case (before update) { for (Case c : Trigger.new) { if (c.Priority != Trigger.oldMap.get(c.Id).Priority) { c.addError('priority changed after save'); } } }",
    });
    expect(runSave(r, r.saves.find((s) => s.id === 'hazard-email')!, ['safety', 'helpdesk']).errors).toEqual(['priority changed after save']);
  });

  it('says so when production itself already fails', () => {
    const r = sampleRelease();
    r.production[1].text = r.production[1].text.replace('ISBLANK(Subject)', 'TRUE');
    const a = analyze(r, ['safety']);
    expect(a.recommended).toEqual([]);
    expect(a.leftOut[0].reason).toMatch(/production/i);
  });
});

describe('with the queue full', () => {
  it('answers in a moment', () => {
    const r = sampleRelease();
    while (r.changeSets.length < 10) r.changeSets.push(newChangeSet(r, 'Team', 'Case', [{ path: `triggers/T${r.changeSets.length}.trigger`, text: `trigger T${r.changeSets.length} on Case (before insert) { for (Case c : Trigger.new) { c.Subject = c.Subject; } }` }]));
    const ids = r.changeSets.map((c) => c.id);
    const start = performance.now();
    analyze(r, ids);
    candidateFixes(r, ids, 'feed');
    expect(performance.now() - start).toBeLessThan(4000);
  });
});

describe('what a fix shows', () => {
  it('previews the lines it adds', () => {
    const r = sampleRelease();
    const ids = r.changeSets.map((c) => c.id);
    expect(candidateFixes(r, ids, 'hazard-email')[0].preview).toContain('<operator>IsNull</operator>');
    expect(candidateFixes(r, ids, 'feed')[0].preview).toContain('NOT($Permission.Skip_Center_Required_On_High)');
  });

  it('treats spaces as blank in String.isBlank, as Apex does', () => {
    const r = sampleRelease();
    expect(runSave(r, { ...r.saves[0], values: { ...r.saves[0].values, Status: '   ' } }, []).record.Status).toBe('New');
  });
});
