import * as fs from 'node:fs';
import * as path from 'node:path';
import { CacheEntry } from './types';

export const cacheKey = (goal: string) => goal.toLowerCase().replace(/\s+/g, ' ').trim();

export class PlanCache {
  private m = new Map<string, CacheEntry>();
  constructor(private file: string | null = null) {
    if (file && fs.existsSync(file)) {
      try {
        for (const e of JSON.parse(fs.readFileSync(file, 'utf8')) as CacheEntry[]) this.m.set(e.key, e);
      } catch {
        this.m.clear();
      }
    }
  }
  get(goal: string): CacheEntry | undefined {
    const e = this.m.get(cacheKey(goal));
    return e ? structuredClone(e) : undefined;
  }
  put(e: CacheEntry): void {
    this.m.set(e.key, structuredClone(e));
    this.flush();
  }
  hit(goal: string): void {
    const e = this.m.get(cacheKey(goal));
    if (e) {
      e.hits++;
      this.flush();
    }
  }
  list(): CacheEntry[] {
    return [...this.m.values()].map((e) => structuredClone(e));
  }
  delete(goal: string): void {
    this.m.delete(cacheKey(goal));
    this.flush();
  }
  clear(): void {
    this.m.clear();
    this.flush();
  }
  private flush(): void {
    if (!this.file) return;
    try {
      fs.mkdirSync(path.dirname(this.file), { recursive: true });
      fs.writeFileSync(this.file, JSON.stringify([...this.m.values()]));
    } catch {
      /* cache stays in memory */
    }
  }
}
