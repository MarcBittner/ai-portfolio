import { explain } from './access.js';

const GATE = { block: 'BLOCKED', review: 'NEEDS REVIEW' };

export function releaseCheck(before, after, data) {
  const gained = [];
  const lost = [];
  for (const user of data.users) {
    for (const record of data.cases) {
      const was = explain(before, data, user.id, record.id);
      const is = explain(after, data, user.id, record.id);
      const pair = {
        userId: user.id,
        user: user.name,
        external: user.type === 'external',
        caseId: record.id,
        subject: record.subject,
        pii: record.Contains_PII__c === 'true'
      };
      if (!was.canRead && is.canRead) gained.push({ ...pair, reasons: is.reasons });
      if (was.canRead && !is.canRead) lost.push({ ...pair, reasons: is.reasons });
    }
  }

  const list = (pairs) => pairs.map((p) => `${p.user} on ${p.caseId}`);
  const checks = [];
  const add = (control, title, level, found) =>
    checks.push({ control, title, status: found.length ? level : 'pass', found });

  add('AC-3', 'No portal user gains a case that holds personal data', 'block',
    list(gained.filter((p) => p.external && p.pii)));

  const bypass = [];
  for (const [id, set] of Object.entries(after.permissionSets)) {
    const old = before.permissionSets[id] || {};
    for (const [key, name] of [['viewAll', 'View All on Case'], ['modifyAll', 'Modify All on Case'], ['viewAllData', 'View All Data']]) {
      if (set[key] && !old[key]) bypass.push(`${set.label} adds ${name}, which skips sharing rules`);
    }
  }
  add('AC-6', 'No permission set newly bypasses record sharing', 'block', bypass);

  const apex = [];
  for (const [name, cls] of Object.entries(after.apex)) {
    const old = before.apex[name];
    const open = cls.readsCase && ['without', 'unstated'].includes(cls.sharing);
    if (open && (!old || old.source !== cls.source)) {
      apex.push(
        cls.sharing === 'without'
          ? `${name} reads Case "without sharing"`
          : `${name} reads Case with no sharing declaration`
      );
    }
  }
  add('AC-3', 'Changed Apex that reads Case keeps sharing enforced', 'block', apex);

  const rank = { Private: 0, Read: 1, ReadWrite: 2 };
  add('AC-6', 'Org-wide defaults are not loosened', 'block',
    ['internal', 'external']
      .filter((k) => rank[after.sharing[k]] > rank[before.sharing[k]])
      .map((k) => `${k} default goes from ${before.sharing[k]} to ${after.sharing[k]}`));

  add('AC-6', 'Staff who newly see personal data are confirmed by the data owner', 'review',
    list(gained.filter((p) => !p.external && p.pii)));
  add('CM-4', 'Nobody loses access they have today', 'review', list(lost));

  const worst = ['block', 'review'].find((level) => checks.some((c) => c.status === level));
  return { verdict: GATE[worst] || 'READY', checks, gained, lost };
}
