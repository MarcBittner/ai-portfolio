export const pct = (n: number): string => `${Math.round(n * 100)}%`;
export const title = (label: string): string => label.replace(/_/g, " ");
export const money = (n: number): string => (n < 0.001 ? "under $0.001" : `$${n.toFixed(3)}`);
export const escape = (s: string): string =>
  s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
