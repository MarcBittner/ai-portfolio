import { DEMO_CATALOG, DEMO_INVOICES, DEMO_PO_LINES, DEMO_PO_NUMBER, DEMO_VENDOR } from "./demoData";
import { parsePipeInvoice, type ExtractedLine } from "./parse";
import { reconcileLine, type ReconciledFields } from "./reconcile";

export interface GuestLine extends ExtractedLine, ReconciledFields {}

export interface GuestInvoice {
  invoiceNumber: string;
  note: string;
  vendor: string;
  poNumber: string;
  lines: GuestLine[];
  invoicedUsd: number;
  recoverableUsd: number;
  worstFlag: "green" | "yellow" | "red";
}

const RANK = { green: 0, yellow: 1, red: 2 } as const;

export function buildGuestDemo(): GuestInvoice[] {
  return DEMO_INVOICES.map((inv) => {
    const lines = parsePipeInvoice(inv.rawText).map((l) => ({
      ...l,
      ...reconcileLine(l, DEMO_PO_LINES, DEMO_CATALOG),
    }));
    const worstFlag = lines.reduce<GuestInvoice["worstFlag"]>(
      (w, l) => (RANK[l.flag] > RANK[w] ? l.flag : w),
      "green",
    );
    return {
      invoiceNumber: inv.invoiceNumber,
      note: inv.note,
      vendor: DEMO_VENDOR,
      poNumber: DEMO_PO_NUMBER,
      lines,
      invoicedUsd: Math.round(lines.reduce((s, l) => s + l.extension, 0) * 100) / 100,
      recoverableUsd: Math.round(lines.reduce((s, l) => s + l.recoverableUsd, 0) * 100) / 100,
      worstFlag,
    };
  });
}
