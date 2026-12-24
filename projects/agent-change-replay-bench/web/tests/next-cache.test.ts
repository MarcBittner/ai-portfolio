import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { NextCache } from '../bench/next-cache';

type Cached = (fn: (...args: any[]) => Promise<unknown>, keys?: string[], options?: { tags?: string[]; revalidate?: number | false }) => (...args: any[]) => Promise<unknown>;
interface Server { at: number; cached: Cached; request<T>(body: () => Promise<T>): Promise<T>; clear(tag: string): Promise<void> }

const load = createRequire(import.meta.url);

/** The unstable_cache of the installed Next.js, on its own incremental cache, with requests set up as the App Router does. */
function realNext(): Server {
  (globalThis as any).AsyncLocalStorage ??= load('node:async_hooks').AsyncLocalStorage;
  const { unstable_cache } = load('next/dist/server/web/spec-extension/unstable-cache.js');
  const { workAsyncStorage } = load('next/dist/server/app-render/work-async-storage.external.js');
  const { IncrementalCache } = load('next/dist/server/lib/incremental-cache/index.js');
  const { nodeFs } = load('next/dist/server/lib/node-fs-methods.js');
  const incrementalCache = new IncrementalCache({
    fs: nodeFs, serverDistDir: join(tmpdir(), 'no-next-build-here'),
    dev: false, minimalMode: false, requestHeaders: {}, fetchCacheKeyPrefix: '', maxMemoryCacheSize: 1_000_000, flushToDisk: false,
    getPrerenderManifest: () => ({ version: 4, routes: {}, dynamicRoutes: {}, notFoundRoutes: [], preview: { previewModeId: 'x' } }),
  });
  const server: Server = {
    at: 0,
    cached: unstable_cache,
    async request(body) {
      vi.setSystemTime(server.at);
      const store: any = { route: '/p', incrementalCache, pendingRevalidates: undefined, isRevalidate: false };
      const result = await workAsyncStorage.run(store, body);
      await Promise.all(Object.values(store.pendingRevalidates ?? {}));
      return result as never;
    },
    async clear(tag) { vi.setSystemTime(server.at); await incrementalCache.revalidateTag(tag); },
  };
  return server;
}

function bench(): Server {
  const cache = new NextCache(() => server.at);
  const server: Server = {
    at: 0,
    cached: cache.unstable_cache as Cached,
    async request(body) { const r = await body(); await cache.settle(); return r; },
    async clear(tag) { cache.revalidateTag(tag); },
  };
  return server;
}

async function story(server: Server): Promise<unknown[]> {
  const log: unknown[] = [];
  const start = Date.parse('2026-04-10T17:00:00Z');
  let calls = 0;
  const visit = async (minute: number, who: string, keys: string[], args: unknown[] = [], fail = false) => {
    server.at = start + minute * 60_000;
    const read = server.cached(async () => { calls += 1; if (fail) throw new Error('down'); return `${who} ${calls}`; }, keys, { tags: ['price:A'], revalidate: 3600 });
    log.push(await server.request(() => read(...args).catch((e: Error) => e.message)));
  };
  await visit(0, 'harbor', ['p', 'A']);
  await visit(1, 'pine', ['p', 'A']); // same key, other buyer
  await visit(2, 'pine', ['p', 'pine', 'A']);
  await visit(3, 'pine', ['p', 'A'], ['pine']); // an argument is part of the key
  await visit(61, 'harbor', ['p', 'A']); // too old: served once more, refreshed behind it
  await visit(62, 'harbor', ['p', 'A']);
  server.at += 60_000; await server.clear('product:A'); // a tag nobody carries
  await visit(64, 'harbor', ['p', 'A']);
  server.at += 60_000; await server.clear('price:A');
  await visit(66, 'harbor', ['p', 'A']);
  await visit(67, 'mesa', ['q'], [], true); // an error is not kept
  await visit(68, 'mesa', ['q']);
  return [...log, calls];
}

describe('the page cache used by the checks', () => {
  it('answers a whole story as the installed Next.js does', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    // Next.js reads the age of an entry from here.
    vi.spyOn(performance, 'now').mockImplementation(() => Date.now() - performance.timeOrigin);
    try {
      const real = await story(realNext());
      expect(real).toEqual(['harbor 1', 'harbor 1', 'pine 2', 'pine 3', 'harbor 1', 'harbor 4', 'harbor 4', 'harbor 5', 'down', 'mesa 7', 7]);
      expect(await story(bench())).toEqual(real);
    } finally { vi.restoreAllMocks(); vi.useRealTimers(); }
  });
});
