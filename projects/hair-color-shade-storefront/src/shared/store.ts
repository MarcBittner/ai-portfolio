import { findShade } from "./catalog";

export const WEEKS = [4, 6, 8] as const;
export const SUBSCRIBER_DISCOUNT = 0.15;

export interface Subscription {
  id: string;
  shadeId: string;
  weeks: number;
  status: "active" | "paused" | "cancelled";
  nextShip: string;
  history: string[];
}

export interface Booking {
  id: string;
  salon: string;
  slot: string;
  note: string;
}

export interface Session {
  bag: { shadeId: string; weeks: number } | null;
  subscription: Subscription | null;
  booking: Booking | null;
  orders: Record<string, string>;
}

export const newSession = (): Session => ({ bag: null, subscription: null, booking: null, orders: {} });

/** weeks 0 means a single purchase. */
export function price(shadeId: string, weeks: number): number {
  const cents = findShade(shadeId)?.cents ?? 0;
  return weeks ? Math.round(cents * (1 - SUBSCRIBER_DISCOUNT)) : cents;
}

export const addDays = (iso: string, days: number) => new Date(Date.parse(iso) + days * 86400000).toISOString().slice(0, 10);

export function validWeeks(weeks: unknown): weeks is number {
  return weeks === 0 || WEEKS.includes(weeks as (typeof WEEKS)[number]);
}

export type Change = { action: "skip" | "pause" | "resume" | "cancel" } | { action: "weeks"; weeks: number } | { action: "shade"; shadeId: string };

export function changeSubscription(sub: Subscription, c: Change, today: string): Subscription {
  if (sub.status === "cancelled") throw new Error("This subscription is cancelled. Place a new order to start again.");
  const next = { ...sub, history: [...sub.history] };
  const log = (line: string) => next.history.unshift(line);
  if (c.action === "skip") {
    if (sub.status !== "active") throw new Error("Resume the subscription before you skip a shipment.");
    next.nextShip = addDays(sub.nextShip, sub.weeks * 7);
    log(`Skipped ${sub.nextShip}. Next box ships ${next.nextShip}.`);
  } else if (c.action === "pause") {
    next.status = "paused";
    log("Paused. Nothing ships until you resume.");
  } else if (c.action === "resume") {
    next.status = "active";
    if (next.nextShip <= today) next.nextShip = addDays(today, 2);
    log(`Resumed. Next box ships ${next.nextShip}.`);
  } else if (c.action === "cancel") {
    next.status = "cancelled";
    log("Cancelled. Nothing more ships.");
  } else if (c.action === "weeks") {
    if (!validWeeks(c.weeks) || c.weeks === 0) throw new Error("Choose 4, 6 or 8 weeks.");
    next.weeks = c.weeks;
    log(`Now every ${c.weeks} weeks.`);
  } else if (c.action === "shade") {
    const s = findShade(c.shadeId);
    if (!s) throw new Error("Unknown shade.");
    next.shadeId = s.id;
    log(`Next box is ${s.name}.`);
  } else {
    throw new Error("Unknown change.");
  }
  return next;
}

export const SALONS = ["Riverside", "Old Town"];
export const TIMES = ["10:00", "11:30", "14:00", "16:30"];

export function slots(today: string): string[] {
  return [1, 2, 3].flatMap((d) => TIMES.map((t) => `${addDays(today, d)} ${t}`));
}
