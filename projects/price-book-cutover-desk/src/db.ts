import { PGlite } from "@electric-sql/pglite";
import { TENANTS } from "./data.ts";

export type Tx = Parameters<Parameters<PGlite["transaction"]>[0]>[0];

// The legacy rules rewritten in PostgreSQL. Each flag set to false is how a first-draft port gets it wrong.
const SCHEMA = `
create table items(tenant text, sku text, name text, kind text, zone_mills int, cost_mills int, margin_mills int, tax_mills int, primary key(tenant, sku));
create table store_prices(tenant text, store text, sku text, override_mills int, primary key(tenant, store, sku));
create table promos(tenant text, sku text, pct int, primary key(tenant, sku));
create table outbox(seq serial primary key, tenant text, store text, sku text, price_mills int, version int, published boolean default false);

create function half_even(n int, d int) returns int language sql immutable as $$
  select case when (n % d) * 2 > d or ((n % d) * 2 = d and (n / d) % 2 = 1) then n / d + 1 else n / d end $$;

create function price_book(p_store text, f_tenth boolean, f_even boolean, f_nocase boolean, f_zero boolean)
returns table(sku text, price_mills int) language sql stable as $$
  select i.sku,
    case when i.kind = 'fuel' then
      case when f_tenth then (i.cost_mills + i.margin_mills + i.tax_mills) / 10 * 10 + 9
           else (i.cost_mills + i.margin_mills + i.tax_mills + 5) / 10 * 10 end
    else
      case when f_even then half_even(b.base / 10 * (100 - coalesce(p.pct, 0)), 100) * 10
           else (b.base / 10 * (100 - coalesce(p.pct, 0)) + 50) / 100 * 10 end
    end
  from items i
  left join store_prices s on s.tenant = i.tenant and s.sku = i.sku and s.store = p_store
  left join promos p on p.tenant = i.tenant and case when f_nocase then lower(p.sku) = lower(i.sku) else p.sku = i.sku end
  cross join lateral (select coalesce(case when f_zero then nullif(s.override_mills, 0) else s.override_mills end, i.zone_mills) as base) b
  order by i.sku $$;

create role app;
grant select, insert, update on items, store_prices, promos, outbox to app;
grant usage on sequence outbox_seq_seq to app;
alter table items enable row level security;
alter table store_prices enable row level security;
alter table promos enable row level security;
alter table outbox enable row level security;
create policy t on items using (tenant = current_setting('app.tenant', true));
create policy t on store_prices using (tenant = current_setting('app.tenant', true));
create policy t on promos using (tenant = current_setting('app.tenant', true));
create policy t on outbox using (tenant = current_setting('app.tenant', true));
`;

export async function createDb(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  for (const t of TENANTS) {
    for (const i of t.items) {
      await db.query("insert into items values($1,$2,$3,$4,$5,$6,$7,$8)", [t.id, i.sku, i.name, i.kind, i.zoneMills, i.costMills, i.marginMills, i.taxMills]);
    }
    for (const o of t.overrides) await db.query("insert into store_prices values($1,$2,$3,$4)", [t.id, o.store, o.sku, o.overrideMills]);
    for (const p of t.promos) await db.query("insert into promos values($1,$2,$3)", [t.id, p.sku, p.pct]);
  }
  return db;
}

// Every tenant query runs as a role that row-level security applies to.
export function asTenant<T>(db: PGlite, tenant: string, run: (tx: Tx) => Promise<T>): Promise<T> {
  return db.transaction(async (tx) => {
    await tx.query("select set_config('app.tenant', $1, true)", [tenant]);
    await tx.exec("set local role app");
    return run(tx);
  }) as Promise<T>;
}
