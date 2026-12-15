export interface Volume {
  n: number;
  data: Uint8Array;
}

export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function idx(n: number, x: number, y: number, z: number): number {
  return x + n * (y + n * z);
}

export function makeVolume(seed: number, n = 48): Volume {
  const rnd = mulberry32(seed);
  const data = new Uint8Array(n * n * n);
  const c = (n - 1) / 2;
  const blobs = Array.from({ length: 3 }, () => ({
    x: c + (rnd() - 0.5) * n * 0.4,
    y: c + (rnd() - 0.5) * n * 0.4,
    z: c + (rnd() - 0.5) * n * 0.4,
    r: n * (0.06 + rnd() * 0.05),
  }));
  for (let z = 0; z < n; z++) {
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const dx = (x - c) / (n * 0.42);
        const dy = (y - c) / (n * 0.42);
        const dz = (z - c) / (n * 0.34);
        const body = dx * dx + dy * dy + dz * dz;
        if (body > 1) continue;
        let v = 70 + (1 - body) * 40 + rnd() * 18;
        for (const b of blobs) {
          const d = Math.hypot(x - b.x, y - b.y, z - b.z);
          if (d < b.r) v = 205 - (d / b.r) * 40;
        }
        data[idx(n, x, y, z)] = Math.min(255, Math.round(v));
      }
    }
  }
  return { n, data };
}
