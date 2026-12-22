export const TYPES = {
  promotion: { label: 'Promotion', item: 'Basic pay', column: 'base_cents', document: 'Promotion order' },
  housing: { label: 'Housing allowance change', item: 'Housing allowance', column: 'housing_cents', document: 'Lease or move order' },
  special: { label: 'Special duty pay', item: 'Special duty pay', column: 'special_cents', document: 'Duty assignment order' },
};

export function periodStart(today) {
  return `${today.slice(0, 7)}-01`;
}

// Pay convention: every month counts as 30 days, so the 31st is the 30th.
function dayNumber(date) {
  const [y, m, d] = date.split('-').map(Number);
  return y * 360 + (m - 1) * 30 + Math.min(d, 30) - 1;
}

export function impact({ oldCents, newCents, effective }, period) {
  const monthly = newCents - oldCents;
  const offset = dayNumber(period) - dayNumber(effective);
  const backDays = Math.max(offset, 0);
  const currentDays = offset >= 0 ? 30 : Math.max(30 + offset, 0);
  const backCents = Math.round((monthly * backDays) / 30);
  const currentCents = Math.round((monthly * currentDays) / 30);
  return { monthlyCents: monthly, backDays, backCents, currentDays, currentCents, dueCents: backCents + currentCents };
}
