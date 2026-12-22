import amqp from "amqplib";
import type pg from "pg";
import { CONTRACT_V1, validate, type Message } from "./contract.js";
import { FLEET, message } from "./fleet.js";
import { consume, deadQueue, declare, PoisonError, retryQueue, type Outcome } from "./lib/consumer.js";
import { save } from "./store.js";

export const SLO_TARGET = 0.99;
export const SLO_LAG_MS = 5000;
const MAX_ATTEMPTS = 5;
const RETRY_MS = 500;

/** The broker can take most of a minute to accept connections on a small machine. */
async function connect(url: string) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await amqp.connect(url);
    } catch (error) {
      if (attempt >= 120) throw error;
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
}

export async function start(pool: pg.Pool, amqpUrl: string, queue = "tracker.events") {
  const connection = await connect(amqpUrl);
  // Exit rather than limp on with a dead channel; the container restarts.
  connection.on("close", () => !closing && process.exit(1));
  let closing = false;
  const channel = await connection.createConfirmChannel();
  const deadChannel = await connection.createConfirmChannel();
  const counts: Record<Outcome | "published" | "stored" | "duplicate" | "late", number> = {
    published: 0, stored: 0, duplicate: 0, late: 0, handled: 0, retried: 0, poisoned: 0, exhausted: 0,
  };
  let outageUntil = 0;
  let step = 0;
  let sequence = 0;
  const run = Date.now().toString(36);

  await consume(channel, {
    queue,
    maxAttempts: MAX_ATTEMPTS,
    retryDelayMs: RETRY_MS,
    prefetch: 10,
    onOutcome: (o) => counts[o]++,
    handle: async (body, publishedAt) => {
      let m: unknown;
      try {
        m = JSON.parse(body.toString("utf8"));
      } catch {
        throw new PoisonError("payload is not valid JSON");
      }
      const errors = validate(CONTRACT_V1, m);
      if (errors.length) throw new PoisonError(`contract: ${errors.join(", ")}`);
      if (Date.now() < outageUntil) throw new Error("database write timed out (simulated outage)");
      counts[await save(pool, m as Message, Math.max(0, Date.now() - publishedAt))]++;
    },
  });

  await deadChannel.consume(deadQueue(queue), async (msg) => {
    if (!msg) return;
    const h = msg.properties.headers ?? {};
    try {
      await pool.query("INSERT INTO dead_letters (body, reason, poison, attempts) VALUES ($1,$2,$3,$4)", [
        msg.content.toString("utf8"), String(h["x-reason"] ?? "unknown"), Boolean(h["x-poison"]), Number(h["x-attempts"] ?? 1),
      ]);
      deadChannel.ack(msg);
    } catch {
      setTimeout(() => deadChannel.nack(msg, false, true), RETRY_MS);
    }
  });

  const publish = (body: string) => {
    counts.published++;
    channel.sendToQueue(queue, Buffer.from(body), { persistent: true, headers: { "x-published-at": Date.now() } });
  };

  return {
    counts,
    publish,
    outage(ms: number) {
      outageUntil = Date.now() + ms;
    },
    outageLeft: () => Math.max(0, outageUntil - Date.now()),
    /** One reading per machine, plus the three things real field trackers do: resend, arrive late, send garbage. */
    async sendTraffic() {
      step++;
      const now = Date.now();
      const batch = FLEET.map((u) => message(u, step, new Date(now), `${run}-${++sequence}`));
      batch.forEach((m) => publish(JSON.stringify(m)));
      publish(JSON.stringify(batch[0]));
      publish(JSON.stringify(batch[1]));
      publish(JSON.stringify(message(FLEET[2], step - 1, new Date(now - 45 * 60_000), `${run}-${++sequence}`)));
      publish(JSON.stringify({ ...message(FLEET[6], step, new Date(now), `${run}-${++sequence}`), engine_hours: "5,128 h" }));
      await channel.waitForConfirms();
    },
    async replay() {
      const { rows } = await pool.query("DELETE FROM dead_letters WHERE NOT poison RETURNING body");
      rows.forEach((r) => publish(r.body));
      await channel.waitForConfirms();
      return rows.length;
    },
    async reset() {
      outageUntil = 0;
      for (const q of [queue, retryQueue(queue), deadQueue(queue)]) await channel.purgeQueue(q);
      await pool.query("TRUNCATE events, latest, dead_letters RESTART IDENTITY");
      for (const key of Object.keys(counts) as (keyof typeof counts)[]) counts[key] = 0;
      step = 0;
      const seededAt = new Date(Date.now() - 60_000);
      for (const u of FLEET) await save(pool, message(u, 0, seededAt, `${run}-seed-${u.device}-${++sequence}`), 0);
    },
    async depth() {
      await declare(channel, queue, RETRY_MS);
      const [ready, waiting] = await Promise.all([channel.checkQueue(queue), channel.checkQueue(retryQueue(queue))]);
      return ready.messageCount + waiting.messageCount;
    },
    async close() {
      closing = true;
      await connection.close();
    },
  };
}

export type Pipeline = Awaited<ReturnType<typeof start>>;

export async function snapshot(pool: pg.Pool, pipeline: Pipeline) {
  const [latest, dead, lag, depth] = await Promise.all([
    pool.query("SELECT equipment_id, recorded_at, lat, lon, engine_hours::float, firmware FROM latest"),
    pool.query("SELECT id, body, reason, poison, attempts FROM dead_letters ORDER BY id DESC LIMIT 25"),
    pool.query(
      `SELECT count(*) FILTER (WHERE lag_ms <= $1)::int AS fast, count(*)::int AS total,
              coalesce(percentile_cont(0.95) WITHIN GROUP (ORDER BY lag_ms), 0)::int AS p95,
              (SELECT count(*)::int FROM dead_letters WHERE NOT poison) AS lost
       FROM events`,
      [SLO_LAG_MS],
    ),
    pipeline.depth(),
  ]);
  const { fast, total, p95, lost } = lag.rows[0];
  const valid = total + lost;
  const success = valid ? fast / valid : 1;
  const positions = new Map(latest.rows.map((r) => [r.equipment_id, r]));
  return {
    fleet: FLEET.map((u) => ({ equipment: u.equipment, name: u.name, site: u.site, ...positions.get(u.equipment) })),
    counts: { ...pipeline.counts },
    inFlight: depth,
    outageMs: pipeline.outageLeft(),
    deadLetters: dead.rows,
    slo: {
      target: SLO_TARGET,
      lagMs: SLO_LAG_MS,
      success,
      p95,
      budgetUsed: (1 - success) / (1 - SLO_TARGET),
    },
  };
}
