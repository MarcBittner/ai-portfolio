import { CannotCheck } from './errors.js';

/** An Apex Decimal as a whole number and a count of places, so that money adds up to the cent. */
export class Dec {
  constructor(readonly n: number, readonly s: number) {
    if (!Number.isSafeInteger(n)) throw new CannotCheck('A number here is larger than this checker can hold exactly.');
  }
}

export type Num = number | Dec;
export const isNum = (v: unknown): v is Num => typeof v === 'number' || v instanceof Dec;
export const dec = (v: Num): Dec => (v instanceof Dec ? v : new Dec(v, 0));

const POW = Array.from({ length: 19 }, (_, i) => 10 ** i);
const at = (a: Dec, s: number) => (a.s === s ? a.n : a.n * POW[s - a.s]);

export function add(a: Dec, b: Dec, sign = 1): Dec {
  const s = Math.max(a.s, b.s);
  return new Dec(at(a, s) + sign * at(b, s), s);
}
export const mul = (a: Dec, b: Dec) => new Dec(a.n * b.n, a.s + b.s);
export const compare = (a: Dec, b: Dec) => { const s = Math.max(a.s, b.s); return Math.sign(at(a, s) - at(b, s)); };

/** Only division by 1, 10, 100 ... is exact; any other divisor is refused. */
export function divide(a: Dec, b: Dec): Dec {
  const places = POW.indexOf(b.n) - b.s;
  if (POW.indexOf(b.n) < 0 || places < 0) throw new CannotCheck('This checker divides only by 10, 100, 1000 and the like.');
  return new Dec(a.n, a.s + places);
}

export function setScale(a: Dec, s: number, mode: string): Dec {
  if (s >= a.s) return new Dec(at(a, s), s);
  const cut = POW[a.s - s];
  const size = Math.abs(a.n);
  let q = Math.floor(size / cut);
  const twice = (size - q * cut) * 2;
  if (twice > cut || (twice === cut && (mode === 'HALF_UP' || q % 2 === 1))) q++;
  return new Dec(a.n < 0 ? -q : q, s);
}

export const show = (a: Dec) => (a.n / POW[a.s]).toFixed(a.s);
