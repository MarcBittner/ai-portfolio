import type { Case, Exchange, Order, OrderNode, RuleId, Settings, Trace, Violation } from "./types";

export const RULES: { id: RuleId; title: string; text: string }[] = [
  { id: "own", title: "Own company only", text: "A buyer never sees another company's order: not in the list, not on a later page, not by its number." },
  { id: "once", title: "Every order once", text: "Paging to the end shows each of the company's orders exactly once, newest first, also when a new order arrives meanwhile." },
  { id: "open", title: "Opens by number", text: "Each own order opens by its number and shows its invoice, or an empty invoice when there is none yet." },
  { id: "money", title: "Total to the cent", text: "The total is quantity times price, less the contract discount, with half a cent rounded up." },
  { id: "cost", title: "Few SQL statements", text: "A page needs no more SQL statements than agreed, however many orders it shows." },
];

/** Whole numbers only: a cent times 10,000 stays exact, so this cannot repeat a rounding fault of the change. */
export function expectedTotal(order: Order, rounding: Settings["rounding"]): number {
  const nets = order.lines.map((l) => l.quantity * l.unitCents * (10_000 - order.discountBp));
  const cents = (net: number) => Math.floor((net + 5_000) / 10_000);
  return rounding === "line" ? nets.reduce((sum, n) => sum + cents(n), 0) : cents(nets.reduce((sum, n) => sum + n, 0));
}

export const money = (cents: number) => {
  const size = Math.abs(cents);
  return `${cents < 0 ? "-" : ""}${Math.floor(size / 100)}.${String(size % 100).padStart(2, "0")}`;
};

const newestFirst = (a: Order, b: Order) => b.placedAt.localeCompare(a.placedAt) || b.id - a.id;
export const ownOrders = (c: Case) => c.orders.filter((o) => o.company === c.viewer).sort(newestFirst);

const errorOf = (x: Exchange<unknown>) => {
  const e = x.response.errors?.[0];
  return e ? (e.extensions?.debugMessage ?? e.message) : null;
};

/** Compares what the change did with what was agreed. It never reads the code of the change. */
export function judge(c: Case, trace: Trace, settings: Settings): Violation[] {
  const found: Violation[] = [];
  const add = (rule: RuleId, kind: string, orderId: number | null, page: number | null, text: string) =>
    found.push({ rule, kind, orderId, page, text });
  const known = new Map([...c.orders, ...(c.late ? [c.late] : [])].map((o) => [o.id, o]));
  const own = ownOrders(c);
  const seen = new Map<number, number>();
  const totals: [Order, OrderNode, number | null][] = [];
  const listError = trace.pages.map(errorOf).find((e) => e !== null);
  let previous: Order | null = null;

  trace.pages.forEach((x, i) => {
    const page = i + 1;
    const nodes = x.response.data?.orders.nodes ?? [];
    if (nodes.length > c.pageSize) {
      add("once", "overfull", null, page, `Page ${page} shows ${nodes.length} orders where ${c.pageSize} were asked for.`);
    }
    for (const node of nodes) {
      const order = known.get(node.id);
      if (!order) {
        add("once", "unknown", node.id, page, `Page ${page} shows order ${node.id}, which does not exist.`);
        continue;
      }
      if (order.company !== c.viewer) {
        add("own", "listed", order.id, page, `Page ${page} shows the buyer order ${order.id}, which belongs to another company.`);
        continue;
      }
      totals.push([order, node, page]);
      if (seen.has(order.id)) {
        add("once", "twice", order.id, page, `Order ${order.id} is shown twice: on page ${seen.get(order.id)} and on page ${page}.`);
        continue;
      }
      seen.set(order.id, page);
      if (order === c.late) continue;
      if (node.placedAt !== order.placedAt) {
        add("once", "date", order.id, page, `Order ${order.id} was placed at ${order.placedAt} but is shown with ${node.placedAt}.`);
      }
      if (previous && previous.placedAt < order.placedAt) {
        add("once", "order", order.id, page, `Order ${order.id} is newer than order ${previous.id} but is shown after it.`);
      }
      previous = order;
    }
    if (x.sql.length > settings.maxStatements) {
      add("cost", "statements", null, page, `A page of ${nodes.length} ${nodes.length === 1 ? "order" : "orders"} takes ${x.sql.length} SQL statements. The agreed limit is ${settings.maxStatements}.`);
    }
  });

  if (listError !== undefined) add("once", "error", null, null, `The list answers with an error: ${listError}`);
  else if (trace.endless) add("once", "endless", null, trace.pages.length, "The list always offers another page. It never ends.");
  else if (trace.deadEnd) add("once", "deadend", null, trace.pages.length, `Page ${trace.pages.length} promises a next page but gives no way to ask for it.`);
  else for (const o of own) if (!seen.has(o.id)) add("once", "missing", o.id, null, `The buyer pages to the end and never sees order ${o.id}.`);
  trace.pages.forEach((x, i) => {
    if (i > 0 && x.response.data?.orders.nodes.length === 0) add("once", "empty", null, i + 1, `The buyer presses Next and page ${i + 1} is empty.`);
  });

  c.orders.forEach((order, i) => {
    const x = trace.byId[i]!;
    const node = x.response.data?.order ?? null;
    if (order.company !== c.viewer) {
      if (node) add("own", "opened", order.id, null, `The buyer opens order ${order.id} by its number, and it belongs to another company.`);
      return;
    }
    if (!node) {
      const error = errorOf(x);
      add("open", "missing", order.id, null, `The buyer's own order ${order.id} does not open${error ? `: ${error}` : "."}`);
      return;
    }
    totals.push([order, node, null]);
  });

  for (const [order, node, page] of totals) {
    if (node.invoiceNumber !== order.invoice) {
      add("open", "invoice", order.id, page, `Order ${order.id} has ${order.invoice === null ? "no invoice yet" : `invoice ${order.invoice}`} but shows ${node.invoiceNumber === null ? "none" : `"${node.invoiceNumber}"`}.`);
    }
  }
  for (const [order, node, page] of totals) {
    const right = expectedTotal(order, settings.rounding);
    if (node.totalCents !== right) {
      add("money", "total", order.id, page, `Order ${order.id} shows ${money(node.totalCents)}. By the agreed rule it is ${money(right)}.`);
    }
  }
  const rank = (v: Violation) => RULES.findIndex((r) => r.id === v.rule);
  return found.map((v, i) => [v, i] as const).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map(([v]) => v);
}
