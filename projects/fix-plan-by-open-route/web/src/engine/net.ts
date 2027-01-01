import type { Rule, World } from "./parse";

const toNumber = (ip: string): number | null => {
  const p = ip.split(".").map(Number);
  return p.length === 4 && p.every((x) => Number.isInteger(x) && x >= 0 && x <= 255) ? p.reduce((a, x) => a * 256 + x, 0) : null;
};
export const inRange = (ip: string, cidr: string): boolean => {
  const [base, bits] = cidr.split("/");
  const a = toNumber(ip), b = toNumber(base);
  if (a === null || b === null) return false;
  const size = 2 ** (32 - Number(bits ?? 32));
  return Math.floor(a / size) === Math.floor(b / size);
};
// Some teams write the whole internet as 0.0.0.0/1 and 128.0.0.0/1, or as 2000::/3.
export const wideV4 = (cidr: string) => Number(cidr.split("/")[1] ?? 32) < 8;
export const wideV6 = (cidr: string) => Number(cidr.split("/")[1] ?? 128) < 16;

const holds = (r: Rule, port: number) => port >= r.from && port <= r.to;
export const portItem = (group: string, port: number) => `port:${group}:${port}`;
export const FIXED = "fixed";

/** Security groups whose own rule lets anyone on the internet in on this port. */
export function openToAll(w: World, groups: string[], port: number | null, v4: boolean, v6: boolean): string[] {
  const out: string[] = [];
  for (const g of groups) for (const r of w.rules.get(g) ?? []) {
    if (port !== null && !holds(r, port)) continue;
    if ((v4 && r.v4.some(wideV4)) || (v6 && r.v6.some(wideV6))) out.push(portItem(g, port ?? r.from));
  }
  return [...new Set(out)];
}

/** What lets `from` reach this port: the groups open to all, and FIXED for a rule no port ticket removes. */
export function admits(w: World, groups: string[], port: number, from: { groups: string[]; ip?: string }): string[] {
  const out = openToAll(w, groups, port, true, false);
  for (const g of groups) for (const r of w.rules.get(g) ?? []) {
    if (!holds(r, port)) continue;
    if (r.groups.some((x) => from.groups.includes(x)) || (from.ip && r.v4.some((c) => !wideV4(c) && inRange(from.ip!, c)))) out.push(FIXED);
  }
  return [...new Set(out)];
}
