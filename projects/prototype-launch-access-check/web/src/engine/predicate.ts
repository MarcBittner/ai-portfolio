import { q, rel } from "./inspect";
import type { OwnerLink, Rule, Scope } from "./types";

/** The agreement as a condition on a row. `user` is SQL for the person's id. Used to work out who should get what, apart from any rule in the database. */
export function ownCondition(link: OwnerLink, alias: string, user: string, depth = 0): string {
  const [step, ...rest] = link.steps;
  if (!step) return `${alias}.${q(link.owner)} = ${user}`;
  const p = `p${depth}`;
  return `${alias}.${q(step.column)} in (select ${p}.${q(step.key)} from ${rel(step.table)} ${p} where ${ownCondition({ steps: rest, owner: link.owner }, p, user, depth + 1)})`;
}

export function condition(rule: Rule, scopes: Scope[], alias: string, user: string | null): string {
  const parts = scopes.map((s) => {
    if (s === "all") return "true";
    if (s === "flagged") return rule.flag ? `${alias}.${q(rule.flag)}` : "false";
    return rule.link && user ? ownCondition(rule.link, alias, user) : "false";
  });
  return `coalesce(${parts.length ? parts.join(" or ") : "false"}, false)`;
}
