export type Currency = 'USD' | 'GBP' | 'EUR';

export function exactMinor(amount: string): number {
  const m = /^(\d{1,12})(?:\.(\d{1,2}))?$/.exec(amount);
  if (!m) throw new Error(`bad amount: ${amount}`);
  return Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0'));
}

export function floatMinor(amount: string): number {
  return Math.trunc(Number(amount) * 100);
}

export function format(currency: Currency, minor: number): string {
  const sign = minor < 0 ? '-' : '';
  return `${sign}${currency} ${(Math.abs(minor) / 100).toFixed(2)}`;
}
