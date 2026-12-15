export const STATES = ['draft', 'consented', 'submitted', 'accepted', 'resulted'] as const;

export const stateIndex = (status: string): number => STATES.indexOf(status as (typeof STATES)[number]);

export const money = (cents: number): string => `$${(cents / 100).toFixed(2)}`;

export const clock = (iso: string): string => iso.replace('T', ' ').slice(0, 16);

export const newKey = (): string => `key-${Math.random().toString(36).slice(2, 8)}`;

export const sigLine = (labCode: string): string =>
  `curl -X POST "$DEMO_URL/webhooks/lab" -H "x-lab-code: ${labCode}" -H "x-lab-signature: sha256=<hmac of the raw body>" -H "content-type: application/json" -d @result.json`;
