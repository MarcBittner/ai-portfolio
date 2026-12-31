export function memberTotal(prices: number[], isMember: boolean): number {
  return prices.reduce((sum, p) => sum + p, 0);
}
