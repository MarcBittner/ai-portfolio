import type pg from "pg";
import { SERVICES, type Service } from "./db.js";
import type { Mode } from "./outside.js";

export const LATE_AFTER_S = 8;

const NAMES: Record<Service, string> = { payments: "Payments", email: "Ticket email", push: "Push notification" };

export async function snapshot(pool: pg.Pool, modes: Record<Service, Mode>, paused: (s: Service) => boolean) {
  const [queue, orders, totals] = await Promise.all([
    pool.query(
      `select service,
              count(*) filter (where state in ('waiting','sending'))::int as waiting,
              count(*) filter (where state = 'needs_fix')::int as needs_fix,
              coalesce(extract(epoch from clock_timestamp() - min(created_at) filter (where state in ('waiting','sending'))), 0)::int as oldest_s,
              max(last_error) filter (where state in ('waiting','sending')) as last_error
       from deliveries group by service`),
    pool.query(
      `select o.id, o.buyer, o.email, o.cents, o.status,
              coalesce((select json_agg(json_build_object('action', d.action, 'state', d.state, 'attempts', d.attempts, 'error', d.last_error) order by d.id)
                        from deliveries d where d.order_id = o.id), '[]') as deliveries,
              (select count(*)::int from outside_calls c where c.order_id = o.id and c.action = 'charge' and c.performed) as charges,
              (select count(*)::int from outside_calls c where c.order_id = o.id and c.action = 'refund' and c.performed) as refunds,
              (select count(*)::int from outside_calls c where c.order_id = o.id and c.action = 'ticket_email' and c.performed) as emails
       from orders o order by o.id desc limit 25`),
    pool.query(
      `select (select count(*) from orders)::int as orders,
              (select count(*) from orders where status = 'failed')::int as failed_checkouts,
              (select count(*) from (select order_id from outside_calls where action = 'charge' and performed group by order_id having count(*) > 1) x)::int as charged_twice,
              (select count(*) from outside_calls where not performed)::int as repeats_ignored`),
  ]);
  const services = SERVICES.map((service) => {
    const q = queue.rows.find((r) => r.service === service) ?? { waiting: 0, needs_fix: 0, oldest_s: 0, last_error: null };
    return {
      service, name: NAMES[service], mode: modes[service], waiting: q.waiting as number, needsFix: q.needs_fix as number,
      oldestSeconds: q.oldest_s as number, lastError: q.last_error as string | null,
      paused: paused(service), late: q.oldest_s >= LATE_AFTER_S,
    };
  });
  return { services, orders: orders.rows, totals: totals.rows[0] };
}

/** A status note for the client, written from the queue so the numbers cannot drift from the facts. */
export function clientUpdate(snap: Awaited<ReturnType<typeof snapshot>>): string {
  const problems = snap.services.filter((s) => s.waiting && (s.late || s.paused || s.lastError));
  const stuck = snap.services.filter((s) => s.needsFix);
  const { failed_checkouts: failed, charged_twice: twice } = snap.totals;
  if (!problems.length && !stuck.length && !failed && !twice) return "Status: all clear. Every order is paid for and delivered, and nothing is waiting.";
  const lines = ["Status: needs your attention."];
  for (const s of problems) {
    lines.push(`${s.name} service is not keeping up: ${s.waiting} waiting, oldest ${s.oldestSeconds} s${s.lastError ? `, last answer "${s.lastError}"` : ""}. They are saved and will be sent when it recovers. No action needed from you yet.`);
  }
  for (const s of stuck) lines.push(`${s.name}: ${s.needsFix} refused by the vendor. Someone needs to correct the order before it can be sent.`);
  if (failed) lines.push(`${failed} checkout(s) showed the buyer an error. Each needs checking against the payment records.`);
  if (twice) lines.push(`${twice} buyer(s) were charged more than once and are owed a refund.`);
  return lines.join("\n");
}
