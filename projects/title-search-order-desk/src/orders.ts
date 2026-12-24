import type { Client } from "@temporalio/client";
import { readCorrelation } from "./adapters/recorder-soap.ts";
import { cachePayload, changes, log, pool, resetData, rows } from "./db.ts";
import { closingDateFrom, commitmentDue } from "./deadlines.ts";
import type { OrderInput, Scenario } from "./types.ts";
import { cases, forget } from "./vendors.ts";
import { examinerDecision, recorderArrived, titleSearch } from "./workflows.ts";

export const SCENARIOS: Record<Scenario, string> = {
  clean: "Clean title, straight through",
  "open-mortgage": "Unreleased mortgage, short tax payment and a judgment",
  "slow-tax": "Tax system answers 503 twice",
  "duplicate-callback": "Recorder sends its callback twice",
  "bad-payload": "Recorder sends a malformed instrument",
  "silent-recorder": "Recorder never calls back",
  "lender-rejects": "Lender rejects delivery, undo the invoice",
};

const PROPERTIES = [
  ["18 Alder Bend", "Cuyahoga", "OH", "684-12-044", "Dana Whitlock", "Priya Raman", "Keel Home Lending"],
  ["742 Saguaro Way", "Maricopa", "AZ", "301-55-119", "Marcus Bell", "Lena Ortiz", "Copperline Mortgage"],
  ["55 Juniper Court", "Wake", "NC", "0793-41-8820", "Ruth Adeyemi", "Sam Kowalski", "Tidewater Federal"],
  ["1204 Cedar Spring Rd", "Travis", "TX", "02-1804-0312", "Owen Faraday", "Mei Chen", "Keel Home Lending"],
  ["9 Heron Landing", "Duval", "FL", "167330-0420", "Gloria Santos", "Theo Marsh", "Copperline Mortgage"],
] as const;

export const MAX_ORDERS = 25;

export async function openOrder(client: Client, taskQueue: string, scenario: Scenario): Promise<string> {
  const [count] = await rows<{ n: number }>("SELECT count(*)::int AS n FROM orders");
  if (count!.n >= MAX_ORDERS) throw new RangeError("The desk is full. Press Reset desk.");
  const i = count!.n;
  const [address, county, state, parcel, seller, buyer, lender] = PROPERTIES[i % PROPERTIES.length]!;
  const id = `ord-${crypto.randomUUID().slice(0, 8)}`;
  const closingDate = closingDateFrom(Temporal.Now.instant(), 10 + (i % 5) * 3);
  const order: OrderInput = {
    id, fileNo: `TS-${2026100 + i + 1}`, address, county, state, parcel, seller, buyer, lender, closingDate, scenario,
  };
  const due = commitmentDue(closingDate).toInstant().toString();
  await pool.query("INSERT INTO orders (id, data, status, due_at) VALUES ($1, $2, 'opening', $3)", [id, JSON.stringify(order), due]);
  cases.set(id, { parcel, county, seller, scenario });
  await log(id, `order ${order.fileNo} opened, commitment due ${commitmentDue(closingDate).toPlainDateTime().toString({ smallestUnit: "minute" }).replace("T", " ")} Eastern`);
  await client.workflow.start(titleSearch, { args: [id], taskQueue, workflowId: id });
  return id;
}

export class CallbackRefused extends Error {}

/** Match a vendor callback to its workflow inside one transaction, locking the correlation row. */
export async function acceptRecorderCallback(client: Client, xml: string): Promise<"accepted" | "duplicate"> {
  const correlationId = readCorrelation(xml);
  const db = await pool.connect();
  let orderId = "";
  try {
    await db.query("BEGIN");
    const { rows: [c] } = await db.query("SELECT order_id, status FROM correlations WHERE correlation_id = $1 FOR UPDATE", [correlationId]);
    if (!c) throw new CallbackRefused("unknown correlation id");
    orderId = c.order_id;
    if (c.status !== "waiting") {
      await db.query("UPDATE correlations SET duplicates = duplicates + 1 WHERE correlation_id = $1", [correlationId]);
      await db.query("COMMIT");
      await log(orderId, `recorder: repeat callback for a ${c.status} request, ignored`);
      return "duplicate";
    }
    await cachePayload(orderId, "recorder", xml);
    await client.workflow.getHandle(orderId).signal(recorderArrived);
    await db.query("UPDATE correlations SET status = 'matched', matched_at = now() WHERE correlation_id = $1", [correlationId]);
    await db.query("COMMIT");
  } catch (err) {
    await db.query("ROLLBACK");
    throw err;
  } finally {
    db.release();
  }
  changes.emit("change");
  return "accepted";
}

export async function decide(client: Client, orderId: string, action: "clear" | "resend" | "cancel", note: string): Promise<void> {
  await client.workflow.getHandle(orderId).signal(examinerDecision, { action, note: note.slice(0, 140) });
}

export async function resetDesk(client: Client): Promise<void> {
  const open = await rows<{ id: string }>("SELECT id FROM orders WHERE status NOT IN ('delivered', 'cancelled', 'rolled back')");
  await Promise.all(open.map((o) => client.workflow.getHandle(o.id).terminate("desk reset").catch(() => {})));
  forget();
  await resetData();
}
