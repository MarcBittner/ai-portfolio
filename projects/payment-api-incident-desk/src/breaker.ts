export class CircuitBreaker {
  private results: boolean[] = [];
  private openUntil = 0;
  private pending: { at: number; ok: boolean }[] = [];
  private windowSize = 20;
  private cooldownMs = 10_000;

  report(at: number, ok: boolean): void {
    this.pending.push({ at, ok });
  }

  isOpen(now: number): boolean {
    this.settle(now);
    return now < this.openUntil;
  }

  private settle(now: number): void {
    if (!this.pending.length) return;
    const due = this.pending.filter((p) => p.at <= now);
    if (!due.length) return;
    this.pending = this.pending.filter((p) => p.at > now);
    for (const p of due.sort((a, b) => a.at - b.at)) {
      if (p.at < this.openUntil) continue;
      this.results.push(p.ok);
      if (this.results.length > this.windowSize) this.results.shift();
      const failed = this.results.filter((ok) => !ok).length;
      if (this.results.length === this.windowSize && failed >= this.windowSize / 2) {
        this.openUntil = p.at + this.cooldownMs;
        this.results = [];
      }
    }
  }
}
