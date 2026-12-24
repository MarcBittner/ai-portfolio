import { expectedTotal } from "./rules";
import type { Case, Names, Order } from "./types";

export const CSV_HEADER = "order,company,placed at,quantity,unit price,discount %,invoice";
const LIMIT = 200;
const MOST_CENTS = 2 ** 31 - 1;

/** Splits one row. A value in double quotes may hold the separator, and two quotes inside it mean one. */
const split = (row: string) =>
  [...`,${row}`.matchAll(/[,;\t](?:\s*"((?:[^"]|"")*)"\s*(?=[,;\t]|$)|([^,;\t]*))/g)].map(([, quoted, bare]) => (quoted?.replace(/""/g, '"') ?? bare!).trim());

const whole = (s: string, max: number) => (/^\d{1,9}$/.test(s) && Number(s) >= 1 && Number(s) <= max ? Number(s) : null);
const hundredths = (s: string, max: number) => {
  const m = /^(\d{1,7})(?:\.(\d{1,2}))?$/.exec(s);
  const n = m ? Number(m[1]) * 100 + Number((m[2] ?? "").padEnd(2, "0")) : null;
  return n !== null && n <= max ? n : null;
};
const moment = (s: string) => {
  const iso = s.replace("T", " ");
  const time = /^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(iso) ? Date.parse(`${iso.replace(" ", "T")}Z`) : NaN;
  // Date.parse accepts some days that do not exist and moves them into the next month.
  return Number.isNaN(time) || new Date(time).toISOString().slice(0, 19).replace("T", " ") !== iso ? null : iso;
};

/** Turns pasted order lines into one case for each page size worth trying. */
export function ownCases(text: string, buyer: string): { cases: Case[]; names: Names; errors: string[] } {
  const errors: string[] = [];
  const names: Names = {};
  const orders = new Map<number, Order>();
  const rows = text.split(/\r?\n/).map((row, i) => ({ row, n: i + 1 })).filter((r) => r.row.trim() !== "" && !/^\s*"?order"?\s*[,;\t]/i.test(r.row));

  for (const { row, n } of rows) {
    const cells = split(row);
    const fail = (why: string) => errors.push(`Line ${n}: ${why}`);
    if (cells.length !== 7) { fail(`has ${cells.length} ${cells.length === 1 ? "value" : "values"}, needs 7 (${CSV_HEADER})`); continue; }
    const [id, company, placedAt, quantity, unitCents, discountBp] = [
      whole(cells[0]!, 999_999_999), cells[1]!, moment(cells[2]!), whole(cells[3]!, 100_000), hundredths(cells[4]!, 100_000_000), hundredths(cells[5]!, 10_000),
    ];
    if (id === null) { fail(`"${cells[0]}" is not an order number`); continue; }
    if (company === "") { fail("the company is empty"); continue; }
    if (placedAt === null) { fail(`"${cells[2]}" is not a date like 2026-11-02 09:00:00`); continue; }
    if (quantity === null) { fail(`"${cells[3]}" is not a quantity from 1 to 100000`); continue; }
    if (unitCents === null) { fail(`"${cells[4]}" is not a price like 12.50`); continue; }
    if (discountBp === null) { fail(`"${cells[5]}" is not a discount from 0 to 100, with two decimals at most`); continue; }
    let number = Number(Object.keys(names).find((k) => names[Number(k)] === company));
    if (!number) { number = Object.keys(names).length + 1; names[number] = company; }
    const known = orders.get(id);
    if (!known) orders.set(id, { id, company: number, placedAt, discountBp, invoice: cells[6] || null, lines: [{ quantity, unitCents }] });
    else if (known.company !== number || known.placedAt !== placedAt || known.discountBp !== discountBp || known.invoice !== (cells[6] || null)) {
      fail(`order ${id} was given before with another company, time, discount or invoice`);
    } else known.lines.push({ quantity, unitCents });
  }

  for (const o of orders.values()) {
    if (expectedTotal({ ...o, discountBp: 0 }, "line") > MOST_CENTS) {
      errors.push(`Order ${o.id} comes to more than 21,474,836.47 before the discount, the most a GraphQL Int can carry in cents.`);
    }
  }
  if (rows.length === 0) errors.push("There are no orders to try.");
  if (orders.size > LIMIT) errors.push(`${orders.size} orders are too many. The limit is ${LIMIT}.`);
  const viewer = Number(Object.keys(names).find((k) => names[Number(k)] === buyer.trim()));
  if (errors.length === 0 && !viewer) errors.push(`No order belongs to ${buyer.trim() || "the buyer's company"}, so there is nothing for the buyer to see.`);
  if (errors.length > 0) return { cases: [], names, errors };
  const all = [...orders.values()];
  const mine = all.filter((o) => o.company === viewer).length;
  const cases = Array.from({ length: Math.min(mine + 1, 10) }, (_, i) => ({ viewer, pageSize: i + 1, orders: all, late: null }));
  return { cases, names, errors };
}
