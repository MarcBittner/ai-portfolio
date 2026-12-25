import type { Dict } from "./resolve.js";

type Param = "text" | "number" | "money";
export type Tool = { effect: boolean; about: string; params: Record<string, Param>; run: (input: Dict) => Dict };

export class ToolError extends Error {}

/** A date in the one form that the page, the engine and the database all read. */
export function dateOf(value: unknown): string {
  const date = new Date(String(value));
  const year = date.getUTCFullYear();
  if (!(year >= 1970 && year <= 2100)) throw new ToolError(`"${String(value).slice(0, 60)}" is not a date between 1970 and 2100.`);
  return date.toISOString();
}

const ORDERS: Record<string, [creator: string, brand: string, total: number, paidRate: number, returnsUntil: string]> = {
  "A-7102": ["north.shelf", "Pell & Rowe", 4200, 10, "2027-03-02"],
  "A-7115": ["juno.keeps", "Harrow Linen", 9650, 8, "2027-03-05"],
  "A-7121": ["slow.kitchen", "Ostra Cookware", 6400, 10, "2027-03-01"],
  "A-7140": ["mila.at.home", "Harrow Linen", 5200, 10, "2027-03-22"],
  "A-7148": ["tall.order", "Pell & Rowe", 11800, 12, "2027-03-24"],
  "A-7153": ["slow.kitchen", "Ostra Cookware", 8000, 10, "2027-03-19"],
  "A-7160": ["paper.moth", "Quill Stationery", 3150, 9, "2027-03-26"],
  "A-7171": ["north.shelf", "Pell & Rowe", 2650, 10, "2027-03-29"],
  "A-7174": ["juno.keeps", "Harrow Linen", 7300, 8, "2027-03-30"],
  "A-7180": ["river.edit", "Sable Skincare", 12400, 12, "2027-04-01"],
  "A-7186": ["paper.moth", "Quill Stationery", 5600, 9, "2027-04-02"],
  "A-7189": ["late.bloom", "Sable Skincare", 4800, 15, "2027-04-03"],
  "A-7195": ["mila.at.home", "Harrow Linen", 3900, 10, "2027-04-06"],
  "A-7201": ["river.edit", "Sable Skincare", 6100, 12, "2027-04-08"],
};

const CONTRACT_RATE: Record<string, number> = {
  "north.shelf": 15, "juno.keeps": 12, "slow.kitchen": 15, "mila.at.home": 14, "tall.order": 16,
  "paper.moth": 12, "river.edit": 15, "late.bloom": 18,
};

export const orders = Object.entries(ORDERS).map(([id, o]) => ({ id, creator: o[0], total: o[2], paid_rate: o[3], contract_rate: CONTRACT_RATE[o[0]] }));

const receipt = (): Dict => ({ ok: true });

export const TOOLS: Record<string, Tool> = {
  "orders.get": {
    effect: false, about: "one order", params: { id: "text" },
    run: ({ id }) => {
      const o = Object.hasOwn(ORDERS, String(id)) ? ORDERS[String(id)] : undefined;
      if (!o) throw new ToolError(`There is no order ${String(id).slice(0, 60)}.`);
      return { id, creator: o[0], brand: o[1], total: o[2], paid_rate: o[3], returns_until: o[4] };
    },
  },
  "contracts.rate": {
    effect: false, about: "the rate in the creator's contract", params: { creator: "text" },
    run: ({ creator }) => {
      const rate = Object.hasOwn(CONTRACT_RATE, String(creator)) ? CONTRACT_RATE[String(creator)] : undefined;
      if (rate === undefined) throw new ToolError(`There is no contract for ${creator}.`);
      return { rate };
    },
  },
  "commissions.difference": {
    effect: false, about: "what is still owed at a rate", params: { total: "number", paid_rate: "number", rate: "number" },
    run: ({ total, paid_rate, rate }) => ({ amount: Math.max(0, Math.round(Number((Number(total) * (Number(rate) - Number(paid_rate))).toFixed(6))) / 100) }),
  },
  "payouts.hold": { effect: true, about: "keeps the disputed money back", params: { creator: "text", order: "text" }, run: receipt },
  "payouts.send": { effect: true, about: "pays the creator", params: { creator: "text", order: "text", amount: "money" }, run: receipt },
  "invoices.add": { effect: true, about: "charges the brand", params: { brand: "text", order: "text", amount: "money" }, run: receipt },
  "slack.post": { effect: true, about: "posts a message", params: { channel: "text", text: "text" }, run: receipt },
  "linear.comment": { effect: true, about: "comments on an issue", params: { issue: "text", text: "text" }, run: receipt },
};
