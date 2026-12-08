import { Order } from "./types";

export const ORDERS: Order[] = [
  { id: "SO-1001", customer: "Harbor Outfitters", channel: "wholesale", country: "US", total: 12400, shipped: true, overdueDays: 0 },
  { id: "SO-1002", customer: "Pinecrest Hardware", channel: "wholesale", country: "US", total: 3150, shipped: false, overdueDays: 0 },
  { id: "SO-1003", customer: "Maple & Main", channel: "wholesale", country: "CA", total: 8900, shipped: true, overdueDays: 21 },
  { id: "SO-1004", customer: "web customer 4471", channel: "webstore", country: "US", total: 184, shipped: true, overdueDays: 0 },
  { id: "SO-1005", customer: "web customer 4472", channel: "webstore", country: "CA", total: 240, shipped: false, overdueDays: 0 },
  { id: "SO-1006", customer: "web customer 4473", channel: "webstore", country: "US", total: 96, shipped: true, overdueDays: 0 },
  { id: "SO-1007", customer: "Bluebird Market", channel: "marketplace", country: "US", total: 5600, shipped: false, overdueDays: 45 },
  { id: "SO-1008", customer: "Northwind Supply", channel: "wholesale", country: "US", total: 22000, shipped: false, overdueDays: 35 },
];

export interface Sample { id: string; title: string; ask: string }
export const SAMPLES: Sample[] = [
  {
    id: "wholesale-hold",
    title: "Wholesale credit hold and invoice sync",
    ask: "Wholesale orders over $5,000 should wait for finance to approve before we pick them. When a wholesale order ships, post the invoice to QuickBooks.",
  },
  {
    id: "cross-border",
    title: "Canadian orders and duties",
    ask: "Canadian orders need a duties line added. Webstore orders should ship with UPS as soon as they are placed. Tell ops about any marketplace order over $5,000.",
  },
  {
    id: "dunning",
    title: "Late payers",
    ask: "When an invoice is more than 30 days overdue, notify finance. Also hold new wholesale orders over $20,000 for finance approval. Make it work with Xero.",
  },
];
