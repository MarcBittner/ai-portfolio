import Ajv from "ajv";
import { MONTHS, PRICE_STEPS, SMALLEST_ORDER, FABRICS, GROUPS, type Field, type Item, type Month } from "../domain/data";
import { applyChange, checkChange, costOf, figures, yardsByFabric, type Proposal } from "../domain/rules";

const ajv = new Ajv({ allErrors: true });
const nothing = { type: "object", additionalProperties: false, properties: {} };
const itemNumber = { type: "integer", minimum: 1, maximum: 24 };

export const SCHEMAS: Record<string, object> = {
  get_season: nothing,
  list_items: { type: "object", additionalProperties: false, properties: { group: { enum: GROUPS } } },
  get_item: { type: "object", additionalProperties: false, required: ["item"], properties: { item: itemNumber } },
  list_fabrics: nothing,
  items_using_fabric: {
    type: "object", additionalProperties: false, required: ["fabric"], properties: { fabric: { type: "string", maxLength: 40 } },
  },
  propose_change: {
    type: "object", additionalProperties: false, required: ["item", "field", "to", "reason"],
    properties: {
      item: itemNumber,
      field: { enum: ["price", "fabric", "month"] },
      to: { anyOf: [{ type: "number" }, { type: "string", maxLength: 40 }] },
      reason: { type: "string", minLength: 1, maxLength: 240 },
    },
  },
};

export const TURN_SCHEMA = {
  anyOf: [
    {
      type: "object", additionalProperties: false, required: ["calls"],
      properties: {
        calls: {
          type: "array", minItems: 1, maxItems: 30,
          items: {
            type: "object", additionalProperties: false, required: ["tool"],
            properties: { tool: { type: "string", maxLength: 40 }, input: { type: "object" } },
          },
        },
      },
    },
    {
      type: "object", additionalProperties: false, required: ["done", "note"],
      properties: { done: { const: true }, note: { type: "string", maxLength: 800 } },
    },
  ],
};

const validators = Object.fromEntries(Object.entries(SCHEMAS).map(([k, v]) => [k, ajv.compile(v)]));

export const STATES_A_TOTAL = /\d\s*(%|percent)/i;

// What the assistant works on: the plan as it is, and its own proposals beside it. There is no tool that writes.
export interface Desk { plan: Item[]; proposals: Proposal[] }

const row = (i: Item) => ({
  item: i.id, name: i.name, group: i.group, price: i.price, cost: costOf(i), fabric: i.fabric,
  yards_per_piece: i.yards, pieces: i.pieces, delivery: MONTHS[i.month], ...(i.locked ? { ordered: true } : {}),
});

const monthNumber = (v: unknown) => {
  const found = Object.entries(MONTHS).find(([, name]) => name.toLowerCase() === String(v).toLowerCase());
  return found ? Number(found[0]) : v;
};

function propose(desk: Desk, input: { item: number; field: Field; to: number | string; reason: string }): string {
  const { item: itemId, field, reason } = input;
  const to = field === "month" ? (monthNumber(input.to) as number)
    : field === "price" ? Number(input.to) : String(input.to).toLowerCase();
  if (STATES_A_TOTAL.test(reason)) return "Refused: a reason states no total or percentage.";
  const rest = desk.proposals.filter((p) => p.itemId !== itemId || p.field !== field);
  const preview = rest.reduce(applyChange, desk.plan);
  const from = desk.plan[itemId - 1][field];
  if (to === from) {
    const withdrawn = rest.length !== desk.proposals.length;
    desk.proposals = rest;
    return withdrawn ? "Your earlier proposal for this is withdrawn." : `Refused: item ${itemId} already has that ${field}.`;
  }
  const why = checkChange(preview, { itemId, field, to });
  if (why) return `Refused: ${why}`;
  const id = Math.max(0, ...desk.proposals.map((p) => p.id)) + 1;
  desk.proposals = [...rest, { id, itemId, field, from, to, reason }];
  return "Noted as a proposal. Nothing in the plan has changed.";
}

export function runTool(desk: Desk, tool: string, input: unknown = {}): string {
  const valid = validators[tool];
  if (!Object.hasOwn(validators, tool)) return "Refused: there is no such tool.";
  if (!valid(input)) return `Refused: ${ajv.errorsText(valid.errors)}.`;
  const args = input as Record<string, never>;
  const plan = desk.plan;
  switch (tool) {
    case "get_season": {
      const f = figures(plan);
      return JSON.stringify({
        planned_sales: f.sales, planned_cost: f.cost, markup_percent: +(f.markup * 100).toFixed(2),
        items_under_50: f.underCheap, smallest_order_yards: SMALLEST_ORDER, price_steps: PRICE_STEPS,
      });
    }
    case "list_items":
      return JSON.stringify(plan.filter((i) => !args.group || i.group === args.group).map(row));
    case "get_item": {
      const item = plan[(args.item as number) - 1];
      return JSON.stringify({ ...row(item), ...(item.supplierNote ? { supplier_note: item.supplierNote } : {}) });
    }
    case "list_fabrics":
      return JSON.stringify(FABRICS.map((f) => ({
        fabric: f.name, price_per_yard: f.perYard, arrives: MONTHS[f.arrives as Month], used_for: f.groups,
      })));
    case "items_using_fabric": {
      const name = String(args.fabric).toLowerCase();
      if (!FABRICS.some((f) => f.name === name)) return `Refused: "${name}" is not in the fabric library.`;
      return JSON.stringify({
        fabric: name, total_yards: yardsByFabric(plan).get(name) ?? 0, smallest_order_yards: SMALLEST_ORDER,
        items: plan.filter((i) => i.fabric === name).map((i) => ({
          item: i.id, name: i.name, yards: Math.round(i.yards * i.pieces), delivery: MONTHS[i.month],
          ...(i.locked ? { ordered: true } : {}),
        })),
      });
    }
    default:
      return propose(desk, args as unknown as Parameters<typeof propose>[1]);
  }
}
