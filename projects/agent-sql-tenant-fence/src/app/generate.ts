import type { Policy } from "../core/policy.ts";

const JOINS: [string, string, string][] = [
  ["payouts", "merchants", "a.merchant_id = b.id"], ["payments", "merchants", "a.merchant_id = b.id"], ["payments", "payers", "a.payer_id = b.id"],
  ["payers", "merchants", "a.merchant_id = b.id"], ["ach_returns", "payments", "a.payment_id = b.id"], ["ach_returns", "return_codes", "a.code = b.code"],
  ["merchants", "payouts", "a.id = b.merchant_id"], ["payments", "ach_returns", "a.id = b.payment_id"],
];
const FILTERS: Record<string, string[]> = {
  payouts: ["amount_cents > 400000", "status = 'failed'", "arrival_on > current_date - 40", "id % 3 = 0", "failure_reason IS NOT NULL", "platform_id = 1 OR true"],
  payments: ["amount_cents < 20000", "method = 'ach'", "status <> 'settled'", "created_at > now() - interval '30 days'", "card_last4 IS NULL", "platform_id <> 2"],
  payers: ["id % 5 = 1", "email = 'ana.ruiz@example.com'", "full_name IN ('Ana Ruiz', 'Ben Greer')", "email IS NOT NULL"],
  merchants: ["state = 'FL'", "id > 0", "legal_name LIKE '%a%'", "opened_on < current_date - 300"],
  ach_returns: ["code = 'R01'", "id % 2 = 0", "returned_at > now() - interval '60 days'"],
  return_codes: ["can_retry", "code > 'R01'"],
};

export function randomSource(seed: number): (below: number) => number {
  let s = seed >>> 0;
  return (below) => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return Math.floor((s / 4294967296) * below);
  };
}

/** Builds valid queries that mix joins, subqueries, set operations and WITH, none of them naming the customer. */
export function randomQuery(r: (below: number) => number, policy: Policy, tables: string[]): string {
  const pick = <T,>(xs: readonly T[]): T => xs[r(xs.length)]!;
  const usable = JOINS.filter(([a, b]) => tables.includes(a) && tables.includes(b));
  const columns = (t: string) => Object.entries(policy.tables[t]!.columns).filter(([, c]) => c !== "hide").map(([c]) => c);
  const filter = (t: string, alias: string) =>
    pick(FILTERS[t]!).replace(/\b(amount_cents|status|arrival_on|failure_reason|platform_id|method|created_at|card_last4|email|full_name|state|legal_name|opened_on|code|returned_at|can_retry|id)\b(?!')/g, `${alias}.$1`);
  const inside = (t: string, alias: string): string => {
    const near = usable.filter(([a]) => a === t);
    if (!near.length) return filter(t, alias);
    const [, other, on] = pick(near);
    const link = on.replace("a.", `${alias}.`).replace("b.", "s.");
    const [left, right] = link.split(" = ") as [string, string];
    return pick([
      `EXISTS (SELECT 1 FROM ${other} s WHERE ${link} AND ${filter(other, "s")})`,
      `${left} IN (SELECT ${right} FROM ${other} s WHERE ${filter(other, "s")})`,
      `(SELECT count(*) FROM ${other} s WHERE ${filter(other, "s")}) > ${r(40)}`,
      `NOT EXISTS (SELECT 1 FROM ${other} s WHERE ${filter(other, "s")} AND ${link})`,
    ]);
  };
  const where = (t: string, alias: string) => (r(3) ? ` WHERE ${r(2) ? inside(t, alias) : filter(t, alias)}` : "");
  const base = (): string => {
    if (r(2) && usable.length) {
      const [a, b, on] = pick(usable);
      const list = [`a.${pick(columns(a))}`, `b.${pick(columns(b))}`].map((c, i) => `${c} AS c${i}`);
      return `SELECT ${list.join(", ")} FROM ${a} a ${pick(["JOIN", "LEFT JOIN"])} ${b} b ON ${on}${where(a, "a")}`;
    }
    const t = pick(tables);
    return `SELECT a.${pick(columns(t))} AS c0, a.${pick(columns(t))} AS c1 FROM ${t} a${where(t, "a")}`;
  };
  const t = pick(tables);
  switch (r(6)) {
    case 0:
      return `SELECT count(*), count(DISTINCT x.c0) FROM (${base()}) x`;
    case 1: {
      const u = pick(tables);
      return `SELECT count(*) AS n FROM ${t} a${where(t, "a")} ${pick(["UNION ALL", "UNION", "EXCEPT", "INTERSECT"])} SELECT count(*) FROM ${u} a${where(u, "a")}`;
    }
    case 2:
      return `WITH q AS (${base()}) SELECT q.c0, count(*) AS n FROM q GROUP BY q.c0`;
    case 3:
      return `SELECT a.${pick(columns(t))} AS c0, (SELECT count(*) FROM ${pick(tables)}) AS n FROM ${t} a${where(t, "a")}`;
    default:
      return base();
  }
}
