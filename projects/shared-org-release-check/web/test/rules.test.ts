// Every expectation here was worked out by hand from the Salesforce order of execution
// before the engine existed.
import { describe, expect, it } from 'vitest';
import { analyze, runSave } from '../src/engine/analyze';
import { candidateFixes, applyFix } from '../src/engine/fixes';
import { decisionRecord } from '../src/engine/record';
import { sampleRelease } from '../src/engine/sample';
import type { Release, Save } from '../src/engine/types';

const ALL = ['safety', 'helpdesk', 'dataquality', 'reporting'];
const run = (release: Release, saveId: string, sets: string[]) =>
  runSave(release, release.saves.find((s) => s.id === saveId)!, sets);

describe('one save through the combined org', () => {
  const r = sampleRelease();

  it('production accepts the monitoring feed', () => {
    const out = run(r, 'feed', []);
    expect(out.verdict).toBe('pass');
    expect(out.record.Status).toBe('New');
  });

  it('each change set alone accepts the monitoring feed', () => {
    for (const id of ALL) expect(run(r, 'feed', [id]).verdict, id).toBe('pass');
  });

  it('a trigger in one set and a rule in another together refuse it', () => {
    const out = run(r, 'feed', ['safety', 'dataquality']);
    expect(out.verdict).toBe('fail');
    expect(out.status).toBe('blocked');
    expect(out.errors).toEqual(['Choose a center for every high priority case.']);
    const steps = out.trace.filter((t) => t.effects.length).map((t) => [t.component, t.set]);
    expect(steps.at(-1)).toEqual(['Center_Required_On_High', 'dataquality']);
    expect(steps).toContainEqual(['CaseSafetyEscalation', 'safety']);
  });

  it('an after-save flow overwrites the trigger without any error', () => {
    const out = run(r, 'hazard-email', ALL);
    expect(out.status).toBe('saved');
    expect(out.verdict).toBe('fail');
    expect(out.record.Priority).toBe('Medium');
    expect(out.overwrites).toEqual([
      { field: 'Priority', from: 'High', to: 'Medium', first: 'CaseSafetyEscalation', second: 'Case_Email_Service_Level' },
    ]);
  });

  it('a new rule refuses an old record on an unrelated edit', () => {
    const out = run(r, 'nightly', ['dataquality']);
    expect(out.status).toBe('blocked');
  });
});

describe('the release decision', () => {
  it('names the smallest set of changes that causes each failure', () => {
    const a = analyze(sampleRelease(), ALL);
    const cause = Object.fromEntries(a.results.filter((x) => x.verdict !== 'pass').map((x) => [x.saveId, x.cause]));
    expect(cause).toEqual({
      feed: ['safety', 'dataquality'],
      nightly: ['dataquality'],
      'hazard-email': ['safety', 'helpdesk'],
    });
    expect(a.decision).toBe('stop');
  });

  it('every team test passes when its change set is alone', () => {
    const r = sampleRelease();
    for (const s of r.saves.filter((x) => x.owner !== 'production')) {
      expect(run(r, s.id, [s.owner]).verdict, s.id).toBe('pass');
    }
  });

  it('flags org-wide access as blocking', () => {
    const a = analyze(sampleRelease(), ALL);
    expect(a.findings.filter((f) => f.severity === 'block').map((f) => f.standard)).toEqual(['org-wide-access']);
  });

  it('recommends the largest set that keeps every save working, must-ship first', () => {
    const r = sampleRelease();
    // safety+helpdesk collide, dataquality breaks the nightly sync, reporting is blocked.
    expect(analyze(r, ALL).recommended).toEqual(['safety']);
    r.changeSets.find((c) => c.id === 'helpdesk')!.mustShip = true;
    r.changeSets.find((c) => c.id === 'safety')!.mustShip = false;
    expect(analyze(r, ALL).recommended).toEqual(['helpdesk']);
  });

  it('follows the severity the reader gives a standard', () => {
    const r = sampleRelease();
    r.standards['org-wide-access'] = 'warn';
    expect(analyze(r, ALL).recommended).toEqual(['safety', 'reporting']);
  });
});

describe('recovery', () => {
  const offered = (r: Release, saveId: string) => candidateFixes(r, ALL, saveId);

  it('offers two rule edits for the nightly sync and says which also clears the feed', () => {
    const fixes = offered(sampleRelease(), 'nightly');
    expect(fixes.map((f) => [f.kind, f.repairs])).toEqual([
      ['skip-permission', ['feed', 'nightly']],
      ['new-or-changed', ['nightly']],
    ]);
  });

  it('applying the fixes makes the whole release safe to ship', () => {
    let r = sampleRelease();
    r = applyFix(r, offered(r, 'feed').find((f) => f.kind === 'skip-permission')!);
    r = applyFix(r, offered(r, 'hazard-email').find((f) => f.kind === 'only-when-blank')!);
    r = applyFix(r, candidateFixes(r, ALL, 'org-wide-access')[0]);
    const a = analyze(r, ALL);
    expect(a.results.map((x) => x.verdict)).toEqual(a.results.map(() => 'pass'));
    expect(a.decision).toBe('go');
    expect(a.recommended).toEqual(ALL);
    // The bypass is for the integration user only.
    expect(run(r, 'no-center', ALL).status).toBe('blocked');
  });
});

describe('what the tool cannot run', () => {
  const withFile = (path: string, text: string): Release => {
    const r = sampleRelease();
    r.changeSets.push({ id: 'mine', team: 'Mine', mustShip: false, files: [{ path, text }] });
    return r;
  };

  it('does not call a save good when Apex delegates to a class', () => {
    const r = withFile('triggers/T.trigger', 'trigger T on Case (before insert) { Handler.go(Trigger.new); }');
    const out = run(r, 'feed', ['mine']);
    expect(out.verdict).toBe('unknown');
    expect(out.reasons.join(' ')).toContain('Handler');
  });

  it('reports a file it cannot read and does not release it', () => {
    const a = analyze(withFile('flows/Bad.flow-meta.xml', '<Flow><start></Flow>'), ['mine']);
    expect(a.findings.map((f) => f.standard)).toContain('unreadable');
    expect(a.recommended).not.toContain('mine');
  });

  it('will not pick an order for two triggers that disagree', () => {
    const r = withFile(
      'triggers/Low.trigger',
      "trigger Low on Case (before insert) { for (Case c : Trigger.new) { c.Priority = 'Low'; } }",
    );
    const out = run(r, 'hazard-email', ['safety', 'mine']);
    expect(out.verdict).toBe('unknown');
    expect(out.reasons.join(' ')).toMatch(/order/i);
  });

  it('compares strings without case in Apex and with case in formulas', () => {
    const r = sampleRelease();
    const save: Save = { ...r.saves[0], values: { ...r.saves[0].values, Type: 'SAFETY' } };
    expect(runSave(r, save, ['safety']).record.Priority).toBe('High');
    const lower: Save = { ...r.saves[0], values: { ...r.saves[0].values, Priority: 'high' } };
    expect(runSave(r, lower, ['dataquality']).status).toBe('saved');
  });

  it('flags a query inside a loop and string-built SOQL', () => {
    const apex = `public without sharing class Export {
      public static void go(List<Case> cases, String name) {
        for (Case c : cases) { Account a = [SELECT Id FROM Account LIMIT 1]; }
        Database.query('SELECT Id FROM Case WHERE Subject = \\'' + name + '\\'');
      }
    }`;
    const a = analyze(withFile('classes/Export.cls', apex), ['mine']);
    expect(a.findings.map((f) => f.standard).sort()).toEqual(['query-in-loop', 'soql-injection', 'without-sharing']);
  });

  it('flags two change sets that ship different versions of one component', () => {
    const r = sampleRelease();
    const rule = r.changeSets[2].files[0];
    const other = rule.text.replace('every high priority case', 'urgent cases');
    r.changeSets[0].files.push({ path: rule.path, text: other });
    expect(analyze(r, ALL).findings.map((f) => f.standard)).toContain('same-component');
  });

  it('writes a release record that names what stays out and why', () => {
    const r = sampleRelease();
    const text = decisionRecord(r, analyze(r, ALL), []);
    expect(text).toContain('Do not deploy');
    expect(text).toContain('Center_Required_On_High');
  });
});
