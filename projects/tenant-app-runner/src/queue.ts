import type { ShopLive } from "./load.js";

export interface Live { off?: ShopLive; on?: ShopLive }

export interface Job<T> {
  id: string;
  state: "waiting" | "running" | "done" | "failed";
  live: Live;
  work: (live: Live) => Promise<T>;
  result?: T;
}

/** Load runs go one at a time: two at once would spoil each other's measurements. */
export class RunQueue<T> {
  private waiting: Job<T>[] = [];
  private active?: Job<T>;

  constructor(private maxWaiting: number) {}

  add(job: Job<T>): boolean {
    if (this.waiting.length >= this.maxWaiting) return false;
    this.waiting.push(job);
    void this.next();
    return true;
  }

  ahead(job: Job<T>) {
    return this.waiting.indexOf(job) + (this.active ? 1 : 0);
  }

  drop(job: Job<T>) {
    this.waiting = this.waiting.filter((j) => j !== job);
  }

  private async next() {
    if (this.active) return;
    const job = this.waiting.shift();
    if (!job) return;
    this.active = job;
    job.state = "running";
    try {
      job.result = await job.work(job.live);
      job.state = "done";
    } catch (e) {
      console.error("load run failed", e);
      job.state = "failed";
    }
    this.active = undefined;
    void this.next();
  }
}
