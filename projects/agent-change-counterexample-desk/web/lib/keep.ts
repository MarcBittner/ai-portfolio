import { expectedTotal, ownOrders } from "./rules";
import type { Finding } from "./search";
import type { Order, Settings } from "./types";

const quote = (s: string) => `'${s.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`;
const php = (o: Order) => {
  const lines = o.lines.map((l) => `[${l.quantity}, ${l.unitCents}]`).join(", ");
  return `order(${o.id}, ${o.company}, ${quote(o.placedAt)}, [${lines}], discountBp: ${o.discountBp}, invoice: ${o.invoice === null ? "null" : quote(o.invoice)})`;
};

/** Writes the smallest failing case as a test for the change's own test file. */
export function keptTest({ rule, smallest: c, violations }: Finding, settings: Settings): string {
  const v = violations[0]!;
  const order = c.orders.find((o) => o.id === v.orderId);
  let body: string[];
  if (rule === "cost") {
    body = [`same(true, $buyer->statementsForPage(first: ${c.pageSize}) <= ${settings.maxStatements});`];
  } else if (v.kind === "opened") {
    body = [`same(null, $buyer->open(${v.orderId}));`];
  } else if ((rule === "money" || rule === "open") && order) {
    const [field, right] = rule === "money"
      ? ["totalCents", String(expectedTotal(order, settings.rounding))]
      : ["invoiceNumber", order.invoice === null ? "null" : quote(order.invoice)];
    body = v.page === null
      ? [`$order = $buyer->open(${order.id});`, "same(true, $order !== null);", `same(${right}, $order['${field}']);`]
      : [`$shown = array_column($buyer->page(first: ${c.orders.length})['nodes'], '${field}', 'id');`, `same(${right}, $shown[${order.id}]);`];
  } else {
    const late = c.late ? `, arrives: ${php(c.late)}` : "";
    const right = ownOrders(c);
    const inOrder = v.kind === "order" || v.kind === "date";
    body = [`$shown = $buyer->pageThrough(first: ${c.pageSize}${late});`];
    if (inOrder) body.push(`same([${right.map((o) => quote(o.placedAt)).join(", ")}], array_column($shown, 'placedAt'));`);
    else body.push("$ids = array_column($shown, 'id');", "sort($ids);", `same([${right.map((o) => o.id).sort((a, b) => a - b).join(", ")}], $ids);`);
  }
  return [
    `it(${quote(`kept case: ${v.text.replace(/\.$/, "")}`)}, function () {`,
    `    $buyer = buyer(${c.viewer}, [`,
    ...c.orders.map((o) => `        ${php(o)},`),
    "    ]);",
    ...body.map((l) => `    ${l}`),
    "});",
    "",
  ].join("\n");
}
