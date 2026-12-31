export function memberTotal(prices: number[], isMember: boolean): number {
  const sum = prices.reduce((s, p) => s + p, 0);
  return sum - Math.floor(sum / 10);
}
