import { type Contact, type EmailStatus, type Seniority, type SizeBand, generateContacts } from "./data.ts";

export interface Filter {
  text?: string;
  seniority?: Seniority[];
  industry?: string[];
  state?: string[];
  size?: SizeBand[];
  email?: EmailStatus[];
  verifiedWithinDays?: number;
}
export interface SearchRequest {
  filter: Filter;
  limit?: number;
  offset?: number;
}
export interface SearchResult {
  total: number;
  rows: Contact[];
  facets: Record<"industry" | "state" | "seniority" | "size", Record<string, number>>;
  ms: number;
}

const tokens = (s: string) => s.toLowerCase().match(/[a-z0-9]+/g) ?? [];

export class Index {
  readonly contacts: Contact[];
  private postings = new Map<string, Int32Array>();

  constructor(contacts: Contact[]) {
    this.contacts = contacts;
    const build = new Map<string, number[]>();
    for (const c of contacts) {
      for (const t of new Set(tokens(`${c.title} ${c.company} ${c.name}`))) {
        let l = build.get(t);
        if (!l) build.set(t, (l = []));
        l.push(c.id);
      }
    }
    for (const [t, l] of build) this.postings.set(t, Int32Array.from(l));
  }

  private candidates(text: string | undefined): Int32Array | null {
    const ts = tokens(text ?? "");
    if (!ts.length) return null;
    let lists = ts.map((t) => this.postings.get(t));
    if (lists.some((l) => !l)) return new Int32Array();
    const sorted = (lists as Int32Array[]).sort((a, b) => a.length - b.length);
    let cur = sorted[0]!;
    for (const next of sorted.slice(1)) {
      const set = new Set(next);
      cur = cur.filter((id) => set.has(id));
    }
    return cur;
  }

  search(req: SearchRequest): SearchResult {
    const t0 = performance.now();
    const f = req.filter;
    const has = <T>(xs: T[] | undefined, v: T) => !xs?.length || xs.includes(v);
    const ids = this.candidates(f.text);
    const pass = (c: Contact) =>
      has(f.seniority, c.seniority) &&
      has(f.industry, c.industry) &&
      has(f.state, c.state) &&
      has(f.size, c.size) &&
      has(f.email, c.email) &&
      (f.verifiedWithinDays === undefined || c.verifiedDaysAgo <= f.verifiedWithinDays);
    const facets = { industry: {}, state: {}, seniority: {}, size: {} } as SearchResult["facets"];
    const rows: Contact[] = [];
    const limit = Math.min(Math.max(req.limit ?? 20, 1), 100);
    const offset = Math.max(req.offset ?? 0, 0);
    let total = 0;
    const visit = (c: Contact) => {
      if (!pass(c)) return;
      if (total >= offset && rows.length < limit) rows.push(c);
      total++;
      for (const k of ["industry", "state", "seniority", "size"] as const) facets[k][c[k]] = (facets[k][c[k]] ?? 0) + 1;
    };
    if (ids) for (const id of ids) visit(this.contacts[id]!);
    else for (const c of this.contacts) visit(c);
    return { total, rows, facets, ms: Math.round((performance.now() - t0) * 100) / 100 };
  }
}

export const DEFAULT_SIZE = 150_000;
export const index = new Index(generateContacts(Number(process.env.CONTACTS ?? DEFAULT_SIZE)));
