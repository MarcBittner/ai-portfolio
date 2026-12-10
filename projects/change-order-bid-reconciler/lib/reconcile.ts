export type Line = { code: string; description: string; unit: string; bidQty: number; unitCents: number; installedQty: number };
export type Status = "pending" | "approved" | "rejected";
export type Order = { id?: number; code: string; quantity: number; status: Status; note: string; readBy: string; reason?: string | null };

export type Flag = "overrun" | "waiting" | "near" | "ok";

export type Row = Line & {
  approvedQty: number;
  pendingQty: number;
  authorizedQty: number;
  overQty: number;
  atRiskCents: number;
  flag: Flag;
};

export type Report = {
  rows: Row[];
  bidCents: number;
  approvedCents: number;
  pendingCents: number;
  atRiskCents: number;
};

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
export const price = (qty: number, unitCents: number) => Math.round(qty * unitCents);

export function reconcile(lines: Line[], orders: Order[]): Report {
  const rows = lines.map((line): Row => {
    const mine = orders.filter((o) => o.code === line.code);
    const approvedQty = sum(mine.filter((o) => o.status === "approved").map((o) => o.quantity));
    const pendingQty = sum(mine.filter((o) => o.status === "pending").map((o) => o.quantity));
    const authorizedQty = line.bidQty + approvedQty;
    const overQty = Math.max(0, line.installedQty - authorizedQty);
    const flag: Flag =
      overQty === 0 ? (line.installedQty >= authorizedQty * 0.9 ? "near" : "ok") : pendingQty >= overQty ? "waiting" : "overrun";
    return { ...line, approvedQty, pendingQty, authorizedQty, overQty, atRiskCents: price(overQty, line.unitCents), flag };
  });
  return {
    rows,
    bidCents: sum(rows.map((r) => price(r.bidQty, r.unitCents))),
    approvedCents: sum(rows.map((r) => price(r.approvedQty, r.unitCents))),
    pendingCents: sum(rows.map((r) => price(r.pendingQty, r.unitCents))),
    atRiskCents: sum(rows.map((r) => r.atRiskCents)),
  };
}
