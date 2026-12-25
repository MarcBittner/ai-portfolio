import { usd } from '../money';
import type { Application } from '../types';

export const MAX_FEE = 5_000;
export type OpenInvoice = { id: string; label: string; openCents: number };
export type Candidate = { applications: Application[]; feeCents: number };

const isCents = (n: unknown): n is number => Number.isSafeInteger(n) && (n as number) >= 0;

/** The one test every match has to pass, whoever wrote it: person, rule or model. Empty means it is sound. */
export function problem(wireCents: number, open: OpenInvoice[], match: unknown): string {
  const m = match as Candidate | null;
  if (!m || !Array.isArray(m.applications) || !m.applications.length) return 'Match the wire to at least one invoice.';
  if (!isCents(m.feeCents) || m.feeCents > MAX_FEE) return `A bank fee must be between $0.00 and ${usd(MAX_FEE)}.`;
  const seen = new Set<string>();
  let total = 0;
  for (const a of m.applications) {
    const invoice = open.find((i) => i.id === a?.invoice);
    if (!invoice) return 'The match names an invoice that is not open.';
    if (seen.has(invoice.id)) return `${invoice.id} is in the match twice.`;
    seen.add(invoice.id);
    if (!isCents(a.cents) || a.cents === 0) return `The amount for ${invoice.id} is not valid.`;
    if (a.cents > invoice.openCents) return `${invoice.id} has only ${usd(invoice.openCents)} open.`;
    total += a.cents;
  }
  if (total - m.feeCents !== wireCents) {
    return `The invoices less the fee come to ${usd(total - m.feeCents)}, but the wire is ${usd(wireCents)}.`;
  }
  return '';
}

/** Every set of whole invoices the wire could pay, allowing for a bank fee within the limit. */
export function candidates(wireCents: number, open: OpenInvoice[]): Candidate[] {
  const found: Candidate[] = [];
  for (let mask = 1; mask < 1 << open.length; mask++) {
    const picked = open.filter((_, i) => mask & (1 << i));
    const feeCents = picked.reduce((t, i) => t + i.openCents, 0) - wireCents;
    if (feeCents >= 0 && feeCents <= MAX_FEE) {
      found.push({ applications: picked.map((i) => ({ invoice: i.id, cents: i.openCents })), feeCents });
    }
  }
  return found;
}
