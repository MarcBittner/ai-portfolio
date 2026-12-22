export type Charge = { id: string; date: string; merchant: string; amount: number; currency: string; cardholder: string; exported: number; receipt_id: number | null; account: string };
export type Receipt = {
  id: number; text: string; merchant: string | null; date: string | null; total: number | null; currency: string; read_by: string;
  status: 'matched' | 'approved' | 'review' | 'rejected'; reason: string; candidates: string[]; charge_id: string | null; note: string; locked: boolean;
};
export type State = { charges: Charge[]; receipts: Receipt[]; sampleFeed: string };

export const money = (cents: number | null, currency = 'USD') => (cents === null ? 'not read' : `${(cents / 100).toFixed(2)} ${currency}`);

export function summary(s: State) {
  return {
    matched: s.receipts.filter((r) => r.status === 'matched' || r.status === 'approved').length,
    review: s.receipts.filter((r) => r.status === 'review').length,
    missing: s.charges.filter((c) => c.receipt_id === null).length,
    toExport: s.charges.filter((c) => c.receipt_id !== null && !c.exported).length,
  };
}

export const statusLabel: Record<Receipt['status'], string> = { matched: 'Matched', approved: 'Approved by you', review: 'Needs you', rejected: 'Rejected' };
