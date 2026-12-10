import { Product } from "./catalog";
import { Workflow } from "./orders";

export interface FeedRow { sku: string; priceCents: number }
export interface JobReport {
  runDate: string; skipped: boolean; applied: { sku: string; before: number; after: number }[];
  quarantined: { sku: string; price: number; reason: string }[]; repriced: ReturnType<Workflow["reprice"]>;
}

export function checkRow(row: FeedRow, catalog: Map<string, Product>): string | null {
  const p = catalog.get(row.sku);
  if (!p) return "unknown SKU";
  if (!Number.isInteger(row.priceCents) || row.priceCents <= 0) return "price is zero, negative or not a number";
  const jump = Math.abs(row.priceCents - p.priceCents) / p.priceCents;
  if (jump > 0.4) return `moved ${Math.round(jump * 100)}% in one night`;
  return null;
}

/** The night's supplier feed: real moves plus the kinds of bad rows feeds actually carry. */
export function nightlyFeed(catalog: Map<string, Product>): FeedRow[] {
  const bump = (sku: string, factor: number): FeedRow => ({ sku, priceCents: Math.round(catalog.get(sku)!.priceCents * factor) });
  return [
    bump("NG-CT-401", 1.09), bump("NG-FT-101", 1.07), bump("NG-WT-301", 0.97), bump("HS-FA-702", 1.02), bump("HS-PT-603", 1.01),
    bump("AO-WF-501", 0.98), bump("AO-VN-902", 10), { sku: "HS-FA-703", priceCents: 0 }, { sku: "XX-000", priceCents: 1999 },
  ];
}

/** Safe to run twice: a run date is applied once. */
export function runNightly(runDate: string, feed: FeedRow[], catalog: Map<string, Product>, done: Set<string>, flow: Workflow): JobReport {
  const report: JobReport = { runDate, skipped: done.has(runDate), applied: [], quarantined: [], repriced: [] };
  if (report.skipped) return report;
  for (const row of feed) {
    const reason = checkRow(row, catalog);
    if (reason) {
      report.quarantined.push({ sku: row.sku, price: row.priceCents, reason });
      continue;
    }
    const p = catalog.get(row.sku)!;
    if (p.priceCents === row.priceCents) continue;
    report.applied.push({ sku: row.sku, before: p.priceCents, after: row.priceCents });
    catalog.set(row.sku, { ...p, priceCents: row.priceCents });
  }
  report.repriced = flow.reprice(catalog);
  done.add(runDate);
  return report;
}
