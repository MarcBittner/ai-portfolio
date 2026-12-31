export function refundCents(paidCents: number, hoursBefore: number): number {
  return hoursBefore >= 24 ? paidCents : 0;
}
