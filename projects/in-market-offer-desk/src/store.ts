import { readFileSync } from "node:fs";
import pg from "pg";
import { buildAudience, buildReport, fraction, offerMessage, offerRate, baseRate, type Outcome } from "./domain.js";
import { orderPayload, type Order } from "./shopify.js";
import { seed } from "./seed.js";
import { CATEGORIES, type CampaignInput, type Candidate, type Channel } from "./types.js";

const schema = readFileSync(new URL("./schema.sql", import.meta.url), "utf8");

// Intent per shopper and category: each signal is weighted by how close it is to buying and halves every three days.
const CANDIDATES = `
WITH signals AS (
  SELECT e.shopper_id, e.product_id,
         sum(CASE e.kind WHEN 'checkout' THEN 30 WHEN 'cart' THEN 20 WHEN 'compare' THEN 12 ELSE 5 END
             * power(0.5, extract(epoch FROM now() - e.at) / 259200)) AS points
  FROM events e JOIN products p ON p.id = e.product_id
  WHERE p.category = $1
  GROUP BY 1, 2
), ranked AS (
  SELECT shopper_id, product_id,
         sum(points) OVER (PARTITION BY shopper_id) AS total,
         row_number() OVER (PARTITION BY shopper_id ORDER BY points DESC, product_id) AS rn
  FROM signals
)
SELECT s.id AS "shopperId", s.name, least(round(r.total), 100)::int AS score, p.name AS "topProduct",
       p.price_usd::float8 AS "priceUsd", s.opted_in AS "optedIn",
       (SELECT floor(extract(epoch FROM now() - max(o.at)) / 86400)::int FROM orders o WHERE o.shopper_id = s.id) AS "daysSincePurchase"
FROM ranked r JOIN shoppers s ON s.id = r.shopper_id JOIN products p ON p.id = r.product_id
WHERE r.rn = 1`;

export class Store {
  constructor(readonly pool: pg.Pool) {}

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

  reset() {
    return this.tx(async (db) => {
      await db.query("SELECT pg_advisory_xact_lock(1)");
      await db.query(schema);
      await seed(db);
    });
  }

  async candidates(category: string): Promise<Candidate[]> {
    return (await this.pool.query<Candidate>(CANDIDATES, [category])).rows;
  }

  async overview() {
    const categories = [];
    for (const category of CATEGORIES) {
      const list = await this.candidates(category);
      categories.push({
        category,
        browsing: list.length,
        warm: list.filter((c) => c.score >= 25 && c.score < 50).length,
        hot: list.filter((c) => c.score >= 50).length,
      });
    }
    const recent = await this.pool.query(
      `SELECT o.shopify_id::text AS id, s.name, o.total_usd::float8 AS total, o.campaign_id AS "campaignId"
       FROM orders o JOIN shoppers s ON s.id = o.shopper_id ORDER BY o.at DESC, o.shopify_id DESC LIMIT 5`,
    );
    const campaigns = await this.pool.query(
      `SELECT c.id, c.category, c.discount_pct AS "discountPct", c.simulated,
              count(*) FILTER (WHERE m.arm = 'offer')::int AS offered, count(*) FILTER (WHERE m.arm = 'holdout')::int AS held
       FROM campaigns c LEFT JOIN members m ON m.campaign_id = c.id GROUP BY c.id ORDER BY c.id DESC LIMIT 8`,
    );
    return { categories, orders: recent.rows, campaigns: campaigns.rows };
  }

  async preview(input: CampaignInput) {
    const { members, forecast } = buildAudience(await this.candidates(input.category), input);
    const offered = members.filter((m) => m.arm === "offer");
    const samples = input.channels.flatMap((ch) => {
      const m = offered.find((x) => x.channel === ch);
      return m ? [{ channel: ch, shopper: m.name, score: m.score, message: offerMessage(m, input.discountPct) }] : [];
    });
    return { forecast, samples, members };
  }

  async launch(input: CampaignInput): Promise<number> {
    const { members } = await this.preview(input);
    if (!members.some((m) => m.arm === "offer")) throw new Error("No shopper matches these settings, so there is nothing to launch");
    return this.tx(async (db) => {
      const { rows } = await db.query<{ id: number }>(
        "INSERT INTO campaigns (category, discount_pct, settings) VALUES ($1,$2,$3) RETURNING id",
        [input.category, input.discountPct, JSON.stringify(input)],
      );
      const id = rows[0]!.id;
      await db.query(
        `INSERT INTO members SELECT $1, * FROM jsonb_to_recordset($2)
         AS t("shopperId" int, arm text, channel text, score int, "priceUsd" numeric, message text)`,
        [id, JSON.stringify(members.map((m) => ({ ...m, message: m.arm === "offer" ? offerMessage(m, input.discountPct) : null })))],
      );
      return id;
    });
  }

  /** Returns false when Shopify redelivers a webhook or an order that is already stored. */
  recordOrder(webhookId: string, order: Order): Promise<boolean> {
    return this.tx(async (db) => {
      const first = await db.query("INSERT INTO deliveries (webhook_id) VALUES ($1) ON CONFLICT DO NOTHING", [webhookId]);
      if (!first.rowCount) return false;
      // A discount code only counts for a shopper the campaign actually offered it to.
      const stored = await db.query(
        `INSERT INTO orders (shopify_id, shopper_id, campaign_id, total_usd, discount_usd)
         VALUES ($1, $2, (SELECT campaign_id FROM members WHERE campaign_id = $3 AND shopper_id = $2 AND arm = 'offer'), $4, $5)
         ON CONFLICT (shopify_id) DO NOTHING`,
        [order.id, order.shopperId, order.campaignId, order.totalUsd, order.discountUsd],
      );
      return Boolean(stored.rowCount);
    });
  }

  async simulatedOrders(campaignId: number): Promise<{ webhookId: string; payload: unknown }[] | null> {
    const claimed = await this.pool.query<{ discount_pct: number }>(
      "UPDATE campaigns SET simulated = true WHERE id = $1 AND NOT simulated RETURNING discount_pct",
      [campaignId],
    );
    const pct = claimed.rows[0]?.discount_pct;
    if (pct === undefined) return null;
    const members = await this.pool.query<{ shopper_id: number; arm: "offer" | "holdout"; score: number; price: number }>(
      "SELECT shopper_id, arm, score, price_usd::float8 AS price FROM members WHERE campaign_id = $1 ORDER BY shopper_id",
      [campaignId],
    );
    return members.rows
      .filter((m) => fraction(`buy:${m.shopper_id}`) < (m.arm === "offer" ? offerRate(m.score, pct) : baseRate(m.score)))
      .map((m) => {
        const discountUsd = m.arm === "offer" ? (m.price * pct) / 100 : 0;
        const id = campaignId * 100000 + m.shopper_id;
        return {
          webhookId: `sim-${id}`,
          payload: orderPayload({ id, shopperId: m.shopper_id, totalUsd: m.price - discountUsd, discountUsd, campaignId: m.arm === "offer" ? campaignId : null }),
        };
      });
  }

  async report(campaignId: number) {
    const campaign = await this.pool.query<{ simulated: boolean }>("SELECT simulated FROM campaigns WHERE id = $1", [campaignId]);
    if (!campaign.rows[0]) return null;
    const rows = await this.pool.query<Outcome>(
      `SELECT m.arm, m.channel::text AS channel, sum(o.total_usd)::float8 AS "revenueUsd", coalesce(sum(o.discount_usd), 0)::float8 AS "discountUsd"
       FROM members m JOIN campaigns c ON c.id = m.campaign_id
       LEFT JOIN orders o ON o.shopper_id = m.shopper_id AND o.at >= c.launched_at
            AND (o.campaign_id = c.id OR o.campaign_id IS NULL)
       WHERE m.campaign_id = $1 GROUP BY m.shopper_id, m.arm, m.channel`,
      [campaignId],
    );
    const messages = await this.pool.query<{ shopper: string; channel: Channel; score: number; message: string }>(
      `SELECT s.name AS shopper, m.channel, m.score, m.message FROM members m JOIN shoppers s ON s.id = m.shopper_id
       WHERE m.campaign_id = $1 AND m.arm = 'offer' ORDER BY m.score DESC, m.shopper_id LIMIT 5`,
      [campaignId],
    );
    return { simulated: campaign.rows[0].simulated, report: buildReport(rows.rows), messages: messages.rows };
  }
}
