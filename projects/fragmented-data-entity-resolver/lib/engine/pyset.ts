// Entity links are listed in the order CPython's set of (i, j) tuples yields them, so the output matches the Python version exactly.
const M64 = (1n << 64n) - 1n;
const P1 = 11400714785074694791n;
const P2 = 14029467366897019727n;
const P5 = 2870177450012600261n;
const LINEAR = 9;

function hash2(i: number, j: number): bigint {
  let acc = P5;
  for (const lane of [BigInt(i), BigInt(j)]) {
    acc = (acc + lane * P2) & M64;
    acc = ((acc << 31n) | (acc >> 33n)) & M64;
    acc = (acc * P1) & M64;
  }
  acc = (acc + (2n ^ (P5 ^ 3527539n))) & M64;
  return acc === M64 ? 1546275796n : acc;
}

interface Slot { i: number; j: number; h: bigint }

export class PairSet {
  private table: (Slot | null)[] = new Array(8).fill(null);
  private mask = 7;
  private used = 0;

  add(i: number, j: number): void {
    const h = hash2(i, j);
    const m = BigInt(this.mask);
    let idx = Number(h & m);
    let perturb = h;
    for (;;) {
      const probes = idx + LINEAR <= this.mask ? LINEAR : 0;
      for (let k = 0; k <= probes; k++) {
        const e = this.table[idx + k];
        if (!e) {
          this.table[idx + k] = { i, j, h };
          this.used++;
          if (this.used * 5 >= this.mask * 3) this.resize(this.used * 4);
          return;
        }
        if (e.h === h && e.i === i && e.j === j) return;
      }
      perturb >>= 5n;
      idx = Number((BigInt(idx) * 5n + 1n + perturb) & m);
    }
  }

  private resize(minused: number): void {
    let size = 8;
    while (size <= minused) size <<= 1;
    const old = this.table;
    this.table = new Array(size).fill(null);
    this.mask = size - 1;
    for (const e of old) if (e) this.insertClean(e);
  }

  private insertClean(e: Slot): void {
    const m = BigInt(this.mask);
    let idx = Number(e.h & m);
    let perturb = e.h;
    for (;;) {
      if (!this.table[idx]) { this.table[idx] = e; return; }
      if (idx + LINEAR <= this.mask) {
        for (let k = 1; k <= LINEAR; k++) if (!this.table[idx + k]) { this.table[idx + k] = e; return; }
      }
      perturb >>= 5n;
      idx = Number((BigInt(idx) * 5n + 1n + perturb) & m);
    }
  }

  get size(): number { return this.used; }

  items(): [number, number][] {
    return this.table.flatMap((e) => (e ? [[e.i, e.j] as [number, number]] : []));
  }
}
