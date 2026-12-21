export interface Message<T> {
  id: string;
  body: T;
  receives: number;
  visibleAt: number;
}

export class Queue<T> {
  private messages: Message<T>[] = [];
  readonly dlq: Message<T>[] = [];
  private nextId = 1;

  private readonly opts: { visibilityMs: number; maxReceives: number; now: () => number };

  constructor(opts: { visibilityMs: number; maxReceives: number; now: () => number }) {
    this.opts = opts;
  }

  send(body: T, dedupeId?: string): string {
    if (dedupeId !== undefined) {
      const dup = this.messages.find((m) => (m.body as { dedupeId?: string }).dedupeId === dedupeId);
      if (dup) return dup.id;
    }
    const id = `m${this.nextId++}`;
    this.messages.push({ id, body, receives: 0, visibleAt: 0 });
    return id;
  }

  receive(): Message<T> | undefined {
    const now = this.opts.now();
    for (const m of [...this.messages]) {
      if (m.visibleAt > now) continue;
      if (m.receives >= this.opts.maxReceives) {
        this.messages = this.messages.filter((x) => x !== m);
        this.dlq.push(m);
        continue;
      }
      m.receives++;
      m.visibleAt = now + this.opts.visibilityMs;
      return m;
    }
    return undefined;
  }

  delete(id: string): void {
    this.messages = this.messages.filter((m) => m.id !== id);
  }

  depth(): { waiting: number; dlq: number } {
    return { waiting: this.messages.length, dlq: this.dlq.length };
  }
}
