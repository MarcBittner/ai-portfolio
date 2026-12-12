import { parse as parseYaml, stringify } from "yaml";

export type Rec = Record<string, any>;

export const MAX_BYTES = 200_000;
export const REGIONS = ["us-east-1", "us-east-2", "us-west-2", "eu-west-1", "eu-west-2", "us-gov-west-1", "us-gov-east-1"];
export const VCPU: Record<string, number> = {
  "db.r6g.large": 2, "db.r6g.xlarge": 4, "db.r6g.2xlarge": 8, "db.r6g.4xlarge": 16,
  "db.r7g.large": 2, "db.r7g.xlarge": 4, "db.r7g.2xlarge": 8, "db.r7g.4xlarge": 16,
};
export const DEFAULT_POLICY = { max_wave_traffic: 30, max_major_step: 1 };

export class PlanError extends Error {}

export interface Doc {
  title: string;
  policy: Record<string, number>;
  cells: Record<string, Rec>;
  routing: Record<string, string>;
  changes: Record<string, Rec>;
  waves: string[][] | null;
}

function need(cond: boolean, msg: string): asserts cond {
  if (!cond) throw new PlanError(msg);
}

const isObj = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);

export function partition(region: string): "aws" | "aws-us-gov" {
  return region.startsWith("us-gov-") ? "aws-us-gov" : "aws";
}

export function flatten(state: Rec, prefix = ""): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(state)) {
    if (isObj(v)) Object.assign(out, flatten(v, `${prefix}${k}.`));
    else out[`${prefix}${k}`] = v;
  }
  return out;
}

export function setPath(state: Rec, path: string, value: unknown): void {
  let node = state;
  const parts = path.split(".");
  for (const p of parts.slice(0, -1)) {
    if (node[p] === undefined) node[p] = {};
    node = node[p];
    need(isObj(node), `change path ${JSON.stringify(path)} runs through a value`);
  }
  node[parts[parts.length - 1]] = value;
}

export const clone = <T>(v: T): T => structuredClone(v);

export function desiredState(cell: Rec, changes: Rec): Rec {
  const d = clone(cell.live);
  for (const [path, value] of Object.entries(changes)) setPath(d, path, value);
  return d;
}

export function major(v: unknown): number {
  need(typeof v === "number" && Number.isInteger(v) && v > 0, `bad engine_major ${JSON.stringify(v)}, expected a whole number such as 15`);
  return v;
}

export function vcpus(state: Rec): number {
  let total = 0;
  for (const [name, g] of Object.entries<Rec>(state.instances ?? {})) {
    need(g.class in VCPU, `instances ${name}: unknown instance class ${JSON.stringify(g.class)}`);
    need(Number.isInteger(g.count) && g.count >= 0, `instances ${name}: count must be a whole number`);
    total += g.count * VCPU[g.class];
  }
  return total;
}

export function ops(cell: Rec, changes: Rec): Rec[] {
  const live = flatten(cell.live);
  const out: Rec[] = [];
  for (const [path, to] of Object.entries(flatten(desiredState(cell, changes)))) {
    if (live[path] !== to) {
      const kind = path === "engine_major" ? "upgrade" : path.startsWith("components.") ? "component"
        : path.startsWith("instances.") ? "capacity" : path.startsWith("replicas.") ? "scale" : "config";
      out.push({ path, from: live[path] ?? null, to, kind });
    }
  }
  return out;
}

export function parseDoc(text: string): Doc {
  need(text.length <= MAX_BYTES, "document too large");
  let raw: any;
  try {
    raw = parseYaml(text);
  } catch (e) {
    throw new PlanError(`not valid YAML: ${String((e as Error).message).split("\n")[0]}`);
  }
  need(isObj(raw), "document must be a mapping");
  const cells = raw.cells;
  need(isObj(cells) && Object.keys(cells).length > 0, "cells must be a non-empty mapping");
  for (const [cid, c] of Object.entries<any>(cells)) {
    need(isObj(c), `cell ${cid}: must be a mapping`);
    need(REGIONS.includes(c.region), `cell ${cid}: region must be one of ${REGIONS.join(", ")}`);
    need(c.tier === "prod" || c.tier === "staging", `cell ${cid}: tier must be prod or staging`);
    need(Number.isInteger(c.traffic) && c.traffic >= 0 && c.traffic <= 100, `cell ${cid}: traffic must be a whole percent`);
    need(isObj(c.live), `cell ${cid}: live state is required`);
    need(Number.isInteger(c.quota_vcpu), `cell ${cid}: quota_vcpu is required`);
    major(c.live.engine_major);
    c.manual_overrides ??= [];
    c.dr_pair ??= null;
  }
  for (const [cid, c] of Object.entries<any>(cells)) {
    const p = c.dr_pair;
    need(p === null || (p in cells && cells[p].dr_pair === cid), `cell ${cid}: dr_pair must name a cell that points back`);
  }
  const routing = raw.routing ?? {};
  need(isObj(routing), "routing must be a mapping of tenant to cell");
  for (const [t, cid] of Object.entries<any>(routing)) need(typeof cid === "string" && cid in cells, `routing: tenant ${t} points at unknown cell ${JSON.stringify(cid)}`);
  const changes = raw.changes ?? {};
  need(isObj(changes), "changes must be a mapping of cell to {dotted.path: value}");
  for (const [cid, ch] of Object.entries<any>(changes)) need(cid in cells && isObj(ch), `changes: unknown cell ${JSON.stringify(cid)}`);
  const policy: Record<string, number> = { ...DEFAULT_POLICY, ...(raw.policy ?? {}) };
  need(Object.keys(DEFAULT_POLICY).every((k) => Number.isInteger(policy[k]) && policy[k] > 0), "policy values must be positive whole numbers");
  const doc: Doc = { title: String(raw.title ?? "change"), policy, cells, routing, changes: Object.fromEntries(Object.entries<Rec>(changes).map(([k, v]) => [k, { ...v }])), waves: null };
  const rollout = raw.rollout ?? "all-at-once";
  if (rollout !== "all-at-once") {
    need(isObj(rollout) && Array.isArray(rollout.waves), "rollout must be all-at-once or {waves: [[cell, ...], ...]}");
    const waves: any[] = rollout.waves;
    const seen: string[] = waves.flat();
    need(waves.every((w) => Array.isArray(w)) && seen.every((c) => c in cells), "rollout waves must list known cells");
    need(seen.length === new Set(seen).size, "a cell appears in more than one wave");
    const missing = Object.keys(cells).filter((c) => ops(cells[c], doc.changes[c] ?? {}).length > 0 && !seen.includes(c));
    need(missing.length === 0, `cells with changes but in no wave: ${missing.join(", ")}`);
    doc.waves = waves.map((w) => [...w]);
  }
  for (const [cid, c] of Object.entries(cells)) vcpus(desiredState(c, doc.changes[cid] ?? {}));
  return doc;
}

export const changedCells = (doc: Doc): string[] => Object.keys(doc.cells).filter((cid) => ops(doc.cells[cid], doc.changes[cid] ?? {}).length > 0);

export function waveList(doc: Doc): string[][] {
  const changed = new Set(changedCells(doc));
  if (doc.waves !== null) return doc.waves.map((w) => w.filter((c) => changed.has(c))).filter((w) => w.length > 0);
  return changed.size > 0 ? [[...changed]] : [];
}

export const dump = (obj: unknown): string => stringify(obj);
