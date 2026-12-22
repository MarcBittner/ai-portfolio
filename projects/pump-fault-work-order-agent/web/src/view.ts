export const money = (n: number) => "$" + Math.round(n).toLocaleString("en-US");

export function chartPoints(values: number[], limits: (number | null)[], width: number, height: number) {
  const all = [...values, ...limits.filter((l): l is number => l !== null)];
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const y = (v: number) => Math.round((height - 4 - ((v - min) / span) * (height - 8)) * 10) / 10;
  const step = width / Math.max(values.length - 1, 1);
  return { y, line: values.map((v, i) => `${Math.round(i * step * 10) / 10},${y(v)}`).join(" ") };
}
