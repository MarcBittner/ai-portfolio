import { createHash } from "node:crypto";
import { COST, SPECS, inputsOf, type CanvasNode, type Graph } from "../shared/graph.ts";
import type { Asset, Provider } from "./models.ts";

export type Status = "queued" | "running" | "done" | "cached" | "failed" | "skipped";
export type NodeRun = { status: Status; assetKey?: string; error?: string; attempts?: number };
export type RunTotals = { made: number; reused: number; failed: number; spent: number; saved: number };

export const hash = (value: unknown) => createHash("sha256").update(JSON.stringify(value)).digest("hex");

/* A node's key covers its settings and the keys of everything upstream, so an edit invalidates exactly what depends on it. */
export function assetKeys(g: Graph): Map<string, string> {
  const keys = new Map<string, string>();
  const visit = (n: CanvasNode): string => {
    let key = keys.get(n.id);
    if (!key) {
      key = hash([n.kind, n.model, n.text, inputsOf(g, n.id).map(visit)]);
      keys.set(n.id, key);
    }
    return key;
  };
  g.nodes.forEach(visit);
  return keys;
}

export class AssetStore {
  private items = new Map<string, Asset>();
  constructor(private limit = 200) {}
  get(key: string) {
    return this.items.get(key);
  }
  put(asset: Asset) {
    this.items.set(asset.key, asset);
    if (this.items.size > this.limit) this.items.delete(this.items.keys().next().value!);
  }
}

const MAX_ATTEMPTS = 2;

export async function runFlow(
  graph: Graph,
  store: AssetStore,
  provider: Provider,
  report: (nodeId: string, run: NodeRun) => void,
): Promise<RunTotals> {
  const keys = assetKeys(graph);
  const totals: RunTotals = { made: 0, reused: 0, failed: 0, spent: 0, saved: 0 };
  const jobs = new Map<string, Promise<Asset | null>>();

  const execute = async (n: CanvasNode, inputs: Asset[]): Promise<Asset | null> => {
    const key = keys.get(n.id)!;
    const cost = COST[n.model] ?? 0;
    const hit = store.get(key);
    if (hit) {
      totals.reused++;
      totals.saved += cost;
      report(n.id, { status: "cached", assetKey: key });
      return hit;
    }
    for (let attempt = 1; ; attempt++) {
      report(n.id, { status: "running", attempts: attempt });
      try {
        const content = await provider({ kind: n.kind, model: n.model, text: n.text, inputs, seed: key, attempt });
        const asset: Asset = { key, media: SPECS[n.kind].output, content, model: n.model, cost, inputs: inputs.map((a) => a.key) };
        store.put(asset);
        totals.made++;
        totals.spent += cost;
        report(n.id, { status: "done", assetKey: key, attempts: attempt });
        return asset;
      } catch (e) {
        if (attempt < MAX_ATTEMPTS) continue;
        totals.failed++;
        report(n.id, { status: "failed", error: (e as Error).message, attempts: attempt });
        return null;
      }
    }
  };

  const job = (n: CanvasNode): Promise<Asset | null> => {
    let p = jobs.get(n.id);
    if (!p) {
      report(n.id, { status: "queued" });
      p = Promise.all(inputsOf(graph, n.id).map(job)).then((inputs) => {
        const missing = SPECS[n.kind].inputs.filter((m) => !inputs.some((a) => a?.media === m));
        if (inputs.some((a) => !a) || missing.length) {
          report(n.id, { status: "skipped", error: missing.length && !inputs.some((a) => !a) ? `Needs an input of type ${missing.join(" and ")}.` : "Waiting on a node upstream that failed." });
          return null;
        }
        return execute(n, inputs as Asset[]);
      });
      jobs.set(n.id, p);
    }
    return p;
  };

  await Promise.all(graph.nodes.map(job));
  return totals;
}
