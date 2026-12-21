export const cmp = <T extends string | number>(a: T, b: T): number => (a < b ? -1 : a > b ? 1 : 0);

export const pairKey = (a: string, b: string): string => `${a}|${b}`;

export function sortedPairs(pairs: Iterable<[number, number]>): [number, number][] {
  const seen = new Map<string, [number, number]>();
  for (const [i, j] of pairs) seen.set(`${i}:${j}`, [i, j]);
  return [...seen.values()].sort((p, q) => p[0] - q[0] || p[1] - q[1]);
}
