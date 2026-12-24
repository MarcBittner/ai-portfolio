import type pg from "pg";
import { inTransaction } from "../db.ts";
import type { Report } from "../gateway/outbox.ts";

/** Takes numbered batches. Each is counted once, in any order, however late. */
export async function collect(pool: pg.Pool, report: Report): Promise<{ fresh: number }> {
  const { org, gateway, boot } = report, id = [org, gateway, boot];
  return inTransaction(pool, async (c) => {
    const { rows: [older] } = await c.query(`select boot, handled from report_stream where org = $1 and gateway = $2 and boot <> $3 and not closed
      and not exists (select 1 from report_stream where org = $1 and gateway = $2 and boot = $3)`, id);
    await c.query("insert into report_stream (org, gateway, boot) values ($1,$2,$3) on conflict do nothing", id);
    if (older) {
      // The end of the old numbers is not known, so nothing before this moment can count as watched.
      await c.query("update report_stream set closed = true where org = $1 and gateway = $2 and boot = $3", [org, gateway, older.boot]);
      await startAgain(c, org, { gateway, from: older.handled + 1, to: null });
    }
    await c.query("select 1 from report_stream where org = $1 and gateway = $2 and boot = $3 for update", id);

    let received = 0, lost = 0, fresh = 0;
    for (const b of report.batches) {
      const { rows: [known] } = await c.query("select status from report_batch where org = $1 and gateway = $2 and boot = $3 and no = $4", [...id, b.no]);
      if (known?.status === "received") continue;
      const n = b.to - b.from + 1;
      if (known) lost -= n;
      received += n; fresh++;
      await c.query("insert into report_batch values ($1,$2,$3,$4,$5,$6,'received') on conflict (org, gateway, boot, no) do update set status = 'received'", [...id, b.no, b.from, b.to]);
      await c.query(`insert into call_shape select $1, s.id, s.operation, s.kind, s.document, s.pairs
        from jsonb_to_recordset($2) as s(id text, operation text, kind text, document text, pairs jsonb) on conflict do nothing`, [org, JSON.stringify(Object.values(b.shapes))]);
      const calls = JSON.stringify(b.calls);
      await c.query(`insert into live_call select $1, $2, $3, n, to_timestamp(at / 1000.0), key, agent, shape, epoch, refused, "wouldRefuse", us
        from jsonb_to_recordset($4) as x(n int, at float8, key text, agent text, shape text, epoch int, refused jsonb, "wouldRefuse" jsonb, us int)`, [...id, calls]);
      await c.query(`insert into usage_hourly select $1, key, agent, date_trunc('hour', to_timestamp(at / 1000.0)), shape, count(*)
        from jsonb_to_recordset($2) as x(at float8, key text, agent text, shape text) group by 2, 3, 4, 5
        on conflict (org, key, agent, hour, shape) do update set calls = usage_hourly.calls + excluded.calls`, [org, calls]);
    }
    for (const l of report.lost) {
      const r = await c.query("insert into report_batch values ($1,$2,$3,$4,$5,$6,'lost') on conflict do nothing", [...id, l.no, l.from, l.to]);
      if (!r.rowCount) continue;
      lost += l.to - l.from + 1;
      await startAgain(c, org, { gateway, from: l.from, to: l.to });
    }
    await c.query(`update report_stream set handled = greatest(handled, $4), received = received + $5, lost = lost + $6, last_report_at = now(), closed = $7
      where org = $1 and gateway = $2 and boot = $3`, [...id, report.handled, received, lost, report.closed ?? false]);
    return { fresh };
  });
}

/** Calls nobody will ever see: name the range, and begin the watching again for every key of the organisation. */
async function startAgain(c: pg.PoolClient, org: string, range: { gateway: string; from: number; to: number | null }) {
  await c.query("update rollout set watched_ms = 0, watch_from = now() where org = $1 and watch_from is not null", [org]);
  await c.query("insert into event (org, kind, detail) values ($1,'reports lost',$2)", [org, range]);
}

export interface Stream { gateway: string; boot: string; handled: number; received: number; lost: number; quietMs: number }
export async function streamsOf(q: pg.Pool, org: string): Promise<Stream[]> {
  const { rows } = await q.query(`select distinct on (gateway) gateway, boot, handled, received, lost, extract(epoch from now() - last_report_at) * 1000 as quiet
    from report_stream where org = $1 order by gateway, started_at desc`, [org]);
  return rows.map((r) => ({ gateway: r.gateway, boot: r.boot, handled: r.handled, received: r.received, lost: r.lost, quietMs: Number(r.quiet) }));
}

export const QUIET_MS = 15_000;
export interface Position { boot: string; handled: number; paused?: boolean }
export interface GatewayCount { gateway: string; handled: number; seen: number; lost: number; missing: number; paused: boolean; quietMs: number | null; complete: boolean; why: string | null }

/** `position` is what the gateway says it has handled; `null` means it did not answer. */
export function countOf(gateway: string, stream: Stream | undefined, position: Position | null, paused = position?.paused ?? false): GatewayCount {
  const same = stream && position && stream.boot === position.boot;
  const seen = stream && (!position || same) ? stream.received : 0, lost = stream && (!position || same) ? stream.lost : 0;
  const handled = Math.max(position?.handled ?? 0, stream && (!position || same) ? stream.handled : 0);
  const missing = Math.max(0, handled - seen - lost), quietMs = stream ? stream.quietMs : null;
  const why = missing > 0 ? `Gateway ${gateway} handled ${missing} ${missing === 1 ? "call" : "calls"} we have not seen.`
    : !position ? `Gateway ${gateway} does not answer.`
    : handled > 0 && (quietMs ?? Infinity) > QUIET_MS ? `Gateway ${gateway} has sent no report for ${Math.round((quietMs ?? 0) / 1000)} seconds.` : null;
  return { gateway, handled, seen, lost, missing, paused, quietMs, complete: why === null, why };
}
