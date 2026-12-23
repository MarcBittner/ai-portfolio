export const usd = (x: number) => `USD ${x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function status(a: { hold: string | null; payable: number; unrecouped: number }): string {
  if (a.hold) return "On hold";
  if (a.unrecouped > 0) return "Recouping advance";
  return a.payable > 0 ? "Ready to pay" : "Nothing due";
}
