export const money = (v: number) =>
  v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const signed = (v: number) => (v > 0 ? "+" : v < 0 ? "-" : "") + money(Math.abs(v));
