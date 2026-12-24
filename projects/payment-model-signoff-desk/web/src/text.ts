import type { ChangeImpactQuery, PlanPartsFragment, Status } from './generated';

export type Plan = PlanPartsFragment;
export type Section = Plan['sections'][number];
export type Answer = Section['answers'][number];
export type Impact = Extract<ChangeImpactQuery['changeImpact'], { __typename: 'ChangeImpact' }>;

export const statusText: Record<Status, string> = {
  HOLDS: 'Sign-off holds',
  CONFIRM: 'Confirm again',
  FIX: 'Fix first',
  OPEN: 'Not signed yet',
};

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export function standing(plan: Plan): string {
  const last = plan.packages[0];
  if (plan.ready) {
    const same = last && last.answers.every((a) => a.nowInPlan === null);
    return same
      ? `Sent to clearance as package ${last.number}. Nothing has changed since.`
      : 'Ready for clearance: all 6 sign-offs hold.';
  }
  const count = (s: Status) => plan.sections.filter((x) => x.status === s).length;
  const parts = [
    count('FIX') && `${plural(count('FIX'), 'section')} to fix`,
    count('CONFIRM') && `${plural(count('CONFIRM'), 'sign-off')} to confirm again`,
    count('OPEN') && `${plural(count('OPEN'), 'section')} not signed yet`,
  ].filter(Boolean);
  return `Not ready for clearance: ${parts.join(', ')}.`;
}

/** The headline over a preview: what breaks, whose sign-off falls, or that nothing does. */
export function impactHeadline(i: Impact): string {
  if (i.unchanged) return `${i.label} is already ${i.was}. Nothing would change.`;
  const broken = i.sections.reduce((n, s) => n + s.broken.length, 0);
  const lost = i.sections.filter((s) => s.before === 'HOLDS' && s.after !== 'HOLDS').length;
  const kept = i.sections.filter((s) => s.before !== 'HOLDS' && s.after === 'HOLDS').length;
  const from = `${i.label}: ${i.was} to ${i.now}`;
  if (!broken && !lost && !kept) return `${from}. No check breaks and every sign-off stays as it is.`;
  const said = [
    broken ? `breaks ${plural(broken, 'check')}` : 'breaks no check',
    lost ? `withdraws ${plural(lost, 'sign-off')}` : '',
    kept ? `brings back ${plural(kept, 'sign-off')}` : '',
  ].filter(Boolean);
  return `${from}. This ${said.join(' and ')}.`;
}

type Seen = { id: string; revision: number };

/** Revisions only grow, so a smaller one under the same number is a new plan after a restart. */
export const startedOver = (last: Seen | null, now: Seen) => last?.id === now.id && now.revision < last.revision;

/** Three months before a stored date: the request the form opens with. */
export function threeMonthsEarlier(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return iso;
  const months = Number(m[1]) * 12 + Number(m[2]) - 1 - 3;
  const y = Math.floor(months / 12);
  const last = new Date(Date.UTC(y, (months % 12) + 1, 0)).getUTCDate();
  return `${y}-${String((months % 12) + 1).padStart(2, '0')}-${String(Math.min(Number(m[3]), last)).padStart(2, '0')}`;
}

/** A value a colleague could plausibly have saved instead, for the clash rehearsal. */
export function colleagueValue(a: Answer, mine: string): string {
  if (a.kind === 'DATE') {
    const base = new Date(`${a.value || '2028-01-01'}T00:00:00Z`);
    for (const days of [7, 14]) {
      const v = new Date(base.getTime() + days * 86400000).toISOString().slice(0, 10);
      if (v !== mine) return v;
    }
  }
  if (a.kind === 'CHOICE') return a.options.find((o) => o.value !== mine && o.value !== a.value)?.value ?? a.options.find((o) => o.value !== mine)!.value;
  const n = Math.floor(Number(a.value || '1')) - 1;
  return [n, n - 1, n + 2, n + 3].filter((x) => x > 0).map(String).find((v) => Number(v) !== Number(mine.replace(/[$,]/g, '')))!;
}

export const at = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
