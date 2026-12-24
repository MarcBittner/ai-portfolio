export const HOURS = 730;

/**
 * One hour's compute bill. The commitment is money already promised: it is owed whether used or not,
 * covers list price at the discounted rate, and never covers Spot.
 */
export function hourlyBill(onDemandList: number, spot: number, commitment: number, discount: number): number {
  const covered = commitment / (1 - discount);
  return commitment + Math.max(0, onDemandList - covered) + spot;
}
