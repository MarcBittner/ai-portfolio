import { DUES, daysUntil, type Member, type Rules } from './domain.js';

export interface Standing { status: string; notice: string; price: number }

export function standing(m: Member, rules: Rules): Standing {
  if (!m.expires) return { status: m.lead ? 'lead' : 'unknown', notice: 'none', price: DUES };
  const d = daysUntil(m.expires);
  const price = Math.round(DUES * (100 - (m.credential ? rules.credentialDiscountPct : 0))) / 100;
  if (d < 0) {
    return -d <= rules.graceDays
      ? { status: 'in grace', notice: 'grace notice', price }
      : { status: 'lapsed', notice: 'none', price };
  }
  const due = rules.reminderDays.filter((r) => d <= r).sort((a, b) => a - b)[0];
  return { status: 'active', notice: due === undefined ? 'none' : `${due}-day renewal notice`, price };
}

export interface Change { member: string; field: keyof Standing; before: string; after: string }

export function impact(members: Member[], before: Rules, after: Rules): Change[] {
  const out: Change[] = [];
  for (const m of members) {
    const a = standing(m, before);
    const b = standing(m, after);
    for (const field of ['status', 'notice', 'price'] as const) {
      if (a[field] !== b[field]) out.push({ member: m.id, field, before: String(a[field]), after: String(b[field]) });
    }
  }
  return out;
}
