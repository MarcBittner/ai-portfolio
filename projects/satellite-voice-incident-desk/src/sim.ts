/** Virtual clock: a whole call with its retransmissions runs in microseconds and always the same way. */
export class Sim {
  now = 0;
  private queue: { at: number; order: number; run: () => void }[] = [];
  private order = 0;

  after(ms: number, run: () => void): void {
    this.queue.push({ at: this.now + ms, order: this.order++, run });
  }

  drain(limitMs = 120_000): void {
    for (;;) {
      this.queue.sort((a, b) => a.at - b.at || a.order - b.order);
      const next = this.queue.shift();
      if (!next || next.at > limitMs) return;
      this.now = next.at;
      next.run();
    }
  }
}
