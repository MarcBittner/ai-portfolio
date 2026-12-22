import type { PGlite } from "@electric-sql/pglite";
import { TENANTS, type Tenant } from "./data.ts";
import { asTenant, createDb } from "./db.ts";
import { sign, verify, ISSUER, AUDIENCE, type Claims } from "./jwt.ts";
import { Lake } from "./lake.ts";
import { legacyPrice } from "./legacy.ts";
import { handler, type PriceEvent } from "./publish.ts";
import { PriceTable } from "./store.ts";

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export type Port = "draft" | "faithful";
export type Route = "legacy" | "shadow" | "new";
type Flags = [boolean, boolean, boolean, boolean];

const RULES = [
  "fuel price ends in 9/10 of a cent",
  ".NET rounds half to even",
  "SQL Server matches SKUs without case",
  "a store override of 0 means no override",
];
const flagsFor = (port: Port): Flags => (port === "faithful" ? [true, true, true, true] : [false, false, false, false]);
const DAY = "2026-01-15";

export class Platform {
  private db: PGlite;
  private secret: string;
  private routes = new Map<string, { route: Route; port: Port }>();
  private table = new PriceTable();
  private lake = new Lake();
  private delivered: PriceEvent[] = [];
  private legacyStore = new Map(TENANTS.map((t) => [t.id, t.overrides.map((o) => ({ ...o }))]));

  private constructor(db: PGlite, secret: string) {
    this.db = db;
    this.secret = secret;
  }

  static async create(secret: string) {
    return new Platform(await createDb(), secret);
  }

  mint(tenant: string) {
    this.tenant(tenant);
    const claims: Claims = { iss: ISSUER, aud: AUDIENCE, sub: `pricing@${tenant}`, tenant, scope: "prices:write", exp: Math.floor(Date.now() / 1000) + 1800 };
    return { token: sign(claims, this.secret), claims };
  }

  authenticate(header: string | undefined): string {
    if (!header?.startsWith("Bearer ")) throw new HttpError(401, "missing bearer token");
    const v = verify(header.slice(7), this.secret, Math.floor(Date.now() / 1000));
    if (!v.ok) throw new HttpError(401, v.reason);
    return v.claims.tenant;
  }

  private tenant(id: string): Tenant {
    const t = TENANTS.find((x) => x.id === id);
    if (!t) throw new HttpError(404, "unknown tenant");
    return t;
  }

  private async cloudPrices(tenant: string, store: string, flags: Flags) {
    const r = await asTenant(this.db, tenant, (tx) =>
      tx.query<{ sku: string; price_mills: number }>("select * from price_book($1,$2,$3,$4,$5)", [store, ...flags]),
    );
    return new Map(r.rows.map((x) => [x.sku, x.price_mills]));
  }

  private legacyPrices(t: Tenant, store: string) {
    return new Map(t.items.map((i) => [i.sku, legacyPrice(i, this.legacyStore.get(t.id)!.find((o) => o.store === store && o.sku === i.sku), t.promos)]));
  }

  async parity(tenant: string, port: Port) {
    const t = this.tenant(tenant);
    const diffs: { store: string; sku: string; legacyMills: number; cloudMills: number; rule: string }[] = [];
    let compared = 0;
    for (const store of t.stores) {
      const legacy = this.legacyPrices(t, store);
      const cloud = await this.cloudPrices(tenant, store, flagsFor(port));
      // Fix one rule at a time to name the cause of each difference.
      const fixed: Map<string, number>[] = [];
      if (port === "draft") {
        for (let n = 0; n < RULES.length; n++) fixed.push(await this.cloudPrices(tenant, store, flagsFor(port).map((f, k) => f || k === n) as Flags));
      }
      for (const [sku, want] of legacy) {
        compared++;
        const got = cloud.get(sku)!;
        if (got === want) continue;
        const causes = RULES.filter((_, n) => fixed[n]?.get(sku) !== got);
        diffs.push({ store, sku, legacyMills: want, cloudMills: got, rule: causes.join("; ") || "unexplained" });
      }
    }
    return { port, compared, diffs };
  }

  routeOf(tenant: string) {
    return this.routes.get(tenant) ?? { route: "legacy" as Route, port: "draft" as Port };
  }

  // Strangler route per tenant: legacy -> shadow -> new. Forward steps need zero differences; rollback is always allowed.
  async setRoute(tenant: string, route: Route, port: Port) {
    const now = this.routeOf(tenant).route;
    if (route !== "legacy") {
      if (route === "new" && now !== "shadow") throw new HttpError(409, "run in shadow before serving from the new platform");
      const { diffs } = await this.parity(tenant, port);
      if (diffs.length) throw new HttpError(409, `cutover refused: ${diffs.length} prices differ from the legacy system`);
    }
    this.routes.set(tenant, { route, port });
    return { tenant, route, port };
  }

  // The shared price API. Which system answers is the tenant's route.
  async prices(tenant: string, store: string) {
    const t = this.tenant(tenant);
    if (!t.stores.includes(store)) throw new HttpError(404, "no such store");
    const { route, port } = this.routeOf(tenant);
    const map = route === "new" ? await this.cloudPrices(tenant, store, flagsFor(port)) : this.legacyPrices(t, store);
    return { tenant, store, servedBy: route === "new" ? "cloud platform" : "legacy", route, prices: Object.fromEntries(map) };
  }

  // Dual write until cutover: the legacy system gets every change too. The new platform commits it with its event (outbox).
  async changePrice(tenant: string, store: string, sku: string, mills: number) {
    const t = this.tenant(tenant);
    if (!t.stores.includes(store)) throw new HttpError(404, "no such store");
    if (!t.items.some((i) => i.sku === sku && i.kind === "shop")) throw new HttpError(400, "sku must be a shop item");
    if (!Number.isInteger(mills) || mills <= 0 || mills > 1_000_000 || mills % 10) throw new HttpError(400, "priceMills must be whole cents, in mills");
    const event = await asTenant(this.db, tenant, async (tx) => {
      await tx.query(
        "insert into store_prices values($1,$2,$3,$4) on conflict (tenant,store,sku) do update set override_mills = excluded.override_mills",
        [tenant, store, sku, mills],
      );
      const r = await tx.query<PriceEvent>(
        `insert into outbox(tenant,store,sku,price_mills,version)
         values($1,$2,$3,$4,(select coalesce(max(version),0)+1 from outbox where tenant=$1 and store=$2 and sku=$3)) returning seq, store, sku, price_mills, version`,
        [tenant, store, sku, mills],
      );
      return r.rows[0];
    });
    const legacy = this.legacyStore.get(tenant)!;
    const old = legacy.find((o) => o.store === store && o.sku === sku);
    if (old) old.overrideMills = mills;
    else legacy.push({ store, sku, overrideMills: mills });
    return event;
  }

  async publish(tenant: string, redeliver: boolean) {
    const fresh = await asTenant(this.db, tenant, async (tx) => {
      const r = await tx.query<PriceEvent>("select seq, tenant, store, sku, price_mills, version from outbox where not published order by seq");
      await tx.exec("update outbox set published = true where not published");
      return r.rows;
    });
    const records = redeliver ? this.delivered.filter((e) => e.tenant === tenant) : fresh;
    this.delivered.push(...fresh);
    const results = handler({ records }, this.table);
    const t = this.tenant(tenant);
    return { results, table: t.stores.flatMap((s) => this.table.query(`TENANT#${tenant}#STORE#${s}`)) };
  }

  async exportToLake(tenant: string) {
    const t = this.tenant(tenant);
    const rows = [];
    for (const store of t.stores) {
      for (const [sku, price_mills] of await this.cloudPrices(tenant, store, flagsFor("faithful"))) rows.push({ store, sku, price_mills });
    }
    const object = this.lake.write(tenant, DAY, rows);
    const back = await this.lake.read(object.key);
    const sum = (x: { price_mills: number }[]) => x.reduce((a, r) => a + r.price_mills, 0);
    return { ...object, rowsWritten: rows.length, rowsRead: back.length, sumWritten: sum(rows), sumRead: sum(back), sample: back.slice(0, 3) };
  }

  async isolation(tenant: string) {
    const other = TENANTS.find((t) => t.id !== tenant)!;
    const count = async (sql: string) => Number((await asTenant(this.db, tenant, (tx) => tx.query<{ n: number }>(sql, [other.id]))).rows[0].n);
    const leak = await count("select count(*)::int as n from items where tenant = $1");
    let write = "allowed";
    try {
      await asTenant(this.db, tenant, (tx) => tx.query("insert into promos values($1,'CHIPS',99)", [other.id]));
    } catch {
      write = "refused by row-level security";
    }
    const token = this.mint(tenant).token.split(".");
    token[1] = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(token[1], "base64url").toString()), tenant: other.id })).toString("base64url");
    const forged = verify(token.join("."), this.secret, Math.floor(Date.now() / 1000));
    return [
      { check: `read ${other.id} rows with a ${tenant} session`, expected: "0 rows", actual: `${leak} rows`, pass: leak === 0 },
      { check: `write a ${other.id} promo with a ${tenant} session`, expected: "refused", actual: write, pass: write !== "allowed" },
      { check: "edit the tenant claim inside a token", expected: "bad signature", actual: forged.ok ? "accepted" : forged.reason, pass: !forged.ok },
    ];
  }
}
