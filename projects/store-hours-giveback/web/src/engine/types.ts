/** A time is a half-hour slot counted from midnight: 0 is 00:00, 47 is 23:30. */
export type Slot = number;
export const SLOTS = 48;
export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;

export interface Shift { day: number; start: Slot; end: Slot; people: number }

export interface Store {
  name: string;
  format: string;
  /** First and last moment staff may be in the building. */
  access: Slot;
  lastOut: Slot;
  open: Slot;
  close: Slot;
  /** null: the store does not trade on Sunday. */
  sunday: { open: Slot; close: Slot } | null;
  readers: number;
  unitsOnHand: number;
  unitsSold: number;
  deliveryUnits: number;
  deliveryDays: boolean[];
  deliveryAt: Slot;
  onlineOrders: number;
  cutoff: Slot;
  visitors: number;
  wage: number;
  minShift: number;
  /** Accuracy points lost per trading day without a count. */
  drift: number;
  /** 1 is a stockroom next to the floor; 1.5 makes every refill take half as long again. */
  stockroom: number;
  noticeDays: number;
  countDays: boolean[];
  shifts: Shift[];
}

export interface Standards {
  countUnitsPerHour: number;
  receiveMin: number;
  putawayMin: number;
  refillMin: number;
  orderMin: number;
  visitorsPerAssociate: number;
  minCover: number;
  shortPctPerPoint: number;
  costPerShort: number;
  marginPerUnit: number;
  salesLostPctPerPoint: number;
  refillLostPct: number;
  lateUnitCost: number;
  tagCheckCost: number;
  readerWeekly: number;
}

export type TaskId = "open" | "close" | "orders" | "count" | "receive" | "refillAm" | "refillPm" | "putaway" | "tags";

export interface Task {
  id: TaskId;
  /** Person half-hours of work. */
  need: number;
  from: Slot;
  to: Slot;
  /** Most people who can work on it at once. */
  atOnce: number;
  reader: boolean;
  after?: TaskId;
}

export interface Placed extends Task { placed: number; at: number[] }

export type Reason = "people" | "reader" | "either" | "both" | "window";

export interface DayResult {
  closed: boolean;
  onShift: number[];
  cover: number[];
  /** Person half-hours of selling cover nobody is there for. */
  coverShort: number;
  tasks: Placed[];
  spare: number;
}

export interface WeekResult {
  days: DayResult[];
  paidHours: number;
  /** Money lost in the week because work was not done, by cause. */
  loss: { accuracy: number; orders: number; refills: number; late: number; tags: number; total: number };
  shortOrders: number;
  missedRefills: number;
  skippedCounts: number;
  accuracy: number[];
  /** Person half-hours short on selling cover, opening or closing. No price: such a week may not go out. */
  hardShort: number;
  /** Days on which any planned work does not fit. */
  brokenDays: number[];
}
