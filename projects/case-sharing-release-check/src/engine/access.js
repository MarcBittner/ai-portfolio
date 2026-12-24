const isAbove = (org, upper, lower) => {
  for (let p = org.roles[lower]?.parent; p; p = org.roles[p]?.parent) if (p === upper) return true;
  return false;
};

const inTarget = (org, to, user) =>
  Boolean(user.role) &&
  !(to.internalOnly && user.type === 'external') &&
  (user.role === to.role || (to.subordinates && isAbove(org, to.role, user.role)));

const matches = (rule, record, owner, org) =>
  rule.type === 'owner'
    ? inTarget(org, rule.from, owner)
    : rule.criteria.every((c) => (String(record[c.field]) === c.value) === (c.operation === 'equals'));

function directReasons(org, user, record, owner) {
  const reasons = [];
  if (record.owner === user.id) reasons.push('Owns the case');
  for (const rule of org.rules) {
    if (matches(rule, record, owner, org) && inTarget(org, rule.to, user)) {
      reasons.push(`Sharing rule "${rule.label}" shares it with ${org.roles[rule.to.role].label}`);
    }
  }
  return reasons;
}

export function explain(org, data, userId, caseId) {
  const user = data.users.find((u) => u.id === userId);
  const record = data.cases.find((c) => c.id === caseId);
  if (!user || !record) return null;
  const owner = data.users.find((u) => u.id === record.owner);
  const sets = user.permissionSets.map((id) => org.permissionSets[id]).filter(Boolean);

  const bypass = [];
  for (const s of sets) {
    if (s.viewAllData) bypass.push(`Permission set "${s.label}" grants View All Data`);
    else if (s.viewAll || s.modifyAll) bypass.push(`Permission set "${s.label}" grants View All on Case`);
  }
  if (bypass.length) return { canRead: true, reasons: bypass };

  if (!sets.some((s) => s.read)) return { canRead: false, reasons: ['No permission set grants Read on Case'] };

  const reasons = directReasons(org, user, record, owner);
  const wide = org.sharing[user.type === 'external' ? 'external' : 'internal'];
  if (wide !== 'Private') reasons.push(`Org-wide default for ${user.type} users is ${wide}`);

  if (user.type === 'internal' && user.role) {
    for (const below of data.users) {
      if (below.type !== 'internal' || !below.role || !isAbove(org, user.role, below.role)) continue;
      if (directReasons(org, below, record, owner).length) {
        reasons.push(`Role hierarchy: sits above ${below.name} (${org.roles[below.role].label}), who has access`);
        break;
      }
    }
  }
  return reasons.length
    ? { canRead: true, reasons }
    : { canRead: false, reasons: ['Org-wide default is Private and no owner, rule or role path reaches this user'] };
}

export function matrix(org, data) {
  return data.users.map((u) => ({
    id: u.id,
    cells: data.cases.map((c) => explain(org, data, u.id, c.id).canRead)
  }));
}
