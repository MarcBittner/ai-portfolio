export interface Submission {
  id: number;
  key: string;
  student: string;
  answer: string;
}

export type Release = "v141" | "v142";

export class SubmissionStore {
  private rows: Submission[] = [];
  private byKey = new Map<string, Submission>();
  private seq = 1;

  put(key: string, student: string, answer: string, release: Release): { row: Submission; deduped: boolean } {
    if (release === "v141") {
      const hit = this.byKey.get(key);
      if (hit) return { row: hit, deduped: true };
    }
    const row = { id: this.seq++, key, student, answer };
    this.rows.push(row);
    this.byKey.set(key, row);
    return { row, deduped: false };
  }

  list(): Submission[] {
    return [...this.rows];
  }

  duplicates(): number {
    const seen = new Set<string>();
    let dup = 0;
    for (const r of this.rows) {
      if (seen.has(r.key)) dup++;
      seen.add(r.key);
    }
    return dup;
  }
}

export class VisitorStores {
  private map = new Map<string, SubmissionStore>();
  constructor(private cap = 500) {}

  get(visitor: string): SubmissionStore {
    let s = this.map.get(visitor);
    if (!s) {
      if (this.map.size >= this.cap) this.map.delete(this.map.keys().next().value as string);
      s = new SubmissionStore();
      this.map.set(visitor, s);
    }
    return s;
  }
}
