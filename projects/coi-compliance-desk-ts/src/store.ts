import type { Certificate, AuditEvent } from "./types.ts";

export type Filter = Record<string, unknown>;
export interface FindOptions {
  sort?: Record<string, 1 | -1>;
  limit?: number;
  skip?: number;
}
export interface Explain {
  docsExamined: number;
  docsReturned: number;
  index: string | null;
  ms: number;
}

export interface Collection<T extends { _id: string }> {
  insertMany(docs: T[]): Promise<void>;
  insertOne(doc: T): Promise<void>;
  updateOne(id: string, set: Partial<T>): Promise<boolean>;
  find(filter: Filter, opts?: FindOptions): Promise<T[]>;
  count(filter: Filter): Promise<number>;
  groupCount(filter: Filter, by: string): Promise<Record<string, number>>;
  explain(filter: Filter, opts?: FindOptions, forceScan?: boolean): Promise<Explain>;
  createIndex(keys: string[]): Promise<void>;
}

export interface Store {
  readonly kind: "memory" | "mongodb";
  certificates: Collection<Certificate>;
  audit: Collection<AuditEvent>;
  close(): Promise<void>;
}

type Doc = Record<string, unknown>;

function matchValue(v: unknown, cond: unknown): boolean {
  if (cond && typeof cond === "object" && !Array.isArray(cond)) {
    for (const [op, arg] of Object.entries(cond as Doc)) {
      const a = arg as string | number;
      const x = v as string | number;
      if (op === "$lt" && !(x < a)) return false;
      else if (op === "$lte" && !(x <= a)) return false;
      else if (op === "$gt" && !(x > a)) return false;
      else if (op === "$gte" && !(x >= a)) return false;
      else if (op === "$ne" && x === a) return false;
      else if (op === "$in" && !(arg as unknown[]).includes(v)) return false;
      else if (!["$lt", "$lte", "$gt", "$gte", "$ne", "$in"].includes(op)) throw new Error(`unsupported operator ${op}`);
    }
    return true;
  }
  return v === cond;
}

export function matches(doc: Doc, filter: Filter): boolean {
  return Object.entries(filter).every(([k, c]) => matchValue(doc[k], c));
}

function lowerBound(arr: Doc[], key: string, value: string | number, strict: boolean): number {
  let lo = 0;
  let hi = arr.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    const v = arr[mid][key] as string | number;
    if (strict ? v <= value : v < value) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export class MemoryCollection<T extends { _id: string }> implements Collection<T> {
  private docs: T[] = [];
  private byId = new Map<string, T>();
  private indexKeys: string[] | null = null;
  private buckets = new Map<string, T[]>();

  async insertMany(docs: T[]): Promise<void> {
    for (const d of docs) this.put(d);
    this.resort();
  }
  async insertOne(doc: T): Promise<void> {
    this.put(doc);
    this.resort();
  }
  private put(d: T) {
    if (this.byId.has(d._id)) throw new Error(`duplicate key ${d._id}`);
    this.docs.push(d);
    this.byId.set(d._id, d);
  }
  private resort() {
    if (!this.indexKeys) return;
    const [eq, range] = this.indexKeys;
    this.buckets = new Map();
    for (const d of this.docs) {
      const k = String((d as Doc)[eq]);
      const b = this.buckets.get(k);
      if (b) b.push(d);
      else this.buckets.set(k, [d]);
    }
    if (range) for (const b of this.buckets.values()) b.sort((x, y) => ((x as Doc)[range] as string) < ((y as Doc)[range] as string) ? -1 : 1);
  }
  async updateOne(id: string, set: Partial<T>): Promise<boolean> {
    const d = this.byId.get(id);
    if (!d) return false;
    const rangeKey = this.indexKeys?.[1];
    const touchesIndex = rangeKey !== undefined && rangeKey in (set as Doc);
    Object.assign(d, set);
    if (touchesIndex) this.resort();
    return true;
  }
  async createIndex(keys: string[]): Promise<void> {
    this.indexKeys = keys;
    this.resort();
  }

  private candidates(filter: Filter, forceScan = false): { rows: T[]; index: string | null } {
    const ik = this.indexKeys;
    if (!ik || forceScan) return { rows: this.docs, index: null };
    const [eq, range] = ik;
    const eqVal = filter[eq];
    if (typeof eqVal !== "string") return { rows: this.docs, index: null };
    let rows = this.buckets.get(eqVal) ?? [];
    const name = ik.join("_");
    const cond = range ? filter[range] : undefined;
    if (cond && typeof cond === "object" && !Array.isArray(cond)) {
      const c = cond as Record<string, string | number>;
      let from = 0;
      let to = rows.length;
      if (c.$gte !== undefined) from = lowerBound(rows as Doc[], range, c.$gte, false);
      if (c.$gt !== undefined) from = Math.max(from, lowerBound(rows as Doc[], range, c.$gt, true));
      if (c.$lt !== undefined) to = Math.min(to, lowerBound(rows as Doc[], range, c.$lt, false));
      if (c.$lte !== undefined) to = Math.min(to, lowerBound(rows as Doc[], range, c.$lte, true));
      rows = rows.slice(from, Math.max(from, to));
    }
    return { rows, index: name };
  }

  private run(filter: Filter, opts: FindOptions = {}, forceScan = false) {
    const t0 = performance.now();
    const { rows, index } = this.candidates(filter, forceScan);
    let out = rows.filter((d) => matches(d as Doc, filter));
    if (opts.sort) {
      const [[k, dir]] = Object.entries(opts.sort);
      out = [...out].sort((a, b) => (((a as Doc)[k] as string) < ((b as Doc)[k] as string) ? -dir : ((a as Doc)[k] as string) > ((b as Doc)[k] as string) ? dir : 0));
    }
    const skip = opts.skip ?? 0;
    out = out.slice(skip, opts.limit === undefined ? undefined : skip + opts.limit);
    return { out, explain: { docsExamined: rows.length, docsReturned: out.length, index, ms: performance.now() - t0 } };
  }

  async find(filter: Filter, opts?: FindOptions): Promise<T[]> {
    return this.run(filter, opts).out.map((d) => ({ ...d }));
  }
  async count(filter: Filter): Promise<number> {
    return this.candidates(filter).rows.filter((d) => matches(d as Doc, filter)).length;
  }
  async groupCount(filter: Filter, by: string): Promise<Record<string, number>> {
    const out: Record<string, number> = {};
    for (const d of this.candidates(filter).rows) {
      if (!matches(d as Doc, filter)) continue;
      const k = String((d as Doc)[by]);
      out[k] = (out[k] ?? 0) + 1;
    }
    return out;
  }
  async explain(filter: Filter, opts?: FindOptions, forceScan = false): Promise<Explain> {
    return this.run(filter, opts, forceScan).explain;
  }
}

export function memoryStore(): Store {
  return {
    kind: "memory",
    certificates: new MemoryCollection<Certificate>(),
    audit: new MemoryCollection<AuditEvent>(),
    async close() {},
  };
}
