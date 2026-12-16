export const STATES = ['draft', 'consented', 'submitted', 'accepted', 'resulted'] as const;

export const stateIndex = (status: string): number => STATES.indexOf(status as (typeof STATES)[number]);

export const money = (cents: number): string => `$${(cents / 100).toFixed(2)}`;

export const clock = (iso: string): string => iso.replace('T', ' ').slice(0, 16);

export const newKey = (): string => `key-${Math.random().toString(36).slice(2, 8)}`;

export const sigLine = (labCode: string): string =>
  `curl -X POST "$DEMO_URL/webhooks/lab" -H "x-lab-code: ${labCode}" -H "x-lab-signature: sha256=<hmac of the raw body>" -H "content-type: application/json" -d @result.json`;

export const pageCount = (total: number, size: number): number => Math.max(1, Math.ceil(total / size));

export const clampPage = (page: number, total: number, size: number): number => Math.min(Math.max(0, page), pageCount(total, size) - 1);

export const pageOf = <T,>(items: T[], page: number, size: number): T[] => {
  const p = clampPage(page, items.length, size);
  return items.slice(p * size, (p + 1) * size);
};

export const rangeLabel = (page: number, total: number, size: number): string => {
  if (total === 0) return '0 of 0';
  const p = clampPage(page, total, size);
  return `${p * size + 1}-${Math.min(total, (p + 1) * size)} of ${total}`;
};

export const consentNeededFirst = <T extends { consentedAt: string | null }>(xs: T[]): T[] => [
  ...xs.filter((x) => !x.consentedAt),
  ...xs.filter((x) => x.consentedAt),
];

export const armNote = (n: number): string => `The lab API will time out on its next ${n} call${n > 1 ? 's' : ''}. Now place an order.`;
