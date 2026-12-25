import type { Cart, Line } from "./types";

export const MAX_CARTS = 2000;
export const MAX_LINES = 100;
type Row = Record<string, unknown>;
const isObject = (v: unknown): v is Row => typeof v === "object" && v !== null && !Array.isArray(v);
class Wrong extends Error {}

function amount(v: unknown, name: string): string {
  const raw = isObject(v) ? v.amount : v;
  const text = typeof raw === "number" ? String(raw) : raw;
  if (typeof text !== "string" || !/^\d{1,7}(\.\d{1,4})?$/.test(text)) throw new Wrong(`"${name}" has to be an amount of money`);
  return text;
}

function readLine(v: unknown): Line {
  if (!isObject(v)) throw new Wrong("a line is not an object");
  if (typeof v.id !== "string" || !v.id) throw new Wrong('a line needs an "id"');
  if (!Number.isInteger(v.quantity) || (v.quantity as number) < 1 || (v.quantity as number) > 10_000) throw new Wrong('"quantity" has to be a whole number above zero');
  const cost = isObject(v.cost) ? v.cost : {};
  const each = amount(cost.amountPerQuantity, "amountPerQuantity");
  const m = v.merchandise;
  if (!isObject(m)) throw new Wrong('a line needs "merchandise"');
  let merchandise: Line["merchandise"];
  const title = typeof m.title === "string" ? m.title.slice(0, 200) : "Untitled";
  if (m.__typename === "CustomProduct") merchandise = { __typename: "CustomProduct", title };
  else {
    if (typeof m.id !== "string" || !isObject(m.product) || typeof m.product.hasAnyTag !== "boolean") throw new Wrong('a product variant needs "id" and "product" with "hasAnyTag"');
    merchandise = { __typename: "ProductVariant", id: m.id, title, product: { id: String(m.product.id ?? ""), hasAnyTag: m.product.hasAnyTag } };
  }
  const plan = isObject(v.sellingPlanAllocation) && isObject(v.sellingPlanAllocation.sellingPlan) ? v.sellingPlanAllocation.sellingPlan : null;
  return {
    id: v.id,
    quantity: v.quantity as number,
    cost: {
      amountPerQuantity: { amount: each },
      compareAtAmountPerQuantity: cost.compareAtAmountPerQuantity == null ? null : { amount: amount(cost.compareAtAmountPerQuantity, "compareAtAmountPerQuantity") },
      subtotalAmount: { amount: (Number(each) * (v.quantity as number)).toFixed(2) },
    },
    sellingPlanAllocation: plan ? { sellingPlan: { id: String(plan.id ?? ""), name: String(plan.name ?? "Subscription") } } : null,
    merchandise,
    unitCost: amount(v.unitCost, "unitCost"),
  };
}

/** Reads pasted carts, or says which cart is wrong and why. */
export function parseCarts(json: string): Cart[] {
  let data: unknown;
  try {
    data = JSON.parse(json);
  } catch {
    throw new Error("This is not valid JSON.");
  }
  if (!Array.isArray(data) || !data.length) throw new Error("Paste a list with at least one cart.");
  if (data.length > MAX_CARTS) throw new Error(`That is ${data.length} carts. The limit is ${MAX_CARTS}.`);
  return data.map((c, i) => {
    try {
      if (!isObject(c) || !Array.isArray(c.lines) || !c.lines.length) throw new Wrong('it needs "lines" with at least one line');
      if (c.lines.length > MAX_LINES) throw new Wrong(`it has more than ${MAX_LINES} lines`);
      const lines = c.lines.map(readLine);
      if (new Set(lines.map((l) => l.id)).size !== lines.length) throw new Wrong("two lines have the same id");
      return { id: typeof c.id === "string" ? c.id.slice(0, 60) : `cart-${i + 1}`, code: typeof c.code === "string" && c.code ? c.code.toUpperCase().slice(0, 60) : null, lines };
    } catch (e) {
      if (e instanceof Wrong) throw new Error(`Cart ${i + 1}: ${e.message}.`);
      throw e;
    }
  });
}
