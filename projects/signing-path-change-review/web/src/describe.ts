import type { Review } from "./engine/review";
import type { Route } from "./engine/types";

export const node = (id: string): { kind: string; name: string } => {
  const [kind, name] = [id.slice(0, id.indexOf(":")), id.slice(id.indexOf(":") + 1)];
  const kinds: Record<string, string> = {
    user: "Person", sa: "Service account", role: "IAM role", push: "Branch push", main: "Merge to main", sign: "Signature",
  };
  return { kind: kinds[kind] ?? kind, name };
};

export interface Group { starts: string[]; route: Route }

/** Routes that differ only in who begins them are one finding. */
export function group(routes: Route[]): Group[] {
  const found = new Map<string, Group>();
  for (const route of routes) {
    const key = node(route.start).kind + route.hops.map((h) => `${h.to}|${h.how}`).join(">");
    const same = found.get(key);
    if (same) same.starts.push(route.start);
    else found.set(key, { starts: [route.start], route });
  }
  return [...found.values()];
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function headline(r: Review): { word: string; lines: string[] } {
  const lines: string[] = [];
  if (r.newRoutes.length) {
    const keys = [...new Set(r.newRoutes.map((n) => node(n.hops[n.hops.length - 1].to).name))].join(", ");
    const silent = r.newRoutes.filter((n) => !n.seen).length;
    lines.push(`After this merges, ${count(r.newRoutes.length, "identity", "identities")} could each sign with ${keys} alone.`);
    lines.push(
      silent === 0 ? "A rule would page on at least one step of every new route."
      : silent === r.newRoutes.length ? "Nothing would page on any step of any new route."
      : `Nothing would page on ${silent} of those routes.`,
    );
  }
  if (r.blinded.length) lines.push(`It silences ${r.blinded.map((b) => b.ruleId).join(", ")} on a route that is open today (${node(r.blinded[0].start).name}).`);
  for (const c of r.broken) lines.push(`It breaks something that works today: ${c.label}.`);
  for (const c of r.unmet) lines.push(`It does not do what it is for: ${c.label}.`);
  if (r.verdict === "hold") lines.push("Part of this change is not evaluated, so it is not cleared. See the list below.");
  if (r.verdict === "approve") lines.push("No new way for one identity to sign alone, and no rule goes quiet.");
  const word = { block: "Block", hold: "Needs a person", approve: "Approve" }[r.verdict];
  return { word, lines };
}
