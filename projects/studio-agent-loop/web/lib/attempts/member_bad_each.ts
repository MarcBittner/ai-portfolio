export function memberTotal(prices: number[], isMember: boolean): number {
  return prices.reduce((sum, p) => sum + (isMember ? p - Math.floor(p / 10) : p), 0);
}
