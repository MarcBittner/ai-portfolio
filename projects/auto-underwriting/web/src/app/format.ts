import { ExceptionKind, Outcome, ReviewStatus, RuleDefinition } from './models';

const USD = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const WHEN = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' });
const DAY = new Intl.DateTimeFormat('en-US', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' });

const RATIO_METRICS = new Set(['DebtToIncome', 'PaymentToIncome', 'LoanToValue', 'IncomeVariance']);

export const money = (cents: number): string => USD.format(cents / 100);
export const percent = (ratio: number): string => `${Number((ratio * 100).toFixed(2))}%`;
export const apr = (bps: number): string => `${(bps / 100).toFixed(2)}%`;
export const when = (iso: string): string => WHEN.format(new Date(iso));
export const day = (iso: string): string => DAY.format(new Date(iso));

/** Parses typed dollars into integer cents without going through a fractional number; null when it is not an amount. */
export function parseDollars(text: string): number | null {
  const match = /^\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$/.exec(text.trim());
  if (!match) return null;
  const cents = Number(match[1].replaceAll(',', '') + (match[2] ?? '').padEnd(2, '0'));
  return Number.isSafeInteger(cents) ? cents : null;
}

export function centsToInput(cents: number): string {
  const digits = String(cents).padStart(3, '0');
  return `${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

export function metricValue(metric: string | undefined, value: number | null): string {
  if (value === null) return 'not available';
  if (metric && RATIO_METRICS.has(metric)) return percent(value);
  if (metric === 'LoanAmountCents') return money(value);
  return String(value);
}

export const ruleName = (name: string): string => name.replace(' (cents)', '');

/** "above 43%" or "below 640": the side of a bound that trips the rule. */
export function tripText(rule: RuleDefinition, bound: number | null): string {
  if (bound === null) return '—';
  return `${rule.direction === 'AtLeast' ? 'below' : 'above'} ${metricValue(rule.metric, bound)}`;
}

export const OUTCOME_LABEL: Record<Outcome, string> = {
  Approve: 'Approved',
  ApproveWithConditions: 'Approved with conditions',
  Decline: 'Declined',
  Refer: 'Referred to a person',
};
export const KIND_LABEL: Record<ExceptionKind, string> = {
  PullFailure: 'A data source did not answer',
  DataConflict: 'The data does not agree',
  PolicyReferral: 'Policy needs a judgement call',
  DeclineOverride: 'Request to override a decline',
};
export const STATUS_LABEL: Record<ReviewStatus, string> = {
  Open: 'Open',
  InfoRequested: 'Waiting for information',
  AwaitingSecondReview: 'Needs a second reviewer',
  Approved: 'Approved',
  Declined: 'Declined',
};
const SOURCE_LABEL: Record<string, string> = {
  'credit-bureau': 'Credit bureau',
  income: 'Income and employment',
  identity: 'Identity and fraud',
};
export const sourceLabel = (source: string): string => SOURCE_LABEL[source] ?? source;

export function duration(ms: number): string {
  const total = Math.floor(Math.abs(ms) / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  if (hours > 0) return `${hours} h ${minutes} min`;
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}
