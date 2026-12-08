export function casValid(cas: string): boolean {
  const m = /^(\d{2,7})-(\d{2})-(\d)$/.exec(cas);
  if (!m) return false;
  const digits = (m[1] + m[2]).split("").reverse();
  const sum = digits.reduce((acc, ch, i) => acc + Number(ch) * (i + 1), 0);
  return sum % 10 === Number(m[3]);
}
