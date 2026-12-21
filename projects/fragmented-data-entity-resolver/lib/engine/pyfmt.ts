// Python's round() and format() round exact ties to even; JS toFixed rounds them up.
export function pyRound(x: number, digits: number): number {
  const scaled = x * 2 ** (digits + 1);
  if (Number.isInteger(scaled) && Math.abs(scaled) % 2 === 1) {
    const f = 10 ** digits;
    const n = x * f;
    const lo = Math.floor(n);
    return (lo % 2 === 0 ? lo : lo + 1) / f;
  }
  return Number(x.toFixed(digits));
}

export const fixed = (x: number, digits: number): string => pyRound(x, digits).toFixed(digits);

export const repr = (x: number): string => (Number.isInteger(x) ? x.toFixed(1) : String(x));

export const cmp = <T extends string | number>(a: T, b: T): number => (a < b ? -1 : a > b ? 1 : 0);

export const pairKey = (a: string, b: string): string => `${a}|${b}`;
