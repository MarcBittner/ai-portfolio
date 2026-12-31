import { Fault } from './store.ts';
import { FIELDS } from './types.ts';
import type { Plan, Settings } from './types.ts';

const word = (field: string, v: unknown, max = 40): string => {
  if (typeof v !== 'string' || !v.trim() || v.length > max || /[<>\n,]/.test(v)) throw new Fault(field, `needs 1 to ${max} characters, no commas or angle brackets`);
  return v.trim();
};
const whole = (field: string, v: unknown, min: number, max: number): number => {
  const n = typeof v === 'string' && v.trim() ? Number(v) : v;
  if (typeof n !== 'number' || !Number.isInteger(n) || n < min || n > max) throw new Fault(field, `needs a whole number from ${min} to ${max}`);
  return n;
};

export function readSettings(raw: unknown): Settings {
  const r = (raw ?? {}) as Record<string, any>;
  const open = whole('open', r.open, 0, 23);
  const close = whole('close', r.close, 1, 24);
  if (close <= open) throw new Fault('close', 'must be later than the opening hour');
  if (r.tone !== 'friendly' && r.tone !== 'formal') throw new Fault('tone', 'is friendly or formal');
  if (!Array.isArray(r.plans) || !r.plans.length || r.plans.length > 6) throw new Fault('plans', 'needs 1 to 6 plans, written CODE Name fee');
  const plans: Plan[] = r.plans.map((p: any) => ({ code: word('plans', p?.code, 8).toUpperCase(), label: word('plans', p?.label, 30), fee: whole('plans', p?.fee, 1, 999) }));
  return {
    business: word('business', r.business), person: word('person', r.person, 20), booking: word('booking', r.booking, 20), tone: r.tone,
    open, close, sunday: r.sunday === true,
    refundLimit: whole('refundLimit', r.refundLimit, 0, 999), freezeMax: whole('freezeMax', r.freezeMax, 0, 24),
    columns: Object.fromEntries(FIELDS.map((f) => [f, word(`columns.${f}`, r.columns?.[f], 30)])) as Settings['columns'],
    plans,
  };
}
