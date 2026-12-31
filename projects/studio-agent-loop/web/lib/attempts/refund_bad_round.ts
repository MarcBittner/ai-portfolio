export function refundCents(paidCents: number, hoursBefore: number): number {
  if (hoursBefore >= 48) return paidCents;
  if (hoursBefore >= 24) return Math.round(paidCents / 2);
  return 0;
}
