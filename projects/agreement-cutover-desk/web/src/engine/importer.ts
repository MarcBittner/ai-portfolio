import { parseCsv, toRows, type Row } from "./csv";
import type { LoadFile } from "./files";
import { worth, type Data } from "./parse";

/** What the test environment holds after a load. */
export type Pod = {
  agreements: Record<string, { type: string; limit: number; released: number; lines: string[] }>;
  orders: Record<string, { agreement: string; value: number }>;
  contracts: Record<string, { amount: number; agreements: string[] }>;
};
export const EMPTY_POD: Pod = { agreements: {}, orders: {}, contracts: {} };
export type Fix = { kind: "unit"; code: string } | { kind: "site"; vendor: string; site: string };
export type Result = { type: "Agreement" | "Order" | "Contract"; number: string; status: "loaded" | "skipped" | "rejected"; reason: string; fix?: Fix };

type Setup = Pick<Data, "sites" | "unitNames">;

const read = (text: string): Row[] => {
  const cells = parseCsv(text);
  return typeof cells === "string" ? [] : toRows(cells);
};
const cents = (text: string) => Math.round(Number(text) * 100);
const byKey = (rows: Row[], key: string) => {
  const map = new Map<string, Row[]>();
  for (const r of rows) map.set(r[key], [...(map.get(r[key]) ?? []), r]);
  return map;
};

/**
 * Stands in for the import jobs. It reads only the files and the target set-up, never the plan behind them.
 * A document loads whole or not at all, and one that is already there is left alone.
 */
export function runImport(files: Record<LoadFile, string>, setup: Setup, before: Pod): { pod: Pod; results: Result[] } {
  const pod = structuredClone(before);
  const results: Result[] = [];

  const vendorProblem = (r: Row): Partial<Result> | null => {
    const sites = setup.sites.filter((s) => s.supplier === r.VENDOR_NUM);
    if (r.VENDOR_NUM.startsWith("?")) return { reason: `Supplier ${r.VENDOR_NUM.slice(1)} has no Fusion number in the suppliers file` };
    if (!sites.length) return { reason: `Supplier ${r.VENDOR_NUM} has no site in the target_sites file` };
    const site = sites.find((s) => s.site === r.VENDOR_SITE_CODE);
    if (site?.purchasing) return null;
    return { reason: `Site ${r.VENDOR_SITE_CODE || "(none)"} of supplier ${r.VENDOR_NUM} ${site ? "is not open for purchasing" : "does not exist"}`,
      fix: { kind: "site", vendor: r.VENDOR_NUM, site: r.VENDOR_SITE_CODE } };
  };
  const unitProblem = (lines: Row[]): Partial<Result> | null => {
    const l = lines.find((x) => !setup.unitNames.includes(x.UNIT_OF_MEASURE));
    if (!l) return null;
    const code = l.UNIT_OF_MEASURE.replace(/^\?/, "");
    return { reason: `Line ${l.LINE_NUM}: old unit "${code}" has no Fusion unit`, fix: { kind: "unit", code } };
  };
  const report = (type: Result["type"], number: string, exists: boolean, problem: () => Partial<Result> | null, load: () => string) => {
    if (exists) { results.push({ type, number, status: "skipped", reason: "Already there" }); return; }
    const p = problem();
    if (p) results.push({ type, number, status: "rejected", reason: "", ...p });
    else results.push({ type, number, status: "loaded", reason: load() });
  };

  const agreementLines = byKey(read(files.agreement_lines), "INTERFACE_HEADER_KEY");
  for (const h of read(files.agreement_headers)) {
    const lines = agreementLines.get(h.INTERFACE_HEADER_KEY) ?? [];
    report("Agreement", h.DOCUMENT_NUM, Object.hasOwn(pod.agreements, h.DOCUMENT_NUM),
      () => vendorProblem(h) ?? unitProblem(lines),
      () => {
        pod.agreements[h.DOCUMENT_NUM] = { type: h.DOCUMENT_TYPE_CODE, limit: cents(h.AMOUNT_LIMIT), released: 0, lines: lines.map((l) => l.LINE_NUM) };
        return "";
      });
  }

  const orderLines = byKey(read(files.order_lines), "INTERFACE_HEADER_KEY");
  for (const h of read(files.order_headers)) {
    const lines = orderLines.get(h.INTERFACE_HEADER_KEY) ?? [];
    const value = lines.reduce((t, l) => t + worth(Number(l.QUANTITY), Number(l.UNIT_PRICE)), 0);
    const source = lines[0]?.SOURCE_AGREEMENT ?? "";
    report("Order", h.DOCUMENT_NUM, Object.hasOwn(pod.orders, h.DOCUMENT_NUM),
      () => {
        const a = Object.hasOwn(pod.agreements, source) ? pod.agreements[source] : undefined;
        if (source && !a) return { reason: `Agreement ${source} is not loaded yet` };
        if (a?.type === "BLANKET") {
          const l = lines.find((x) => !a.lines.includes(x.SOURCE_AGREEMENT_LINE));
          if (l) return { reason: `Agreement ${source} has no line ${l.SOURCE_AGREEMENT_LINE || "(none)"}` };
        }
        const other = vendorProblem(h) ?? unitProblem(lines);
        if (other) return other;
        if (a && a.released + value > a.limit) return { reason: `It does not fit under the limit of agreement ${source}` };
        return null;
      },
      () => {
        if (source) pod.agreements[source].released += value;
        pod.orders[h.DOCUMENT_NUM] = { agreement: source, value };
        return "";
      });
  }

  const links = byKey(read(files.contract_links), "CONTRACT_NUMBER");
  for (const h of read(files.contract_headers)) {
    const agreements = (links.get(h.CONTRACT_NUMBER) ?? []).map((l) => l.AGREEMENT_NUMBER);
    report("Contract", h.CONTRACT_NUMBER, Object.hasOwn(pod.contracts, h.CONTRACT_NUMBER),
      () => {
        const missing = agreements.find((n) => !Object.hasOwn(pod.agreements, n));
        return missing ? { reason: `Agreement ${missing} is not loaded yet` } : null;
      },
      () => {
        pod.contracts[h.CONTRACT_NUMBER] = { amount: cents(h.AMOUNT), agreements };
        return "";
      });
  }
  return { pod, results };
}
