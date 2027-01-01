import { Unreadable } from '../match/types.js';

export function realDay(y: string, m: string, d: string, what: string): string {
  const iso = `${y}-${m}-${d}`;
  const t = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(t.getTime()) || t.toISOString().slice(0, 10) !== iso) throw new Unreadable(`${what} ${iso} is not a real date`);
  return iso;
}

export function need(value: unknown, what: string): string {
  if (typeof value !== 'string' || value.trim() === '') throw new Unreadable(`${what} is missing`);
  return value.trim();
}
