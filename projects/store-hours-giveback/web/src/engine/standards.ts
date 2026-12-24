import type { Standards } from "./types";

export const STANDARDS: Standards = {
  countUnitsPerHour: 3000,
  receiveMin: 0.25,
  putawayMin: 0.2,
  refillMin: 0.8,
  orderMin: 8,
  visitorsPerAssociate: 16,
  minCover: 2,
  shortPctPerPoint: 0.9,
  costPerShort: 62,
  marginPerUnit: 45,
  salesLostPctPerPoint: 0.3,
  refillLostPct: 5,
  lateUnitCost: 0.25,
  tagCheckCost: 40,
  readerWeekly: 35,
};

export interface StandardField { key: keyof Standards; label: string; unit: string; min: number; max: number; whole?: boolean }

export const LABOR_FIELDS: StandardField[] = [
  { key: "countUnitsPerHour", label: "RFID count", unit: "units per reader hour", min: 100, max: 20000 },
  { key: "receiveMin", label: "Receive delivery", unit: "minutes per unit", min: 0.01, max: 10 },
  { key: "putawayMin", label: "Put away", unit: "minutes per unit", min: 0.01, max: 10 },
  { key: "refillMin", label: "Floor refill", unit: "minutes per unit", min: 0.01, max: 10 },
  { key: "orderMin", label: "Online order pick and pack", unit: "minutes per order", min: 0.5, max: 60 },
  { key: "visitorsPerAssociate", label: "Selling cover", unit: "visitors per associate per hour", min: 1, max: 200 },
  { key: "minCover", label: "Lowest selling cover", unit: "people while open", min: 1, max: 20, whole: true },
];

export const MONEY_FIELDS: StandardField[] = [
  { key: "shortPctPerPoint", label: "Short ships per lost accuracy point", unit: "% of online orders", min: 0, max: 20 },
  { key: "costPerShort", label: "Cost of one short-shipped order", unit: "$", min: 0, max: 1000 },
  { key: "salesLostPctPerPoint", label: "Floor margin lost per lost accuracy point", unit: "% of daily margin", min: 0, max: 20 },
  { key: "marginPerUnit", label: "Margin on one unit", unit: "$", min: 0, max: 5000 },
  { key: "refillLostPct", label: "Units not refilled that lose a sale", unit: "%", min: 0, max: 100 },
  { key: "lateUnitCost", label: "Delivered unit left in the stockroom a day", unit: "$", min: 0, max: 50 },
  { key: "tagCheckCost", label: "Missed exit gate and tag check", unit: "$ of shrink per day", min: 0, max: 5000 },
  { key: "readerWeekly", label: "One more RFID reader", unit: "$ per week", min: 0, max: 5000 },
];

/** Share of an average trading day, Monday to Sunday. */
export const SALES_WEIGHT = [0.8, 0.8, 0.9, 1, 1.2, 1.4, 1.2];
export const ORDER_WEIGHT = [1.3, 1.1, 1, 1, 1, 0.9, 0.9];

export const TASK_LABEL = {
  open: "Open the store",
  close: "Close and cash up",
  orders: "Online orders, pick and pack",
  count: "RFID count",
  receive: "Receive delivery",
  refillAm: "Morning floor refill",
  refillPm: "Afternoon floor refill",
  putaway: "Put delivery away",
  tags: "Exit gate and tag check",
} as const;
