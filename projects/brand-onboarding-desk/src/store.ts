import type pg from "pg";
import { AdsStub, CAMPAIGNS, PRODUCTS, RateLimited, ShopStub } from "./connectors.js";
import { actions, fromSearch, fromSocial, judge, parseOrder, usd, utmCampaign, type CampaignFacts, type SpendRow } from "./domain.js";

export class Conflict extends Error {}

export class Store {
  shop: ShopStub;
  ads: AdsStub;

  constructor(readonly pool: pg.Pool, private readonly now: () => number = Date.now) {
    this.shop = new ShopStub(now);
    this.ads = new AdsStub(now);
  }

  async tx<T>(work: (db: pg.PoolClient) => Promise<T>): Promise<T> {
    const db = await this.pool.connect();
    try {
      await db.query("BEGIN");
      const out = await work(db);
      await db.query("COMMIT");
      return out;
    } catch (err) {
      await db.query("ROLLBACK");
      throw err;
    } finally {
      db.release();
    }
  }

  async reset(schema: string) {
    this.shop = new ShopStub(this.now);
    this.ads = new AdsStub(this.now);
    await this.tx(async (db) => {
      await db.query(schema);
      for (const p of PRODUCTS) {
        await db.query("INSERT INTO products VALUES ($1,$2,$3,$4,$5)", [p.id, p.title, p.priceCents, p.costCents, p.stock]);
      }
    });
  }

  private log(db: pg.Pool | pg.PoolClient, text: string) {
    return db.query("INSERT INTO activity (text) VALUES ($1)", [text]);
  }

  /** Each page and its cursor commit together, so a stopped import resumes where it left off. */
  async syncShop(wait = (ms: number) => new Promise<void>((r) => setTimeout(r, ms))) {
    const state = (await this.pool.query("SELECT cursor, done FROM sync_state WHERE source = 'shopify'")).rows[0];
    let cursor: string | null = state && !state.done ? state.cursor : null;
    let read = 0, added = 0, retries = 0;
    for (;;) {
      let page;
      try {
        page = await this.shop.orders(cursor);
      } catch (err) {
        if (!(err instanceof RateLimited) || retries >= 5) throw err;
        retries++;
        await wait(err.retryAfterMs);
        continue;
      }
      const next: string | null = page.next;
      await this.tx(async (db) => {
        for (const raw of page.orders) {
          const o = parseOrder(raw);
          const res = await db.query(
            `INSERT INTO orders (id, customer_id, placed_at, total_cents, cost_cents, utm_campaign)
             SELECT $1,$2,$3,$4, sum(p.cost_cents * l.quantity), $5
             FROM jsonb_to_recordset($6::jsonb) AS l("productId" text, quantity int) JOIN products p ON p.id = l."productId"
             ON CONFLICT (id) DO NOTHING`,
            [o.id, o.customerId, o.placedAt, o.totalCents, o.utm, JSON.stringify(o.lines)],
          );
          added += res.rowCount ?? 0;
        }
        await db.query(
          `INSERT INTO sync_state (source, cursor, done, retries) VALUES ('shopify', $1, $2, $3)
           ON CONFLICT (source) DO UPDATE SET cursor = $1, done = $2, retries = $3`,
          [next, next === null, retries],
        );
      });
      read += page.orders.length;
      if (next === null) break;
      cursor = next;
    }
    await this.log(this.pool, `Shopify import: read ${read} orders, ${added} new, ${retries} rate-limit ${retries === 1 ? "retry" : "retries"}.`);
    return { read, added, retries };
  }

  async syncAds() {
    const rows: SpendRow[] = [...(await this.ads.social()).map(fromSocial), ...(await this.ads.search()).map(fromSearch)];
    let added = 0, restated = 0;
    await this.tx(async (db) => {
      for (const c of CAMPAIGNS) {
        const first = rows.find((r) => r.platform === c.platform && r.campaignId === c.id);
        if (!first) continue;
        await db.query(
          `INSERT INTO ad_campaigns (platform, id, name, link_url, product_id, status) VALUES ($1,$2,$3,$4,$5,$6)
           ON CONFLICT (platform, id) DO UPDATE SET name = $3, link_url = $4, status = $6`,
          [c.platform, c.id, first.name, first.linkUrl, c.productId, this.ads.status(c.id)],
        );
      }
      for (const r of rows) {
        const res = await db.query(
          `INSERT INTO ad_spend VALUES ($1,$2,$3,$4)
           ON CONFLICT (platform, campaign_id, day) DO UPDATE SET cents = $4 WHERE ad_spend.cents <> $4
           RETURNING (xmax = 0) AS inserted`,
          [r.platform, r.campaignId, r.day, r.cents],
        );
        if (res.rows[0]) res.rows[0].inserted ? added++ : restated++;
      }
      await db.query("INSERT INTO sync_state (source, done) VALUES ('ads', true) ON CONFLICT (source) DO NOTHING");
      await this.log(db, `Ad import: read ${rows.length} campaign days, ${added} new, ${restated} restated by the platform.`);
    });
    return { read: rows.length, added, restated };
  }

  async overview() {
    const db = this.pool;
    const synced = new Set((await db.query("SELECT source FROM sync_state WHERE done")).rows.map((r) => r.source));
    const connected = { shopify: synced.has("shopify"), ads: synced.has("ads") };
    const drafts = (await db.query("SELECT id, audience, message FROM drafts ORDER BY id")).rows as { id: number; audience: number; message: string }[];
    const activity = (await db.query("SELECT text FROM activity ORDER BY id DESC LIMIT 6")).rows.map((r) => r.text as string);
    const store = (await db.query(
      `SELECT count(*)::int AS orders, coalesce(sum(total_cents),0)::int AS "salesCents",
         count(*) FILTER (WHERE utm_campaign IS NULL)::int AS untagged
       FROM orders WHERE placed_at > now() - interval '31 days'`,
    )).rows[0] as { orders: number; salesCents: number; untagged: number };
    const ready = connected.shopify && connected.ads;
    if (!ready) return { connected, drafts, activity, store, report: null };

    const facts = (await db.query(
      `SELECT c.platform, c.id, c.name, c.status, c.link_url AS "linkUrl", c.tagged_at IS NOT NULL AS tagged, p.title AS product, p.stock,
         (SELECT coalesce(sum(cents),0)::int FROM ad_spend s WHERE s.platform = c.platform AND s.campaign_id = c.id) AS "spendCents"
       FROM ad_campaigns c JOIN products p ON p.id = c.product_id ORDER BY c.platform DESC, c.id`,
    )).rows as CampaignFacts[];
    const firsts = (await db.query(
      `SELECT utm_campaign AS utm, count(*)::int AS n, sum(profit)::int AS profit FROM (
         SELECT DISTINCT ON (customer_id) placed_at, utm_campaign, total_cents - cost_cents AS profit
         FROM orders ORDER BY customer_id, placed_at, id) f
       WHERE placed_at > now() - interval '31 days' AND utm_campaign IS NOT NULL GROUP BY utm_campaign`,
    )).rows as { utm: string; n: number; profit: number }[];
    const campaigns = facts.map((c) => {
      const match = firsts.find((f) => f.utm === utmCampaign(c.linkUrl));
      return judge({ ...c, newCustomers: match?.n ?? 0, firstProfitCents: match?.profit ?? 0 });
    });
    const lapsed = await this.lapsed();
    return { connected, drafts, activity, store, report: { campaigns, actions: actions(campaigns, lapsed, drafts.length > 0) } };
  }

  private async lapsed() {
    const res = await this.pool.query(
      `SELECT count(*)::int AS n FROM (SELECT customer_id FROM orders GROUP BY customer_id
       HAVING max(placed_at) <= now() - interval '45 days' AND max(placed_at) > now() - interval '90 days') l`,
    );
    return res.rows[0].n as number;
  }

  /** Writes to the platform first and records only what the platform confirmed. */
  async apply(id: string) {
    const action = (await this.overview()).report?.actions.find((a) => a.id === id);
    if (!action) throw new Conflict("That action is no longer open");
    if (action.kind === "winback") {
      const audience = await this.lapsed();
      await this.pool.query("INSERT INTO drafts (audience, message) VALUES ($1,$2)", [
        audience, "It has been a while. Here is free shipping on your next Juniper Loft order.",
      ]);
      await this.log(this.pool, `Win-back draft created for ${audience} customers. Nothing was sent.`);
      return;
    }
    const campaign = (await this.pool.query("SELECT name, link_url, product_id, platform FROM ad_campaigns WHERE id = $1", [id])).rows[0];
    if (action.kind === "pause") {
      const out = await this.ads.pause(id);
      await this.pool.query("UPDATE ad_campaigns SET status = $2 WHERE id = $1", [id, out.status.toLowerCase()]);
      const spend = (await this.pool.query("SELECT sum(cents)::int AS c FROM ad_spend WHERE campaign_id = $1", [id])).rows[0].c;
      await this.log(this.pool, `Paused “${campaign.name}” on the ad platform. It had spent ${usd(spend)} in 30 days.`);
    } else {
      const url = new URL(campaign.link_url);
      url.searchParams.set("utm_campaign", `${campaign.platform}-${id.toLowerCase()}`);
      const out = await this.ads.setUrl(id, url.toString());
      await this.pool.query("UPDATE ad_campaigns SET link_url = $2, tagged_at = now() WHERE id = $1", [id, out.url]);
      await this.log(this.pool, `Added a tracking tag to “${campaign.name}”. Orders from now on can be credited to it.`);
    }
  }
}
