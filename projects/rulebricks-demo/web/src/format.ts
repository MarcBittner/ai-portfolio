const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const usd0 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export function money(n: number, whole = false): string {
  return (whole ? usd0 : usd).format(n);
}

export function signedMoney(n: number): string {
  const body = usd.format(Math.abs(n));
  if (n > 0) return `+${body}`;
  if (n < 0) return `-${body}`;
  return body;
}

export function cell(values: string[], domain: string[]): string {
  return values.length === domain.length ? "any" : values.join(", ");
}

export function range(min: number, max: number | null): string {
  if (max === null) return min > 0 ? `${money(min, true)} and over` : "any total";
  return min > 0 ? `${money(min, true)} to ${money(max, true)}` : `under ${money(max, true)}`;
}

export function outcomeText(discount: number, approval: boolean): string {
  return `${discount}%${approval ? ", approval needed" : ""}`;
}
