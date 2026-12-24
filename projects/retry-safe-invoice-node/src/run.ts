// One trading day of webhooks through the node, then the books compared with the shop.
import { randomUUID } from "node:crypto";
import type { ExecuteContext, HttpRequest } from "./contract.js";
import type { Behaviour, Erp } from "./erp.js";
import { ErpCreateInvoice, MemoryClaims, type Settings } from "./node.js";

export type Order = {
  id: string; customer: string; amount: number; taxId: string; deliveries: number; erp: Behaviour; fault: string;
};

export const ORDERS: Order[] = [
  { id: "SO-1001", customer: "C-204", amount: 480, taxId: "US-11-4821", deliveries: 1, erp: "ok", fault: "Nothing unusual" },
  { id: "SO-1002", customer: "C-311", amount: 1250, taxId: "US-23-9054", deliveries: 1, erp: "slowAfterCommit",
    fault: "ERP writes the invoice, then answers too late" },
  { id: "SO-1003", customer: "C-118", amount: 890, taxId: "US-35-1177", deliveries: 2, erp: "ok",
    fault: "Shop sends the webhook twice at once" },
  { id: "SO-1004", customer: "C-562", amount: 2100, taxId: "US-58-6630", deliveries: 1, erp: "rateLimited",
    fault: "ERP rate limit: 429 for about a second" },
  { id: "SO-1005", customer: "C-407", amount: 675, taxId: "", deliveries: 1, erp: "ok",
    fault: "Customer record has no tax ID" },
  { id: "SO-1006", customer: "C-204", amount: 480, taxId: "US-11-4821", deliveries: 1, erp: "ok",
    fault: "Second real order: same customer, same amount as SO-1001" },
];

export type Run = {
  id: string; settings: Settings; node: ErpCreateInvoice; erp: Erp;
  logs: Record<string, string[]>; queue: Map<string, { reason: string; busy: boolean }>;
};

export class NotQueued extends Error {}

async function httpRequest({ method, url, body, timeout }: HttpRequest) {
  const res = await fetch(url, {
    method, signal: AbortSignal.timeout(timeout),
    ...(body === undefined ? {} : { body: JSON.stringify(body), headers: { "content-type": "application/json" } }),
  });
  const headers: Record<string, string> = {};
  res.headers.forEach((value, name) => (headers[name] = value));
  return { statusCode: res.status, headers, body: await res.json() };
}

async function execute(run: Run, order: Order, deliveryId: string, taxId = order.taxId) {
  const context: ExecuteContext & { node: ErpCreateInvoice } = {
    node: run.node,
    getInputData: () => [{ json: { orderId: order.id, deliveryId, customer: order.customer, amount: order.amount, taxId } }],
    getNodeParameter: (name) => run.settings[name as keyof Settings],
    helpers: { httpRequest },
    logger: { info: (m) => run.logs[order.id].push(`${deliveryId}  ${m}`) },
  };
  const [[{ json }]] = await run.node.execute.call(context);
  if (json.status === "parked") run.queue.set(order.id, { reason: json.reason, busy: false });
  return json as { status: "created" | "skipped" | "parked" | "failed"; reason?: string };
}

export async function runDay(erp: Erp, settings: Settings, { timeoutMs }: { timeoutMs: number }): Promise<Run> {
  const id = randomUUID();
  erp.open(id, Object.fromEntries(ORDERS.map((o) => [o.id, o.erp])));
  const run: Run = {
    id, settings, erp, node: new ErpCreateInvoice(new MemoryClaims(), erp.url(id), timeoutMs),
    logs: Object.fromEntries(ORDERS.map((o) => [o.id, []])), queue: new Map(),
  };
  for (const order of ORDERS)
    await Promise.all(Array.from({ length: order.deliveries }, (_, i) => execute(run, order, `${order.id}/d${i + 1}`)));
  return run;
}

export async function replay(run: Run, orderId: string, taxId: string) {
  const entry = run.queue.get(orderId);
  if (!entry || entry.busy) throw new NotQueued(`${orderId} is not in the error queue`);
  entry.busy = true;
  try {
    const order = ORDERS.find((o) => o.id === orderId)!;
    const result = await execute(run, order, `${orderId}/replay`, order.taxId || taxId);
    if (result.status === "created") run.queue.delete(orderId);
    return result;
  } finally {
    entry.busy = false;
  }
}

export type Outcome = "once" | "duplicated" | "parked" | "missing";

export function view(run: Run) {
  const invoices = run.erp.invoices(run.id);
  const orders = ORDERS.map((o) => {
    const mine = invoices.filter((i) => i.externalRef === o.id);
    const outcome: Outcome =
      mine.length === 1 ? "once" : mine.length > 1 ? "duplicated" : run.queue.has(o.id) ? "parked" : "missing";
    return { id: o.id, customer: o.customer, amount: o.amount, fault: o.fault, invoices: mine.length,
      numbers: mine.map((i) => i.number), outcome, log: run.logs[o.id] };
  });
  const is = (x: Outcome) => orders.filter((o) => o.outcome === x);
  return {
    id: run.id,
    settings: run.settings,
    orders,
    queue: [...run.queue].map(([orderId, e]) => ({
      orderId, reason: e.reason, needsTaxId: !ORDERS.find((o) => o.id === orderId)!.taxId,
    })),
    billedExtra: orders.reduce((s, o) => s + Math.max(0, o.invoices - 1) * o.amount, 0),
    neverBilled: is("missing").reduce((s, o) => s + o.amount, 0),
    verdict: (is("duplicated").length || is("missing").length ? "unsafe" : is("parked").length ? "parked" : "ready") as
      "unsafe" | "parked" | "ready",
  };
}
