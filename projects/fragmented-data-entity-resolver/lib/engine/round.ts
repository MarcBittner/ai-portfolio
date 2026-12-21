// Exact ties round to even, which toFixed does not: scores sit on thresholds and the gate floors.
export function roundHalfEven(x: number, digits: number): number {
  const scaled = x * 2 ** (digits + 1);
  if (Number.isInteger(scaled) && Math.abs(scaled) % 2 === 1) {
    const f = 10 ** digits;
    const n = x * f;
    const lo = Math.floor(n);
    return (lo % 2 === 0 ? lo : lo + 1) / f;
  }
  return Number(x.toFixed(digits));
}

export const fixed = (x: number, digits: number): string => roundHalfEven(x, digits).toFixed(digits);
