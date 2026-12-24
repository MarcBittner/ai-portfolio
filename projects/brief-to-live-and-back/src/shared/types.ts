import type { Decisions, Facts, Question, Settings } from "./brief";

/** Where this demo stops taking orders for one page. */
export const MAX_ORDERS = 1000;
export type System = "payments" | "crm" | "email" | "warehouse";
export const SYSTEMS: System[] = ["payments", "crm", "email", "warehouse"];

export interface Copy {
  headline: string;
  lead: string;
  points: string[];
  source: "brief" | "model";
  note: string;
}
export type Look = "ember" | "paper" | "signal";
export const LOOKS: Look[] = ["ember", "paper", "signal"];

export type OrderState =
  | "declined" | "waiting for payment" | "done" | "refund failed" | "returning money" | "money back" | "erased";

export interface Idea {
  slug: string;
  state: "draft" | "live" | "closing" | "closed";
  brief: string;
  facts: Facts;
  decisions: Decisions;
  settings: Settings;
  open: Question[];
  copy: Copy;
  look: Look;
  sold: number;
  left: number | null;
  bonusLeft: number | null;
  note: string;
}
export type Cell = "done" | "waiting" | "none";
export interface OrderView {
  id: number;
  state: OrderState;
  name: string | null;
  email: string | null;
  phone: string | null;
  optIn: boolean;
  bonus: boolean;
  reference: string;
  cells: Record<System, Cell>;
}
export interface SystemView {
  down: boolean;
  waiting: number;
  count: number;
  tries: number;
  latest: Record<string, unknown>[];
}
export interface Plan {
  refunds: number;
  refundTotal: number;
  feesLost: number;
  releases: number;
  signups: number;
  unconfirmed: number;
  stay: number;
  erase: number;
}
export interface Receipt {
  refunded: number;
  released: number;
  byHand: number;
  told: number;
  stayed: number;
  erased: number;
  personalLeft: number;
}
export interface DeskState {
  idea: Idea;
  orders: OrderView[];
  systems: Record<System, SystemView>;
  plan: Plan | null;
  receipt: Receipt | null;
}
export interface Traffic {
  people: number;
  presses: number;
  orders: number;
  declined: number;
  soldOut: number;
}

/** The only fields each system may be sent. systems.ts drops every other field before it stores a record. */
export const ROUTES: Record<System, readonly string[]> = {
  payments: ["kind", "name", "email", "amount", "card"],
  crm: ["name", "email", "phone", "optIn", "tags"],
  email: ["to", "subject", "text"],
  warehouse: ["person", "event", "amount", "day"],
};
