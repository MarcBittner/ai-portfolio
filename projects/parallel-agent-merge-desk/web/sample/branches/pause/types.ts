export interface Visitor { browserId: string; accountId?: string }

export type Status = "active" | "past_due" | "paused" | "cancelled";

export interface Subscription {
  patient: string;
  status: Status;
  nextShipDay: number;
}

export interface Order { coupon?: string; credit?: string; quotedCents?: number }
