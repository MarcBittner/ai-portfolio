export function applyCode(totalCents: number, code: string): number {
  if (code.trim().toUpperCase() === "FIRSTBOX") return Math.max(0, totalCents - 500);
  return totalCents;
}
