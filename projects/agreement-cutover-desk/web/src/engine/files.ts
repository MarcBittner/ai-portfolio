import { toCsv } from "./csv";
import { openQuantity, type Data, type OrderLine } from "./parse";
import type { Plan } from "./plan";

/** In the order they must be loaded. Working files named after the interface tables they feed, with only the columns this load fills. */
export const LOAD_FILES = {
  agreement_headers: { table: "PO_HEADERS_INTERFACE", label: "Agreement headers",
    columns: ["INTERFACE_HEADER_KEY", "DOCUMENT_TYPE_CODE", "DOCUMENT_NUM", "VENDOR_NUM", "VENDOR_SITE_CODE", "CURRENCY_CODE", "AMOUNT_LIMIT", "EXPIRATION_DATE", "COMMENTS"] },
  agreement_lines: { table: "PO_LINES_INTERFACE", label: "Agreement lines",
    columns: ["INTERFACE_HEADER_KEY", "LINE_NUM", "ITEM_DESCRIPTION", "UNIT_OF_MEASURE", "UNIT_PRICE"] },
  order_headers: { table: "PO_HEADERS_INTERFACE", label: "Open order headers",
    columns: ["INTERFACE_HEADER_KEY", "DOCUMENT_TYPE_CODE", "DOCUMENT_NUM", "VENDOR_NUM", "VENDOR_SITE_CODE", "CURRENCY_CODE"] },
  order_lines: { table: "PO_LINES_INTERFACE", label: "Open order lines",
    columns: ["INTERFACE_HEADER_KEY", "LINE_NUM", "ITEM_DESCRIPTION", "UNIT_OF_MEASURE", "UNIT_PRICE", "QUANTITY", "SOURCE_AGREEMENT", "SOURCE_AGREEMENT_LINE"] },
  contract_headers: { table: "OKC_IMP_CONTRACT_HEADERS", label: "Contract records",
    columns: ["CONTRACT_NUMBER", "CONTRACT_TYPE_NAME", "DESCRIPTION", "START_DATE", "END_DATE", "CURRENCY_CODE", "AMOUNT"] },
  contract_links: { table: "Contract to agreement links", label: "Contract links", columns: ["CONTRACT_NUMBER", "AGREEMENT_NUMBER"] },
} as const;
export type LoadFile = keyof typeof LOAD_FILES;

const amount = (cents: number) => (cents / 100).toFixed(2);

export function loadFiles(plan: Plan, data: Data): Record<LoadFile, string> {
  const rows: Record<LoadFile, (string | number)[][]> = {
    agreement_headers: [], agreement_lines: [], order_headers: [], order_lines: [], contract_headers: [], contract_links: [],
  };
  // An unknown code travels as it is, marked by "?", so that the load names it instead of guessing.
  const unit = (code: string) => data.units.get(code) ?? `?${code}`;
  const vendor = (party: string) => {
    const s = data.suppliers.get(party);
    return [s?.fusionSupplier || `?${party}`, s?.fusionSite ?? ""];
  };
  const addOrders = (lines: OrderLine[], source: (o: OrderLine) => [string, string]) => {
    const seen = new Set<string>();
    for (const o of lines.filter((l) => openQuantity(l) > 0)) {
      if (!seen.has(o.order)) {
        rows.order_headers.push([`PO-${o.order}`, "STANDARD", o.order, ...vendor(o.party), data.currency]);
        seen.add(o.order);
      }
      rows.order_lines.push([`PO-${o.order}`, o.no, o.item, unit(o.uom), o.price, openQuantity(o), ...source(o)]);
    }
  };

  for (const d of plan.deals) {
    for (const leg of d.legs) {
      const key = `AG-${leg.number}`;
      rows.agreement_headers.push([key, leg.docType === "BPA" ? "BLANKET" : "CONTRACT", leg.number, ...vendor(leg.party),
        data.currency, amount(leg.limit), d.end, leg.title]);
      for (const l of leg.lines) rows.agreement_lines.push([key, l.no, l.item, unit(l.uom), l.price]);
      addOrders(leg.orders, (o) => [leg.number, leg.docType === "BPA" ? o.agreementLine : ""]);
    }
    if (d.kind === "orders") addOrders(d.orders, () => ["", ""]);
    if (d.loadsContract) {
      const c = d.contract!;
      // The purchasing agreement holds the money, so the buy contract record carries none.
      rows.contract_headers.push([c.no, c.intent === "SELL" ? "Customer contract" : "Supplier contract", c.title, c.start, d.end,
        data.currency, amount(c.intent === "SELL" ? d.signed ?? 0 : 0)]);
      for (const leg of d.legs) rows.contract_links.push([c.no, leg.number]);
    }
  }
  return Object.fromEntries((Object.keys(LOAD_FILES) as LoadFile[]).map((f) => [f, toCsv(LOAD_FILES[f].columns, rows[f])])) as Record<LoadFile, string>;
}
