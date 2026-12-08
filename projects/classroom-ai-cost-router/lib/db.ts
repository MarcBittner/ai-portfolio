import { PGlite } from "@electric-sql/pglite";
import { FEATURES, MODELS } from "./catalog";
import { DEFAULTS, price, route } from "./router";

export const DISTRICTS = ["maple-unified", "cedar-county"] as const;

export const SCHEMA = `
create table usage (
  district_id text not null,
  feature text not null,
  requests bigint not null,
  cost_usd numeric(12,4) not null
);
alter table usage enable row level security;
create policy district_isolation on usage
  using (district_id = current_setting('app.district_id', true))
  with check (district_id = current_setting('app.district_id', true));
create role app_user nologin;
grant select, insert on usage to app_user;
`;

let ready: Promise<PGlite> | null = null;

async function open(): Promise<PGlite> {
  const db = new PGlite();
  await db.exec(SCHEMA);
  const shares = [0.0011, 0.0004];
  for (const [i, d] of DISTRICTS.entries())
    for (const f of FEATURES) {
      const r = route(f, DEFAULTS);
      await db.query("insert into usage values ($1,$2,$3,$4)", [d, f.id, Math.round(r.requests * shares[i]), r.cost * shares[i]]);
    }
  return db;
}

const db = () => (ready ??= open());

/** Runs one statement as the unprivileged role, scoped to a district for this transaction only. */
export async function asDistrict<T>(district: string, sql: string, params: unknown[] = []): Promise<T[]> {
  return (await db()).transaction(async (tx) => {
    await tx.query("select set_config('app.district_id', $1, true)", [district]);
    await tx.exec("set local role app_user");
    return (await tx.query<T>(sql, params)).rows;
  });
}

export async function meter(district: string, feature: string, modelId: string, inTok: number, outTok: number) {
  const m = MODELS.find((x) => x.id === modelId)!;
  await asDistrict(district, "insert into usage values ($1,$2,1,$3)", [district, feature, price(m, inTok, outTok)]);
}

export async function isolationReport(district: string) {
  const other = DISTRICTS.find((d) => d !== district) ?? DISTRICTS[0];
  const rows = await asDistrict<{ district_id: string; feature: string; requests: number; cost_usd: string }>(
    district,
    "select district_id, feature, sum(requests)::int as requests, round(sum(cost_usd),2)::text as cost_usd from usage group by 1,2 order by 2",
  );
  const stolen = await asDistrict(district, "select * from usage where district_id = $1", [other]);
  let write = "allowed";
  try {
    await asDistrict(district, "insert into usage values ($1,'quiz',1,0)", [other]);
  } catch (e) {
    write = e instanceof Error ? e.message : "denied";
  }
  const anonymous = await asDistrict("", "select * from usage");
  return {
    rows,
    attacks: [
      { sql: `select * from usage where district_id = '${other}'`, result: `${stolen.length} rows`, held: stolen.length === 0 },
      { sql: `insert into usage values ('${other}', ...)`, result: write, held: write !== "allowed" },
      { sql: "select * from usage  -- no district set", result: `${anonymous.length} rows`, held: anonymous.length === 0 },
    ],
  };
}
