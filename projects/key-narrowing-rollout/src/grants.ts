/** A grant is one line of a permission set. Resources are paths: graph/environment/part, graph/environment, or "org". */
export type Kind = "one" | "list" | "prefix" | "environment" | "all";
export interface Grant { action: string; kind: Kind; resources: string[] }
export type Pair = [action: string, resource: string];
export type Level = "org" | "environment" | "part";

export const ACTIONS: Record<string, Level> = {
  "schema.read": "part", "schema.check": "part", "schema.publish": "part",
  "environment.create": "environment", "environment.delete": "environment",
  "usage.read": "environment", "usage.report": "environment", "routing.write": "environment",
  "member.invite": "org", "key.create": "org", "key.revoke": "org", "audit.export": "org",
};

export const everything: Grant[] = [{ action: "*", kind: "all", resources: ["*"] }];

export function covers(g: Grant, action: string, resource: string): boolean {
  if (g.action !== action && g.action !== "*") return false;
  switch (g.kind) {
    case "all": return true;
    case "one": case "list": return g.resources.includes(resource);
    case "environment": case "prefix": return g.resources.some((p) => p.length > 0 && resource.startsWith(p));
    default: return false;
  }
}

export const allowed = (grants: Grant[], action: string, resource: string) => grants.some((g) => covers(g, action, resource));

/** What exists today, per action. Every "could do" and every "unused power" is counted against this. */
export type Universe = Record<string, string[]>;
export const sizeOf = (u: Universe) => Object.values(u).reduce((n, r) => n + r.length, 0);

const KINDS: Kind[] = ["one", "list", "prefix", "environment", "all"];
/** Grants arrive from tokens and from the database; anything that is not exactly a grant gives no right at all. */
export function readGrants(value: unknown): Grant[] {
  if (!Array.isArray(value)) return [];
  return value.filter((g): g is Grant =>
    typeof g?.action === "string" && KINDS.includes(g.kind) && Array.isArray(g.resources) && g.resources.every((r: unknown) => typeof r === "string"));
}

export function addPair(grants: Grant[], [action, resource]: Pair): Grant[] {
  if (allowed(grants, action, resource)) return grants;
  const i = grants.findIndex((g) => g.action === action && (g.kind === "one" || g.kind === "list"));
  if (i < 0) return [...grants, { action, kind: "one", resources: [resource] }];
  return grants.map((g, j) => (j === i ? { action, kind: "list", resources: [...g.resources, resource].sort() } : g));
}

/** Put a wider grant in and take out the names it makes unnecessary. */
export function widen(grants: Grant[], wide: Grant): Grant[] {
  const rest = grants.flatMap((g) => {
    if (g.action !== wide.action || (g.kind !== "one" && g.kind !== "list")) return [g];
    const left = g.resources.filter((r) => !covers(wide, g.action, r));
    return left.length ? [{ ...g, kind: left.length > 1 ? ("list" as const) : ("one" as const), resources: left }] : [];
  });
  return [...rest, wide].sort((a, b) => a.action.localeCompare(b.action));
}
