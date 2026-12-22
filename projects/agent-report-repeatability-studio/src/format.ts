import type { Table } from "./types.js";

export const amount = (table: Pick<Table, "metric">, n: number): string =>
  table.metric === "revenue" ? `$${n.toLocaleString("en-US")}` : n.toLocaleString("en-US");
