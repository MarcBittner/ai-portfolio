export const COLUMN_NAMES: Record<string, string> = {
  dock: "Dockage",
  discount: "Discount",
  tax: "Tax",
  boater_total: "Boater pays",
  platform_fee: "Platform fee",
  marina_payout: "Marina payout",
};

export function money(minor: number, currency: string): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(minor / 100);
}

export function delta(before: number, after: number, currency: string): string {
  if (before === after) return "no change";
  return (after > before ? "+" : "−") + money(Math.abs(after - before), currency);
}
