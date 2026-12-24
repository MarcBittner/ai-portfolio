import { check } from './analyze';
import { fieldsRead } from './formula';
import { assemble, type Component } from './org';
import type { Release, Save, SourceFile } from './types';
import { escapeXml } from './xml';

export interface Fix {
  kind: 'skip-permission' | 'new-or-changed' | 'only-when-blank' | 'narrow-access';
  title: string;
  consequence: string;
  set: string;
  files: SourceFile[];
  /** The lines the edit adds or changes. */
  preview: string;
  grant?: { permission: string; profile: string };
  /** Saves and findings that fail now and pass with this fix. */
  repairs: string[];
  stillFails: string[];
}

type Draft = Omit<Fix, 'repairs' | 'stillFails'>;

export function applyFix(release: Release, fix: Draft): Release {
  const next: Release = structuredClone(release);
  const files = next.changeSets.find((c) => c.id === fix.set)?.files ?? next.production;
  for (const file of fix.files) {
    const at = files.findIndex((f) => f.path === file.path);
    if (at >= 0) files[at] = { ...file };
    else files.push({ ...file });
  }
  if (fix.grant) {
    for (const save of next.saves) {
      if (save.user.profile === fix.grant.profile && !save.user.permissions.includes(fix.grant.permission)) {
        save.user.permissions.push(fix.grant.permission);
      }
    }
  }
  return next;
}

const failing = (a: ReturnType<typeof check>) => [
  ...a.outcomes.filter((r) => r.verdict !== 'pass').map((r) => r.saveId),
  ...a.findings.filter((f) => f.severity === 'block').map((f) => f.standard),
];

function guardFormula(rule: Component, wrapper: string): SourceFile {
  const text = rule.text.replace(
    /<errorConditionFormula>[\s\S]*?<\/errorConditionFormula>/,
    () => `<errorConditionFormula>${escapeXml(wrapper.replace('$ORIGINAL', () => rule.rule!.formula))}</errorConditionFormula>`,
  );
  return { path: rule.path, text };
}

const guarded = (rule: Component, wrapper: string) => wrapper.replace('$ORIGINAL', () => rule.rule!.formula);

function ruleDrafts(rule: Component, save: Save): Draft[] {
  if (!rule.rule?.tree || rule.set === 'production') return [];
  const permission = `Skip_${rule.name}`.slice(0, 40);
  const drafts: Draft[] = [{
    kind: 'skip-permission',
    title: `Let the ${save.user.profile} profile skip ${rule.name} with a custom permission`,
    consequence: `Records saved by ${save.user.profile} users can then break this rule. Assign ${permission} through a permission set, to those users only.`,
    set: rule.set,
    preview: guarded(rule, `AND(NOT($Permission.${permission}), $ORIGINAL)`),
    files: [
      guardFormula(rule, `AND(NOT($Permission.${permission}), $ORIGINAL)`),
      {
        path: `customPermissions/${permission}.customPermission-meta.xml`,
        text: `<?xml version="1.0" encoding="UTF-8"?>\n<CustomPermission xmlns="http://soap.sforce.com/2006/04/metadata">\n    <label>${escapeXml(permission)}</label>\n</CustomPermission>\n`,
      },
    ],
    grant: { permission, profile: save.user.profile },
  }];
  const fields = [...fieldsRead(rule.rule.tree)];
  if (fields.length && !/ISNEW|ISCHANGED/i.test(rule.rule.formula)) {
    const wrapper = `AND(OR(ISNEW(), ${fields.map((f) => `ISCHANGED(${f})`).join(', ')}), $ORIGINAL)`;
    drafts.push({
      kind: 'new-or-changed',
      title: `Check ${rule.name} only on new records or when ${fields.join(' or ')} changes`,
      consequence: 'Old records that already break the rule can still be edited, and stay as they are until someone cleans them up.',
      set: rule.set,
      preview: guarded(rule, wrapper),
      files: [guardFormula(rule, wrapper)],
    });
  }
  return drafts;
}

function flowDraft(flow: Component, field: string): Draft | null {
  if (flow.kind !== 'flow' || flow.set === 'production' || flow.flow?.start.filterLogic === 'or') return null;
  const filter = `<filters>\n            <field>${escapeXml(field)}</field>\n            <operator>IsNull</operator>\n            <value>\n                <booleanValue>true</booleanValue>\n            </value>\n        </filters>\n        `;
  const logic = flow.flow?.start.filterLogic ? '' : '<filterLogic>and</filterLogic>\n        ';
  const text = flow.text.replace(/<start>[\s\S]*?<\/start>/, (start) => start.replace('<object>', () => `${logic}${filter}<object>`));
  if (text === flow.text) return null;
  return {
    kind: 'only-when-blank',
    title: `Run ${flow.name} only when ${field} is still empty`,
    consequence: `A ${field} that someone or something else has set is kept, so the flow is a default and no longer a rule. If ${field} has a default value in your org, it is never empty and this flow would not run.`,
    set: flow.set,
    preview: filter.trim().replace(/^ {8}/gm, ''),
    files: [{ path: flow.path, text }],
  };
}

function narrowDraft(c: Component): Draft {
  const text = c.text
    .replace(/<(viewAllRecords|modifyAllRecords)>true</g, '<$1>false<')
    .replace(/<userPermissions>[\s\S]*?<\/userPermissions>\s*/g, (block) => (/<name>(ViewAllData|ModifyAllData)</.test(block) ? '' : block));
  return {
    kind: 'narrow-access',
    title: `Remove the org-wide access from ${c.name}`,
    consequence: 'Holders see only what sharing gives them. A report over every record then needs a sharing rule.',
    set: c.set,
    preview: 'viewAllRecords and modifyAllRecords set to false, ViewAllData and ModifyAllData removed',
    files: [{ path: c.path, text }],
  };
}

/** Edits worth trying for one failing save or finding. Only those that repair it and break nothing are returned. */
export function candidateFixes(release: Release, selected: string[], target: string): Fix[] {
  const now = check(release, selected);
  const org = assemble(release, selected);
  const drafts: Draft[] = [];
  const result = now.outcomes.find((r) => r.saveId === target);
  if (result && result.verdict !== 'pass') {
    const save = release.saves.find((s) => s.id === target)!;
    for (const name of new Set(result.blockers)) {
      const rule = org.find((c) => c.kind === 'rule' && c.name === name);
      if (rule) drafts.push(...ruleDrafts(rule, save));
    }
    for (const mismatch of result.mismatches) {
      const writers = result.overwrites.filter((o) => o.field.toLowerCase() === mismatch.field.toLowerCase()).map((o) => o.second);
      for (const name of new Set(writers)) {
        const flow = org.find((c) => c.kind === 'flow' && c.name === name);
        const draft = flow && flowDraft(flow, mismatch.field);
        if (draft) drafts.push(draft);
      }
    }
  }
  for (const finding of now.findings) {
    if (finding.standard !== 'org-wide-access' || (target !== finding.standard && target !== finding.id)) continue;
    const c = org.find((o) => o.path === finding.path);
    if (c) drafts.push(narrowDraft(c));
  }

  const broken = failing(now);
  return drafts
    .map((draft) => {
      const after = failing(check(applyFix(release, draft), selected));
      return {
        ...draft,
        repairs: broken.filter((id) => !after.includes(id)),
        stillFails: after,
        fresh: after.filter((id) => !broken.includes(id)),
      };
    })
    .filter((f) => (f.repairs.includes(target) || (target.includes(':') && f.repairs.length > 0)) && !f.fresh.length)
    .map(({ fresh: _, ...fix }) => fix)
    .sort((a, b) => b.repairs.length - a.repairs.length);
}
