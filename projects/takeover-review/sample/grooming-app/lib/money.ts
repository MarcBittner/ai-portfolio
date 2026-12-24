export function formatCents(cents: number): string {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

export function addTax(cents: number, percent: number): number {
  return Math.round(cents * (1 + percent / 100));
}
