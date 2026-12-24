import { randomUUID } from 'node:crypto';
import { HttpException, Injectable } from '@nestjs/common';
import type { OnApplicationBootstrap, OnModuleDestroy } from '@nestjs/common';

export type TaskKind = 'map' | 'pairs' | 'kill' | 'replay';
/** How many of a kind run at the same time. The others stand in line and see their place. */
const PLACES: Record<TaskKind, number> = { map: 1, pairs: 1, kill: 3, replay: 1 };
const LONGEST_LINE = 30;
const KEEP_MS = 60 * 60_000;
/** The page asks for its run three times a second. After this silence nobody is there. */
const UNWATCHED_MS = Number(process.env.UNWATCHED_MS ?? 20_000);

export interface Task {
  id: string;
  kind: TaskKind;
  browser: string;
  state: 'waiting' | 'running' | 'done' | 'failed' | 'stopped';
  progress: unknown;
  result: unknown;
  error: string | null;
  createdAt: number;
  askedAt: number;
  stop: AbortController;
  finished: Promise<void>;
}

@Injectable()
export class Tasks implements OnApplicationBootstrap, OnModuleDestroy {
  private timer?: NodeJS.Timeout;
  private readonly all = new Map<string, Task>();
  private readonly lines: Record<TaskKind, { task: Task; begin: () => void }[]> = { map: [], pairs: [], kill: [], replay: [] };
  private readonly running: Record<TaskKind, number> = { map: 0, pairs: 0, kill: 0, replay: 0 };

  onApplicationBootstrap() {
    this.timer = setInterval(() => this.stopUnwatched(), 1000);
  }
  onModuleDestroy() {
    clearInterval(this.timer);
  }
  private stopUnwatched(now = Date.now()) {
    for (const t of this.all.values()) if (t.kind !== 'replay' && this.isOpen(t) && now - t.askedAt > UNWATCHED_MS) this.stop(t);
  }

  /** A visitor has one of each kind. A new one replaces the old one. */
  stopKind(kind: TaskKind, browser: string) {
    for (const t of this.all.values()) if (t.browser === browser && t.kind === kind && this.isOpen(t)) this.stop(t);
  }

  start(kind: TaskKind, browser: string, work: (task: Task) => Promise<unknown>): Task {
    if (this.lines[kind].length >= LONGEST_LINE) throw new HttpException('Too many people are in line. Try again in a minute.', 429);
    this.stopKind(kind, browser);
    let finish!: () => void;
    const task: Task = {
      id: randomUUID(), kind, browser, state: 'waiting', progress: null, result: null, error: null,
      createdAt: Date.now(), askedAt: Date.now(), stop: new AbortController(), finished: new Promise((r) => (finish = r)),
    };
    this.all.set(task.id, task);
    const begin = () => {
      this.running[kind]++;
      task.state = 'running';
      work(task)
        .then(
          (result) => {
            if (task.state === 'running') Object.assign(task, { state: 'done', result });
          },
          (error: unknown) => {
            if (task.stop.signal.aborted) return;
            console.error(`${kind} failed`, error);
            Object.assign(task, { state: 'failed', error: error instanceof Error ? error.message.split('\n').at(-1) : String(error) });
          },
        )
        .finally(() => {
          this.running[kind]--;
          finish();
          this.next(kind);
        });
    };
    this.lines[kind].push({ task, begin });
    this.next(kind);
    return task;
  }
  private next(kind: TaskKind) {
    while (this.running[kind] < PLACES[kind]) {
      const first = this.lines[kind].shift();
      if (!first) return;
      first.begin();
    }
  }
  private isOpen = (t: Task) => t.state === 'waiting' || t.state === 'running';

  stop(task: Task) {
    if (!this.isOpen(task)) return;
    task.state = 'stopped';
    task.stop.abort();
    this.lines[task.kind] = this.lines[task.kind].filter((l) => l.task !== task);
  }
  stopAll(browser: string) {
    for (const [id, t] of this.all) {
      if (t.browser !== browser) continue;
      this.stop(t);
      this.all.delete(id);
    }
  }
  /** Another visitor's task does not exist for you. */
  find(id: string, browser: string): Task | undefined {
    const t = this.all.get(id);
    if (t?.browser !== browser) return undefined;
    t.askedAt = Date.now();
    return t;
  }
  view(t: Task) {
    const place = this.lines[t.kind].findIndex((l) => l.task === t) + 1;
    return { id: t.id, kind: t.kind, state: t.state, place, progress: t.progress, result: t.result, error: t.error };
  }
  drop = (t: Task) => this.all.delete(t.id);
  forgetOld(now = Date.now()) {
    for (const [id, t] of this.all) if (!this.isOpen(t) && now - t.createdAt > KEEP_MS) this.all.delete(id);
  }
}
