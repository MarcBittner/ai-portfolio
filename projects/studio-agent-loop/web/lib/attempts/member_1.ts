export function memberTotal(prices: number[], isMember: boolean): number {
  const sum = prices.reduce((s, p) => s + p, 0);
  return isMember ? sum - Math.floor(sum / 10) : sum;
}
