export type Sample = { id: string; label: string; source: string; payload: unknown };
export type Customer = { id: string; name: string; api_key: string; overrides: object; samples: Sample[] };
export type Meta = { customers: Customer[]; sources: Record<string, string>; erp_modes: Record<string, string> };
export type Order = {
  id: number; external_id: string; source: string; version: number; supplier_name: string; status: string;
  total: number; terms_days: number; erp_document: string | null; next_steps: string[]; can_approve: boolean;
  approve_label: string; issues: { message: string }[]; events: { step: string; detail: string }[];
  lines: { line_no: number; description: string; amount: number; contract_ref: string }[];
};
export type State = {
  orders: Order[]; erp_documents: number;
  contracts: { ref: string; title: string; supplier: string; limit: number; committed: number; terms_days: number; ends: string; orders: string[] }[];
  suppliers: { name: string; tax_id: string; ids: string[] }[];
};
export type Result = { outcome: string; order_id: number };
