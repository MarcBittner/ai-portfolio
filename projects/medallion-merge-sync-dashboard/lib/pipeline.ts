import { createHash } from "node:crypto";
import { rawFor } from "./fixtures";
import { TABLES, validateOwnership } from "./governance";
import { mergeInto, mergeSql, type MergeResult } from "./merge";
import { normalizeDeal, normalizeHours, normalizeSpend } from "./normalize";
import { SOURCES, type BatchId, type DataPath, type GoldClientMonth, type SilverDeal, type SilverHours, type SilverSpend, type SourceId } from "./schemas";

type BronzeRow = { batch_id: string; row_hash: string; payload: unknown; updated_at: string };

export type Warehouse = {
  bronze: Record<SourceId, Map<string, BronzeRow>>;
  deals: Map<string, SilverDeal>;
  spend: Map<string, SilverSpend>;
  hours: Map<string, SilverHours>;
  gold: Map<string, GoldClientMonth & { updated_at: string }>;
  loadedBatches: Set<string>;
};

export type RunStep = { table: string; layer: string; result: MergeResult & { quarantined?: number; deleted?: number } };
export type Run = { id: number; batch: BatchId; path: DataPath; replay: boolean; steps: RunStep[]; changed: number };

export function newWarehouse(): Warehouse {
  return {
    bronze: { crm: new Map(), ads: new Map(), timesheets: new Map() },
    deals: new Map(),
    spend: new Map(),
    hours: new Map(),
    gold: new Map(),
    loadedBatches: new Set(),
  };
}

const hash = (v: unknown) => createHash("sha256").update(JSON.stringify(v)).digest("hex").slice(0, 12);

function fetchExport(source: SourceId, batch: BatchId, path: DataPath): unknown[] {
  const rows = rawFor(source, batch);
  if (path === "mock") return rows;
  return rows.map((r) => JSON.stringify(r)).map((line) => JSON.parse(line));
}

function loadSilver<T extends { updated_at: string }>(
  target: Map<string, T>,
  raw: unknown[],
  normalize: (r: unknown) => T,
  key: (r: T) => string,
) {
  const ok: T[] = [];
  let quarantined = 0;
  for (const r of raw) {
    try {
      ok.push(normalize(r));
    } catch {
      quarantined++;
    }
  }
  return { ...mergeInto(target, ok, key), quarantined };
}

export function buildGold(w: Warehouse): (GoldClientMonth & { updated_at: string })[] {
  const acc = new Map<string, GoldClientMonth & { updated_at: string }>();
  const row = (client: string, month: string, at: string) => {
    const k = `${client}|${month}`;
    let r = acc.get(k);
    if (!r) acc.set(k, (r = { client_month: k, client, month, won_usd: 0, open_usd: 0, spend_usd: 0, hours: 0, updated_at: at }));
    if (at > r.updated_at) r.updated_at = at;
    return r;
  };
  for (const d of w.deals.values()) {
    const r = row(d.client, d.updated_at.slice(0, 7), d.updated_at);
    if (d.stage === "won") r.won_usd += d.amount_usd;
    else if (d.stage === "open") r.open_usd += d.amount_usd;
  }
  for (const s of w.spend.values()) row(s.client, s.day.slice(0, 7), s.updated_at).spend_usd += s.spend_usd;
  for (const h of w.hours.values()) row(h.client, h.day.slice(0, 7), h.updated_at).hours += h.hours;
  const r2 = (n: number) => Math.round(n * 100) / 100;
  return [...acc.values()].map((r) => ({ ...r, won_usd: r2(r.won_usd), open_usd: r2(r.open_usd), spend_usd: r2(r.spend_usd), hours: r2(r.hours) }));
}

let runCounter = 0;

export function runBatch(w: Warehouse, batch: BatchId, path: DataPath): Run {
  const problems = validateOwnership(TABLES);
  if (problems.length) throw new Error(problems.join("; "));
  const replay = w.loadedBatches.has(batch);
  const steps: RunStep[] = [];

  const raw = {} as Record<SourceId, unknown[]>;
  for (const s of SOURCES) {
    raw[s] = fetchExport(s, batch, path);
    const bronzeRows: BronzeRow[] = raw[s].map((p) => ({ batch_id: batch, row_hash: hash(p), payload: p, updated_at: batch }));
    steps.push({ table: `bronze_${s}`, layer: "bronze", result: mergeInto(w.bronze[s], bronzeRows, (r) => `${r.batch_id}:${r.row_hash}`) });
  }
  steps.push({ table: "silver_deals", layer: "silver", result: loadSilver(w.deals, raw.crm, normalizeDeal, (r) => r.deal_id) });
  steps.push({ table: "silver_spend", layer: "silver", result: loadSilver(w.spend, raw.ads, normalizeSpend, (r) => r.campaign_id) });
  steps.push({ table: "silver_hours", layer: "silver", result: loadSilver(w.hours, raw.timesheets, normalizeHours, (r) => r.entry_id) });

  const goldRows = buildGold(w);
  const fresh = new Set(goldRows.map((g) => g.client_month));
  const result = mergeInto(w.gold, goldRows, (g) => g.client_month, (a, b) => JSON.stringify(a) !== JSON.stringify(b));
  let deleted = 0;
  for (const k of [...w.gold.keys()]) if (!fresh.has(k)) (w.gold.delete(k), deleted++);
  steps.push({ table: "gold_client_month", layer: "gold", result: { ...result, deleted } });

  w.loadedBatches.add(batch);
  const changed = steps.reduce((n, s) => n + s.result.inserted + s.result.updated + (s.result.deleted ?? 0), 0);
  return { id: ++runCounter, batch, path, replay, steps, changed };
}

export function mergeStatements(): { table: string; sql: string }[] {
  const src: Record<string, string> = { silver_deals: "bronze_crm_parsed", silver_spend: "bronze_ads_parsed", silver_hours: "bronze_timesheets_parsed", gold_client_month: "gold_client_month_staging" };
  return TABLES.filter((t) => t.layer !== "bronze").map((t) => ({ table: t.table, sql: mergeSql(t.table, src[t.table], t.keyCols, t.cols) }));
}
