/** Outbound connections shared by every institution: a slow one can starve the rest. */
export class ConnectionPool {
  private freeAt: number[];

  constructor(size: number) {
    this.freeAt = new Array(size).fill(0);
  }

  earliestStart(at: number): number {
    return Math.max(at, this.freeAt[0]!);
  }

  reserve(at: number, durationMs: number): number {
    const heap = this.freeAt;
    const start = Math.max(at, heap[0]!);
    heap[0] = start + durationMs;
    let i = 0;
    for (;;) {
      let least = i;
      const l = 2 * i + 1;
      const r = l + 1;
      if (l < heap.length && heap[l]! < heap[least]!) least = l;
      if (r < heap.length && heap[r]! < heap[least]!) least = r;
      if (least === i) return start;
      [heap[i], heap[least]] = [heap[least]!, heap[i]!];
      i = least;
    }
  }
}
