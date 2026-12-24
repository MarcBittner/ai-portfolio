export type Line = { qty: number; price: number; swap: boolean };
export type Product = { name: string; price: number; stock: number; swap: string | null };
export type DeviceId = "phone" | "laptop";
export type Edit = {
  type: "edit"; op_id: string; device: DeviceId; box: number; sku: string; field: "qty" | "swap";
  base: number | boolean; value: number | boolean; price_seen: number; answers: string | null;
};
export type Op = Edit | { type: "price" | "stock"; op_id: string; sku: string; value: number } | { type: "cutoff"; op_id: string };
export type Answer =
  | { kind: "applied" } | { kind: "moot" } | { kind: "late" } | { kind: "conflict"; theirs: number | boolean }
  | { kind: "price"; now: number } | { kind: "packed"; receipt: Receipt };
export type ReceiptLine = { sku: string; ordered: number; sent: number; unit: number; missing: number; swap: { sku: string; sent: number; unit: number } | null };
export type Receipt = { box: number; lines: ReceiptLine[]; goods: number; fee: number; total: number; shown: number };
export type BoxState = { box: number; catalog: Record<string, Product>; lines: Record<string, Line>; receipts: Receipt[] };
export type Naive = {
  box: number; total: number;
  overwritten: { sku: string; was: number; by: DeviceId; value: number }[];
  missing: { sku: string; units: number }[];
  dearer: { sku: string; agreed: number; charged: number }[];
};
export type View = { epoch: string; seq: number; state: BoxState; journal: Op[]; answers: Answer["kind"][]; last_write_wins: Naive[] };
