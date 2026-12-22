export type Status = 'QUOTED' | 'ID_REVIEW' | 'ID_CHECKED' | 'PAID' | 'COVERED' | 'REFUNDED';

export type Fault = 'none' | 'webhook_twice' | 'webhook_lost' | 'insurer_timeout' | 'insurer_down';

export interface Quote {
  insurer: string;
  kind: 'Comprehensive' | 'Takaful';
  premiumCents: number;
}

export interface OrderEvent {
  at: string;
  actor: 'buyer' | 'checkout' | 'id-check' | 'gateway' | 'insurer' | 'recovery';
  message: string;
  requestId: string;
}

export interface Order {
  id: string;
  buyer: string;
  plate: string;
  idLast4: string | null;
  insurer: string;
  kind: string;
  premiumCents: number;
  status: Status;
  policyNo: string | null;
  issueAttempts: number;
  chargedCents: number;
  refundedCents: number;
  events: OrderEvent[];
}

export interface Board {
  orders: Order[];
  checks: { name: string; broken: number }[];
  paidNotCovered: number;
}
