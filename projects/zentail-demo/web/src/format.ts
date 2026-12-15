export const money = (cents: number | null | undefined): string =>
  cents == null ? "-" : `$${(cents / 100).toFixed(2)}`;

export const toCents = (dollars: string): number => Math.round(parseFloat(dollars) * 100);

export const ms = (value: number): string =>
  value >= 1000 ? `${(value / 1000).toFixed(1)} s` : `${value} ms`;

export const describeIssues = (issues: { field: string; message: string }[] | null): string =>
  (issues ?? []).map((i) => i.message).join("; ");
