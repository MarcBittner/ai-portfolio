import type { Ms } from './types.js';

/** "1:26 PM", or with seconds "1:26:04 PM". */
export function clock(t: Ms, seconds = false): string {
  const total = Math.floor(t / 1000);
  const h = Math.floor(total / 3600) % 24;
  const m = String(Math.floor(total / 60) % 60).padStart(2, '0');
  const s = seconds ? `:${String(total % 60).padStart(2, '0')}` : '';
  return `${h % 12 === 0 ? 12 : h % 12}:${m}${s} ${h < 12 ? 'AM' : 'PM'}`;
}

export const dollars = (n: number): string => `$${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',')}`;

export const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;
