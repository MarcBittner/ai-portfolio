/** The one sentence on top, from the 12 verdicts. */
import type { Verdict } from './check.js';
import { LIMITS } from './apex.js';

export interface FirmResult { name: string; waiting: number; verdict: Verdict }

export const count = (n: number) => n.toLocaleString('en-US');
export const dollars = (cents: number) => `$${(cents / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const firms = (n: number) => (n === 1 ? '1 firm' : `${n} firms`);

export function summary(all: FirmResult[]): { code: 0 | 1 | 2; text: string } {
  const unknown = all.find((f) => f.verdict.status === 'unknown');
  if (unknown) return { code: 2, text: `Cannot be checked. ${unknown.verdict.reason}` };
  const stopped = all.filter((f) => f.verdict.status === 'stopped');
  const wrong = all.filter((f) => f.verdict.status === 'wrong');
  const fine = all.length - stopped.length - wrong.length;
  if (!stopped.length && !wrong.length) return { code: 0, text: `Ship. All ${all.length} firms finished and every invoice agrees to the cent.` };
  const matters = wrong.reduce((sum, f) => sum + f.verdict.wrong.length, 0);
  const cents = wrong.reduce((sum, f) => sum + f.verdict.cents, 0);
  const money = wrong.length ? `the invoices of ${count(matters)} ${matters === 1 ? 'matter' : 'matters'} at ${firms(wrong.length)} are wrong, off by ${dollars(cents)} in all` : '';
  if (!stopped.length) return { code: 1, text: `Do not ship: ${money}.` };
  const worst = stopped[stopped.length - 1];
  const why = /query rows/.test(worst.verdict.stop!.error)
    ? `the platform lets one run read ${count(LIMITS.rows)} records, and ${worst.name} has ${count(worst.waiting)} time entries to bill`
    : `at ${worst.name} the platform says "${worst.verdict.stop!.error}"`;
  return { code: 1, text: `Do not ship. ${fine} ${fine === 1 ? 'firm is' : 'firms are'} fine. ${stopped.length} ${stopped.length === 1 ? 'is' : 'are'} stopped: ${why}.${money ? ` Also, ${money}.` : ''}` };
}
