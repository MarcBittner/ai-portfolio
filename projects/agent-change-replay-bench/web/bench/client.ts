import type { Shop } from './rules';
import type { BenchSeen } from './run';
import type { Files } from './sample';
import type { Ask, Tell } from './worker';

const STILL_MS = 10_000;
const BOOT_MS = 120_000;

/** Runs the bench in a worker. Code that never ends is stopped with the worker, and the next run gets a new one. */
export class BenchClient {
  private worker: Worker | null = null;
  private ready = false;
  private next = 1;
  private running: { id: number; resolve: (s: BenchSeen) => void; reject: (e: Error) => void; progress: (text: string) => void } | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;

  private boot(): Worker {
    this.ready = false;
    const worker = new Worker(new URL('./worker.ts', import.meta.url));
    worker.onmessage = ({ data }: MessageEvent<Tell>) => this.hear(data);
    worker.onerror = (e) => this.stop(e.message || 'The worker could not start.');
    return worker;
  }

  private hear(message: Tell) {
    if (message.type === 'php-ready') this.ready = true;
    this.watch();
    if (message.type === 'php-ready') { this.running?.progress('PHP 8.3 is running. Replaying the change.'); return; }
    if (this.running?.id !== message.id) return;
    if (message.type === 'progress') { this.running.progress(`Check ${message.done} of ${message.total}`); return; }
    clearTimeout(this.timer);
    const { resolve, reject } = this.running;
    this.running = null;
    if (message.type === 'done') resolve(message.seen); else reject(new Error(message.message));
  }

  private watch() {
    clearTimeout(this.timer);
    this.timer = setTimeout(
      () => this.stop(this.ready ? 'The change did not finish within 10 seconds, so the run was stopped. Look for a loop that never ends.' : 'PHP could not be loaded. Check the connection and run the checks again.'),
      this.ready ? STILL_MS : BOOT_MS,
    );
  }

  private stop(reason: string) {
    clearTimeout(this.timer);
    this.worker?.terminate();
    this.worker = null;
    const { running } = this;
    this.running = null;
    running?.reject(new Error(reason));
  }

  run(files: Files, shop: Shop, progress: (text: string) => void): Promise<BenchSeen> {
    if (this.running) this.stop('A newer run took over.');
    this.worker ??= this.boot();
    if (!this.ready) progress('Starting PHP 8.3 in this page. The first visit downloads about 4 MB.');
    return new Promise((resolve, reject) => {
      const id = this.next++;
      this.running = { id, resolve, reject, progress };
      this.watch();
      this.worker!.postMessage({ id, files, shop } satisfies Ask);
    });
  }

  close() { this.stop('Closed.'); }
}
