// The one-line verdict above the table, from the same rows the table shows.
type Summary = {
  verdict: "unsafe" | "parked" | "ready";
  orders: { outcome: string; amount: number }[];
  billedExtra: number;
  neverBilled: number;
};

export const money = (n: number) => "$" + n.toLocaleString("en-US");

export function headline({ verdict, orders, billedExtra, neverBilled }: Summary): string {
  if (verdict === "ready") return `Ready to hand over: ${orders.length} orders, ${orders.length} invoices.`;
  if (verdict === "parked") {
    const parked = orders.filter((o) => o.outcome === "parked");
    const sum = money(parked.reduce((s, o) => s + o.amount, 0));
    const [noun, verb] = parked.length === 1 ? ["order", "waits"] : ["orders", "wait"];
    return `Nothing billed twice or lost. ${parked.length} ${noun} (${sum}) ${verb} in the error queue.`;
  }
  const parts = [];
  if (billedExtra) parts.push(`${money(billedExtra)} billed twice`);
  if (neverBilled) parts.push(`${money(neverBilled)} never invoiced`);
  return `Not safe to hand over: ${parts.join(", ")}.`;
}
