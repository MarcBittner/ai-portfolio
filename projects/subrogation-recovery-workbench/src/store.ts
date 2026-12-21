type Doc = Record<string, unknown>;
type Filter = Record<string, unknown>;

const OPS: Record<string, (v: unknown, arg: unknown) => boolean> = {
  $eq: (v, a) => v === a,
  $ne: (v, a) => v !== a,
  $gt: (v, a) => (v as number) > (a as number),
  $gte: (v, a) => (v as number) >= (a as number),
  $lt: (v, a) => (v as number) < (a as number),
  $lte: (v, a) => (v as number) <= (a as number),
  $in: (v, a) => (a as unknown[]).includes(v),
  $nin: (v, a) => !(a as unknown[]).includes(v),
  $exists: (v, a) => (v !== undefined) === a,
};

function get(d: Doc, path: string): unknown {
  return path.split(".").reduce<unknown>((o, k) => (o && typeof o === "object" ? (o as Doc)[k] : undefined), d);
}

export function matches(d: Doc, f: Filter): boolean {
  return Object.entries(f).every(([k, cond]) => {
    if (k === "$and") return (cond as Filter[]).every((c) => matches(d, c));
    if (k === "$or") return (cond as Filter[]).some((c) => matches(d, c));
    const v = get(d, k);
    if (cond && typeof cond === "object" && !Array.isArray(cond) && Object.keys(cond).every((o) => o.startsWith("$")))
      return Object.entries(cond).every(([op, arg]) => {
        const fn = OPS[op];
        if (!fn) throw new Error(`unsupported operator ${op}`);
        return fn(v, arg);
      });
    return v === cond;
  });
}

export class Collection<T extends Doc> {
  constructor(private docs: T[]) {}

  find(filter: Filter = {}, sort: Record<string, 1 | -1> = {}): T[] {
    const out = this.docs.filter((d) => matches(d, filter));
    const keys = Object.entries(sort);
    return out.sort((a, b) => {
      for (const [k, dir] of keys) {
        const x = get(a, k) as number | string;
        const y = get(b, k) as number | string;
        if (x !== y) return (x < y ? -1 : 1) * dir;
      }
      return 0;
    });
  }

  findOne(filter: Filter): T | undefined {
    return this.docs.find((d) => matches(d, filter));
  }

  updateOne(filter: Filter, set: Partial<T>): boolean {
    const d = this.findOne(filter);
    if (d) Object.assign(d, set);
    return !!d;
  }
}
