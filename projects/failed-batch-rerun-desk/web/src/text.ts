export const num = (n: number) => n.toLocaleString("en-US");
export const count = (n: number, one: string, many = one + "s") => `${num(n)} ${n === 1 ? one : many}`;
export const money = (n: number) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const NAMES: Record<string, [string, string]> = {
  customer: ["customer", "customers"], salesorder: ["sales order", "sales orders"], itemfulfillment: ["fulfillment", "fulfillments"],
  invoice: ["invoice", "invoices"], customerpayment: ["payment", "payments"], other: ["other record", "other records"],
};
export const records = (type: string) => NAMES[type]?.[1] ?? type;
/** "13 payments", or "13 records" when the kinds are mixed. */
export const named = (items: { record: string }[]) => {
  const kinds = new Set(items.map((i) => i.record));
  const [one, many] = (kinds.size === 1 && NAMES[[...kinds][0]]) || ["record", "records"];
  return count(items.length, one, many);
};
