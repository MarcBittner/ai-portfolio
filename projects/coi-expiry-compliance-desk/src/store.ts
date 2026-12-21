import "mingo/init/system";
import { Query, aggregate } from "mingo";
import type { AnyObject } from "mingo/types";

export interface Stats { queries: number; docsScanned: number }

export class Collection<T extends { _id: string }> {
  readonly stats: Stats = { queries: 0, docsScanned: 0 };
  private indexes = new Map<string, Map<unknown, T[]>>();
  readonly name: string;
  readonly docs: T[];
  constructor(name: string, docs: T[]) {
    this.name = name;
    this.docs = docs;
  }

  ensureIndex(field: keyof T & string): void {
    const m = new Map<unknown, T[]>();
    for (const d of this.docs) {
      const k = d[field];
      const list = m.get(k);
      if (list) list.push(d);
      else m.set(k, [d]);
    }
    this.indexes.set(field, m);
  }

  find(criteria: AnyObject): T[] {
    this.stats.queries++;
    this.stats.docsScanned += this.docs.length;
    return new Query(criteria).find(this.docs as unknown as AnyObject[]).all() as unknown as T[];
  }

  findByIndex(field: keyof T & string, value: unknown): T[] {
    this.stats.queries++;
    const hit = this.indexes.get(field)?.get(value) ?? [];
    this.stats.docsScanned += hit.length;
    return hit;
  }

  aggregate(pipeline: AnyObject[]): AnyObject[] {
    this.stats.queries++;
    this.stats.docsScanned += this.docs.length;
    return aggregate(this.docs as unknown as AnyObject[], pipeline);
  }

  resetStats(): void {
    this.stats.queries = 0;
    this.stats.docsScanned = 0;
  }
}
