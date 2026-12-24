import { ApplicationFailure, Context } from "@temporalio/activity";
import { randomUUID } from "node:crypto";
import { LIEN_QUERY, normalizeCourts } from "./adapters/courts-graphql.ts";
import { normalizeRecorder, readTicket, searchEnvelope } from "./adapters/recorder-soap.ts";
import { normalizeTax } from "./adapters/tax-rest.ts";
import { cachePayload, changes, log, pool, rows } from "./db.ts";
import { examine } from "./examine.ts";
import { plan, type NoticeKind } from "./notify.ts";
import { validate } from "./schema.ts";
import type { Exception, OrderInput, Vendor } from "./types.ts";

async function order(orderId: string): Promise<OrderInput> {
  const [row] = await rows<{ data: OrderInput }>("SELECT data FROM orders WHERE id = $1", [orderId]);
  if (!row) throw ApplicationFailure.nonRetryable("order no longer exists", "Gone");
  return row.data;
}

async function store(orderId: string, vendor: Vendor, raw: string, normalize: (s: string) => unknown): Promise<string[]> {
  const o = await order(orderId);
  const payload = await cachePayload(orderId, vendor, raw);
  const doc = normalize(raw);
  const errors = validate(vendor, doc);
  if (errors.length) {
    await log(orderId, `${vendor}: payload ${payload.sha256.slice(0, 10)} refused and held: ${errors.join("; ")}`);
    return errors;
  }
  await pool.query(
    `INSERT INTO records (order_id, file_no, county, vendor, payload_id, doc)
     SELECT $1, $2, $3, $4, $5, $6 WHERE NOT EXISTS (SELECT 1 FROM records WHERE payload_id = $5)`,
    [orderId, o.fileNo, o.county, vendor, payload.id, JSON.stringify(doc)],
  );
  await log(orderId, `${vendor}: payload ${payload.sha256.slice(0, 10)} cached, normalised, passed the schema`);
  return [];
}

export function makeActivities(self: string) {
  const call = async (orderId: string, path: string, init: RequestInit = {}) => {
    const res = await fetch(`${self}${path}`, {
      ...init,
      headers: { "x-order": orderId, ...init.headers },
      signal: AbortSignal.timeout(5000),
    });
    const text = await res.text();
    const attempt = Context.current().info.attempt;
    if (res.status === 422) {
      await log(orderId, `${path}: 422 ${text}, not retried`);
      throw ApplicationFailure.nonRetryable(text, "Rejected");
    }
    if (!res.ok) {
      await log(orderId, `${path}: ${res.status} on attempt ${attempt}, Temporal retries with backoff`);
      throw new Error(`${path} answered ${res.status}`);
    }
    return text;
  };

  return {
    async setStatus(orderId: string, status: string): Promise<void> {
      await pool.query("UPDATE orders SET status = $2 WHERE id = $1", [orderId, status]);
      changes.emit("change");
    },

    async requestRecorder(orderId: string): Promise<void> {
      const o = await order(orderId);
      const correlationId = `corr-${randomUUID()}`;
      await pool.query("INSERT INTO correlations (correlation_id, order_id, vendor) VALUES ($1, $2, 'recorder')", [correlationId, orderId]);
      const xml = await call(orderId, "/vendors/recorder", {
        method: "POST",
        headers: { "content-type": "text/xml", soapaction: "urn:county:recorder#IndexSearch" },
        body: searchEnvelope(o.parcel, o.county, correlationId),
      });
      const ticket = readTicket(xml);
      await pool.query("UPDATE correlations SET ticket = $2 WHERE correlation_id = $1", [correlationId, ticket]);
      await log(orderId, `recorder: SOAP search sent, ticket ${ticket}, waiting for the callback`);
    },

    async abandonRecorder(orderId: string): Promise<void> {
      await pool.query("UPDATE correlations SET status = 'abandoned' WHERE order_id = $1 AND status = 'waiting'", [orderId]);
      changes.emit("change");
    },

    async storeRecorder(orderId: string): Promise<string[]> {
      const [p] = await rows<{ body: string }>(
        "SELECT body FROM vendor_payloads WHERE order_id = $1 AND vendor = 'recorder' ORDER BY id DESC LIMIT 1",
        [orderId],
      );
      return store(orderId, "recorder", p!.body, normalizeRecorder);
    },

    async fetchTax(orderId: string): Promise<string[]> {
      const o = await order(orderId);
      const raw = await call(orderId, `/vendors/tax?parcel=${encodeURIComponent(o.parcel)}`);
      return store(orderId, "tax", raw, normalizeTax);
    },

    async fetchCourts(orderId: string): Promise<string[]> {
      const o = await order(orderId);
      const raw = await call(orderId, "/vendors/courts", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ query: LIEN_QUERY, variables: { name: o.seller } }),
      });
      return store(orderId, "courts", raw, normalizeCourts);
    },

    async findExceptions(orderId: string): Promise<Exception[]> {
      const latest = await rows<{ vendor: Vendor; doc: any }>(
        "SELECT DISTINCT ON (vendor) vendor, doc FROM records WHERE order_id = $1 ORDER BY vendor, id DESC",
        [orderId],
      );
      const doc = Object.fromEntries(latest.map((r) => [r.vendor, r.doc]));
      const found = examine(doc.recorder, doc.tax, doc.courts);
      await pool.query("UPDATE orders SET exceptions = $2 WHERE id = $1", [orderId, JSON.stringify(found)]);
      await log(orderId, found.length ? `${found.length} exceptions need an examiner` : "no exceptions found");
      return found;
    },

    async createInvoice(orderId: string): Promise<void> {
      await pool.query(
        "INSERT INTO invoices (order_id, amount_cents, status) VALUES ($1, 32500, 'open') ON CONFLICT (order_id) DO NOTHING",
        [orderId],
      );
      await log(orderId, "billing: invoice for $325.00 opened");
    },

    async voidInvoice(orderId: string): Promise<void> {
      await pool.query("UPDATE invoices SET status = 'void' WHERE order_id = $1", [orderId]);
      await log(orderId, "compensation: invoice voided");
    },

    async deliverCommitment(orderId: string): Promise<void> {
      await call(orderId, "/vendors/lender", { method: "POST", body: "commitment" });
      await log(orderId, "commitment delivered to the lender");
    },

    async notify(orderId: string, kind: NoticeKind): Promise<void> {
      const o = await order(orderId);
      const sent = plan(kind, o.scenario !== "silent-recorder");
      for (const s of sent) {
        await pool.query(
          "INSERT INTO notifications (order_id, kind, channel, status) VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING",
          [orderId, kind, s.channel, s.status],
        );
      }
      changes.emit("change");
    },

    async note(orderId: string, text: string): Promise<void> {
      await log(orderId, text);
    },
  };
}

export type Activities = ReturnType<typeof makeActivities>;
