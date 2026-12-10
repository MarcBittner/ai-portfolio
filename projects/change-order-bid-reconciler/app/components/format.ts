export const money = (cents: number) =>
  `${cents < 0 ? "-" : ""}$${(Math.abs(cents) / 100).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
export const rate = (cents: number) => "$" + (cents / 100).toFixed(2);
export const qty =(n: number) => n.toLocaleString("en-US");
export const signed = (n: number) => (n > 0 ? `+${qty(n)}` : qty(n));
