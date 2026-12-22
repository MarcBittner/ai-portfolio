import type { Goal, GoalId, Row, Table } from "./types.js";

export const GOALS: Goal[] = [
  { id: "revenue-by-region", text: "Summarize Q3 revenue by region", metric: "revenue", groupBy: "region", onlyFallers: false },
  { id: "orders-by-product", text: "Summarize Q3 orders by product", metric: "orders", groupBy: "product", onlyFallers: false },
  { id: "regions-that-fell", text: "Which regions fell from Q2 to Q3?", metric: "revenue", groupBy: "region", onlyFallers: true },
];

interface Order {
  quarter: "Q2" | "Q3";
  region: string;
  product: string;
  revenue: number;
  orders: number;
}

const REGIONS = ["North", "South", "East", "West"];
const PRODUCTS = ["Starter", "Team", "Business"];

/** Invented sales data, generated from a fixed formula so every run reads the same source. */
export const ORDERS: Order[] = (["Q2", "Q3"] as const).flatMap((quarter, q) =>
  REGIONS.flatMap((region, r) =>
    PRODUCTS.map((product, p) => {
      const drift = [9, -7, 13, -4][r] + [2, 5, -3][p];
      const orders = 40 + ((r * 17 + p * 23) % 31) + q * drift;
      return { quarter, region, product, orders, revenue: orders * [90, 240, 600][p] };
    }),
  ),
);

export const change = (current: number, previous: number): number =>
  Math.round(((current - previous) / previous) * 1000) / 10;

export function aggregate(goal: Goal): Table {
  const sum = (quarter: "Q2" | "Q3", name?: string) =>
    ORDERS.filter((o) => o.quarter === quarter && (name === undefined || o[goal.groupBy] === name)).reduce(
      (n, o) => n + o[goal.metric],
      0,
    );
  const row = (label: string, name?: string): Row => {
    const current = sum("Q3", name);
    const previous = sum("Q2", name);
    return { name: label, current, previous, changePct: change(current, previous) };
  };
  const names = goal.groupBy === "region" ? REGIONS : PRODUCTS;
  let rows = names.map((n) => row(n, n)).sort((a, b) => b.current - a.current);
  if (goal.onlyFallers) rows = rows.filter((r) => r.changePct < 0);
  return { metric: goal.metric, groupBy: goal.groupBy, rows, total: row("All") };
}

export const findGoal = (id: string): Goal | undefined => GOALS.find((g) => g.id === (id as GoalId));
