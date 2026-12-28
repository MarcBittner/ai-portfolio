import type { SportKey } from "@/lib/ui";

export const GROUPS: Record<SportKey, [string, string, string[]][]> = {
  football: [["offense", "Offense", ["QB", "RB", "WR", "TE", "OL"]], ["defense", "Defense", ["DL", "LB", "CB", "S"]], ["kicking", "Kicking", ["K", "P", "LS"]]],
  basketball: [["guards", "Guards", ["PG", "SG", "CG", "G"]], ["forwards", "Forwards", ["SF", "PF", "F"]], ["centers", "Centers", ["C"]]],
};
export const pick = (v: string | string[] | undefined, allowed: string[]) => (typeof v === "string" && allowed.includes(v) ? v : "");
export function feedHref(p: Record<string, string>) {
  const u = new URLSearchParams(Object.entries(p).filter(([, v]) => v));
  const s = u.toString();
  return s ? `/coach/feed?${s}` : "/coach/feed";
}
