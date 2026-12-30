// The expected answer, computed from the raw rows without any of the SQL under test.

export type Rule = "revenue" | "balance" | "allocation" | "plan";
export type Case = { customer: string; rule: Rule; month: string };
export type Figures = Record<string, number>;
export type Data = {
  entity: { customer: string; id: string; currency: string; headcount: number }[];
  mapping: { customer: string; account: string; line: string; current: number }[];
  fx: { currency: string; month: string; avg: number; close: number }[];
  gl: { customer: string; entity: string; account: string; month: string; cents: number; partner: string | null }[];
  volume: { customer: string; entity: string; product: string; month: string; units: number }[];
  price: { customer: string; product: string; month: string; cents: number }[];
};

export const RULES: Rule[] = ["revenue", "balance", "allocation", "plan"];

const translate = (cents: number, rate: number): number => Math.floor((cents * rate + 500000) / 1000000);

function add(out: Figures, key: string, cents: number): void {
  out[key] = (out[key] ?? 0) + cents;
}

export function expected(data: Data, c: Case): Figures {
  const entities = data.entity.filter((e) => e.customer === c.customer);
  const fx = (entity: string) => {
    const currency = entities.find((e) => e.id === entity)!.currency;
    return data.fx.find((f) => f.currency === currency && f.month === c.month)!;
  };
  const lines = new Map(data.mapping.filter((m) => m.customer === c.customer && m.current === 1).map((m) => [m.account, m.line]));
  const rows = data.gl.filter((g) => g.customer === c.customer && g.month === c.month);
  const out: Figures = {};
  if (c.rule === "revenue" || c.rule === "balance") {
    const wanted = c.rule === "revenue" ? ["revenue", "cogs"] : ["cash", "inventory"];
    for (const g of rows) {
      const line = lines.get(g.account)!;
      if (!wanted.includes(line) || (c.rule === "revenue" && g.partner !== null)) continue;
      add(out, line, translate(g.cents, c.rule === "revenue" ? fx(g.entity).avg : fx(g.entity).close));
    }
  } else if (c.rule === "allocation") {
    let pool = 0;
    for (const g of rows) if (lines.get(g.account) === "pool") pool += translate(g.cents, fx(g.entity).avg);
    const heads = entities.reduce((n, e) => n + e.headcount, 0);
    const shares = entities.map((e) => ({ id: e.id, base: Math.floor((pool * e.headcount) / heads), rest: (pool * e.headcount) % heads }));
    let left = pool - shares.reduce((n, s) => n + s.base, 0);
    for (const s of [...shares].sort((a, b) => b.rest - a.rest || (a.id < b.id ? -1 : 1))) out[s.id] = s.base + (left-- > 0 ? 1 : 0);
  } else {
    for (const v of data.volume.filter((x) => x.customer === c.customer && x.month === c.month)) {
      const price = data.price
        .filter((p) => p.customer === c.customer && p.product === v.product && p.month <= c.month)
        .sort((a, b) => (a.month < b.month ? 1 : -1))[0]!;
      add(out, v.entity, translate(v.units * price.cents, fx(v.entity).avg));
    }
  }
  return out;
}
