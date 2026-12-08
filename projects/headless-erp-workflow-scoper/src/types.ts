export const TRIGGERS = ["order.placed", "order.shipped", "invoice.overdue"] as const;
export type Trigger = (typeof TRIGGERS)[number];
export const ACTIONS = ["hold_for_approval", "post_invoice", "add_line", "notify", "create_shipment"] as const;
export type Action = (typeof ACTIONS)[number];

export const ARGS: Record<Action, readonly string[]> = {
  hold_for_approval: ["finance", "ops", "sales"],
  post_invoice: ["qbo", "xero"],
  add_line: ["duties", "shipping", "surcharge"],
  notify: ["finance", "ops", "sales"],
  create_shipment: ["ups", "fedex", "dhl"],
};
export const CHANNELS = ["webstore", "wholesale", "marketplace"] as const;

export interface Cond { field: "channel" | "country" | "total" | "overdueDays"; op: "=" | ">" | "<"; value: string | number }
export interface Rule {
  trigger: Trigger; conds: Cond[]; action: Action; arg: string;
  source: "parser" | "model"; evidence: string;
}
export interface Rejected { line: string; reason: string }

export interface Order {
  id: string; customer: string; channel: (typeof CHANNELS)[number]; country: string;
  total: number; shipped: boolean; overdueDays: number;
}
export interface Effect { rule: number; action: Action; detail: string }
export interface Tier { tier: string; label: string }
export type Ask = (system: string, user: string) => Promise<{ text: string; tier: string; label: string }>;
