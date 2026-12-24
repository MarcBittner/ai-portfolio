/**
 * Follows `unstable_cache` and `revalidateTag` of Next.js 15 as a server uses them: the key is the callback's text, the key
 * parts and the arguments, an entry past `revalidate` is still served once while it is refreshed, and errors are not kept.
 * tests/next-cache.test.ts holds this file to the behaviour of the installed Next.js package.
 */
export interface Hit { key: string; tags: string[]; writtenAt: number; writtenBy: string | null; writtenOn: number }
interface Entry extends Hit { body: string | undefined; keepMs: number }
export interface CacheTrace { hits: Hit[]; writes: number; announced: string[] }
interface Options { tags?: string[]; revalidate?: number | false }

const YEAR = 31_536_000;

export class NextCache {
  private entries = new Map<string, Entry>();
  private refreshing: Promise<void>[] = [];
  readonly trace: CacheTrace = { hits: [], writes: 0, announced: [] };
  /** Above zero while a cached function runs: Next.js forbids reading cookies there. */
  inside = 0;
  viewer: string | null = null;
  step = 0;

  constructor(private readonly now: () => number) {}

  unstable_cache = <A extends unknown[], R>(fn: (...args: A) => Promise<R>, keyParts?: string[], options: Options = {}) => {
    if (options.revalidate === 0) throw new Error('unstable_cache() does not take revalidate: 0. Use false or a number above 0.');
    const tags = options.tags ?? [];
    return async (...args: A): Promise<R> => {
      const id = `${fn.toString()}-${Array.isArray(keyParts) && keyParts.join(',')}-${JSON.stringify(args)}`;
      const run = async (): Promise<R> => {
        this.inside += 1;
        try { return await fn(...args); } finally { this.inside -= 1; }
      };
      const keep = (value: R) => {
        this.trace.writes += 1;
        this.entries.set(id, {
          key: [...(keyParts ?? []), ...args.map((a) => JSON.stringify(a))].join(', '), tags, body: JSON.stringify(value),
          writtenAt: this.now(), writtenBy: this.viewer, writtenOn: this.step,
          keepMs: (typeof options.revalidate === 'number' ? options.revalidate : YEAR) * 1000,
        });
      };
      const entry = this.inside === 0 ? this.entries.get(id) : undefined;
      if (entry) {
        const { body, keepMs, ...hit } = entry;
        this.trace.hits.push(hit);
        if (this.now() - entry.writtenAt > keepMs) this.refreshing.push(run().then(keep, () => undefined));
        return (body === undefined ? undefined : JSON.parse(body)) as R;
      }
      const value = await run();
      keep(value);
      return value;
    };
  };

  revalidateTag = (tag: string) => {
    this.trace.announced.push(tag);
    for (const [id, entry] of this.entries) if (entry.tags.includes(tag)) this.entries.delete(id);
  };

  /** Next.js finishes background refreshes after the response has gone out. */
  async settle() {
    await Promise.all(this.refreshing.splice(0));
  }
}
