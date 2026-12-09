export interface Product { sku: string; name: string; priceCents: number; stock: number; }
export interface OrderLine { sku: string; qty: number; unitPriceCents: number; }
export interface Order {
  id: number; externalRef: string; customerRef: string; subtotalCents: number; taxCents: number; totalCents: number;
  createdAt: string; syncStatus: string; attempts: number; lastError: string | null; erpDocId: string | null; lines: OrderLine[];
}
export interface JournalLine { account: string; debitCents: number; creditCents: number; }
export interface JournalEntry { docId: string; externalRef: string; postedAt: string; lines: JournalLine[]; }
export interface Finding { kind: string; orderId: number | null; externalRef: string; expectedCents: number; erpCents: number; detail: string; }
export interface Reconciliation { matched: number; ordersPostedCents: number; erpDebitCents: number; findings: Finding[]; }
export interface Status {
  store: string;
  outbox: { pending: number; inFlight: number; posted: number; deadLetter: number };
  erp: { outage: boolean; failNext: number; loseReplyNext: number };
  taxBasisPoints: number;
}
