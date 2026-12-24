import { parse, parseAllDocuments } from "yaml";
import type { Obj } from "./patch";
import { cpu, InputError, mem, yamlProblem } from "./quantity";

export interface Usage { busyCpu: number; peakMem: number }
export interface Price { onDemand: number; spot: number | null }
export interface Proposal { id: string; title: string; claimed: number; days: number; patches: Obj[] }

export function parseCluster(text: string): Obj[] {
  const docs: Obj[] = [];
  for (const d of parseAllDocuments(text)) {
    if ("errors" in d && d.errors.length) throw new InputError(`Cluster file: ${yamlProblem(d.errors[0].message)}`);
    const o = (d as { toJS(): unknown }).toJS() as Obj | null;
    if (!o) continue;
    const items = String(o.kind).endsWith("List") && Array.isArray(o.items) ? o.items : [o];
    for (const i of items) {
      if (!i?.kind || !i.metadata?.name) throw new InputError("Cluster file: an object has no kind or no metadata.name");
      docs.push(i);
    }
  }
  return docs;
}

function rows(text: string, what: string, columns: string[]): string[][] {
  const lines = text.split(/\r?\n/).map((l, i) => ({ l: l.trim(), n: i + 1 })).filter((x) => x.l && !x.l.startsWith("#"));
  const head = lines.shift()?.l.split(",").map((c) => c.trim()) ?? [];
  if (head.join() !== columns.join()) throw new InputError(`${what}: the first line must be ${columns.join(",")}`);
  return lines.map(({ l, n }) => {
    const c = l.split(",").map((x) => x.trim());
    if (c.length !== columns.length) throw new InputError(`${what}, line ${n}: expected ${columns.length} columns, found ${c.length}`);
    return [...c, String(n)];
  });
}

export function parseUsage(text: string): Map<string, Usage> {
  const out = new Map<string, Usage>();
  for (const [ns, name, c, m, n] of rows(text, "Usage file", ["namespace", "workload", "busy_cpu", "peak_memory"])) {
    try {
      out.set(`${ns}/${name}`, { busyCpu: cpu(c), peakMem: mem(m) });
    } catch (e) {
      throw new InputError(`Usage file, line ${n}: ${(e as Error).message}`);
    }
  }
  return out;
}

export function parsePrices(text: string): Map<string, Price> {
  const out = new Map<string, Price>();
  for (const [type, od, spot, n] of rows(text, "Price file", ["instance_type", "on_demand", "spot"])) {
    const p = { onDemand: Number(od), spot: spot === "" ? null : Number(spot) };
    if (od === "" || !(p.onDemand >= 0) || !(p.spot === null || p.spot >= 0)) throw new InputError(`Price file, line ${n}: prices must be numbers in dollars an hour`);
    out.set(type, p);
  }
  return out;
}

export function parsePatches(text: string): Obj[] {
  let v: unknown;
  try {
    v = parse(text);
  } catch (e) {
    throw new InputError(`Patch: ${yamlProblem((e as Error).message)}`);
  }
  if (!Array.isArray(v) || !v.length || !v.every((p) => p?.kind && p.metadata?.name)) {
    throw new InputError("Patch: expected a list of patches, each with kind and metadata.name");
  }
  return v;
}

export function parseProposals(text: string): Proposal[] {
  let v: unknown;
  try {
    v = parse(text) ?? [];
  } catch (e) {
    throw new InputError(`Changes file: ${yamlProblem((e as Error).message)}`);
  }
  if (!Array.isArray(v)) throw new InputError("Changes file: expected a list of changes");
  if (v.length > 10) throw new InputError(`Changes file: ${v.length} changes, the limit is 10 in one review`);
  const seen = new Set<string>();
  return v.map((p: Obj, i) => {
    const at = `Changes file, change ${i + 1}`;
    if (!p?.id || !p.title) throw new InputError(`${at}: needs an id and a title`);
    if (seen.has(String(p.id))) throw new InputError(`${at}: the id ${p.id} is used twice`);
    seen.add(String(p.id));
    if (!Array.isArray(p.patches) || !p.patches.length || !p.patches.every((x: Obj) => x?.kind && x.metadata?.name)) {
      throw new InputError(`${at}: needs patches, each with kind and metadata.name`);
    }
    const [claimed, days] = [Number(p.claimed ?? 0), Number(p.days ?? 0)];
    if (!Number.isFinite(claimed) || !(days >= 0)) throw new InputError(`${at}: claimed and days must be numbers`);
    return { id: String(p.id), title: String(p.title), claimed, days, patches: p.patches };
  });
}
