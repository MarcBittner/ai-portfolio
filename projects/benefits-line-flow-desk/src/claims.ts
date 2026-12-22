// Invented claimants. In production this is the agency's claims system behind an API.
export type ClaimStatus = 'paid' | 'scheduled' | 'on_hold';
export type SystemState = 'up' | 'slow' | 'down';

export interface Claim {
  phone: string;
  name: string;
  claimId: string;
  status: ClaimStatus;
  amount: number;
  date: string;
  holdReason?: string;
  language: 'en' | 'es';
}

export const CLAIMS: Claim[] = [
  { phone: '+15550100101', name: 'Dana Whitfield', claimId: 'UC-40118', status: 'paid', amount: 412, date: 'December 18', language: 'en' },
  { phone: '+15550100102', name: 'Luis Ortega', claimId: 'UC-40276', status: 'scheduled', amount: 388, date: 'December 23', language: 'es' },
  { phone: '+15550100103', name: 'Priya Raman', claimId: 'UC-40391', status: 'on_hold', amount: 450, date: 'December 11', holdReason: 'identity document missing', language: 'en' },
  { phone: '+15550100104', name: 'Rosa Medina', claimId: 'UC-40422', status: 'on_hold', amount: 305, date: 'December 9', holdReason: 'employer wage record missing', language: 'es' },
];

export class ClaimsSystemError extends Error {}

export async function findClaim(phone: string, state: SystemState): Promise<{ claim?: Claim; tookMs: number }> {
  if (state === 'down') throw new ClaimsSystemError('claims API returned 503');
  // Latency is reported, not slept, so test calls stay fast.
  const tookMs = state === 'slow' ? 9500 : 180;
  return { claim: CLAIMS.find((c) => c.phone === phone), tookMs };
}
