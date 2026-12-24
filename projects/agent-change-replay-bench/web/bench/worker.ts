import { type Php, wrapPhp } from './php';
import type { Shop } from './rules';
import { type BenchSeen, runBench } from './run';
import type { Files } from './sample';

export interface Ask { id: number; files: Files; shop: Shop }
export type Tell = { type: 'php-ready' } | { type: 'progress'; id: number; done: number; total: number } | { type: 'done'; id: number; seen: BenchSeen } | { type: 'failed'; id: number; message: string };

const tell = (message: Tell) => self.postMessage(message);

async function start(): Promise<Php> {
  // The browser build of PHP looks for a canvas while it loads. A worker has no page, and PHP here draws nothing.
  const page = { getElementById: () => null, addEventListener: () => undefined, removeEventListener: () => undefined, body: null };
  Object.assign(self, { window: self, document: page });
  const base = `${self.location.origin}/php`;
  const { PhpBase } = await import(/* webpackIgnore: true */ `${base}/PhpBase.mjs`);
  const sharedLibs = [
    { name: 'php8.3-sqlite.so', url: `${base}/php8.3-sqlite.so`, ini: true },
    { name: 'php8.3-pdo-sqlite.so', url: `${base}/php8.3-pdo-sqlite.so`, ini: true },
    { name: 'libsqlite3.so', url: `${base}/libsqlite3.so` },
  ];
  const php = await wrapPhp(new PhpBase(import(/* webpackIgnore: true */ `${base}/php8.3-web.mjs`), { version: '8.3', sharedLibs }));
  tell({ type: 'php-ready' });
  return php;
}

const php = start();
let queue: Promise<unknown> = Promise.resolve();

self.onmessage = ({ data }: MessageEvent<Ask>) => {
  const { id, files, shop } = data;
  queue = queue.then(async () => {
    try {
      tell({ type: 'done', id, seen: await runBench(files, shop, await php, (done, total) => tell({ type: 'progress', id, done, total })) });
    } catch (e) {
      tell({ type: 'failed', id, message: e instanceof Error ? e.message : String(e) });
    }
  });
};
