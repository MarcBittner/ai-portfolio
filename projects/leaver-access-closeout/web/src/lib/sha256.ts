/** Written out because the browser's own digest is missing on plain http addresses. */
const primes = (n: number) => { const p: number[] = []; for (let i = 2; p.length < n; i++) if (p.every((q) => i % q)) p.push(i); return p; };
const frac = (x: number) => ((x - Math.floor(x)) * 2 ** 32) | 0;
const K = primes(64).map((p) => frac(Math.cbrt(p))), H0 = primes(8).map((p) => frac(Math.sqrt(p)));
const rot = (x: number, n: number) => (x >>> n) | (x << (32 - n));

export function sha256(data: string | Uint8Array): string {
  const m = typeof data === "string" ? new TextEncoder().encode(data) : data;
  const buf = new Uint8Array(((m.length + 72) >> 6) << 6);
  buf.set(m); buf[m.length] = 0x80;
  const view = new DataView(buf.buffer);
  view.setUint32(buf.length - 8, Math.floor(m.length / 2 ** 29)); view.setUint32(buf.length - 4, m.length << 3);
  const h = [...H0], w = new Int32Array(64);
  for (let o = 0; o < buf.length; o += 64) {
    for (let i = 0; i < 64; i++) w[i] = i < 16 ? view.getInt32(o + i * 4)
      : w[i - 16] + (rot(w[i - 15], 7) ^ rot(w[i - 15], 18) ^ (w[i - 15] >>> 3)) + w[i - 7] + (rot(w[i - 2], 17) ^ rot(w[i - 2], 19) ^ (w[i - 2] >>> 10));
    let [a, b, c, d, e, f, g, k] = h;
    for (let i = 0; i < 64; i++) {
      const t1 = (k + (rot(e, 6) ^ rot(e, 11) ^ rot(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
      const t2 = ((rot(a, 2) ^ rot(a, 13) ^ rot(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      k = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
    }
    [a, b, c, d, e, f, g, k].forEach((v, i) => { h[i] = (h[i] + v) | 0; });
  }
  return h.map((x) => (x >>> 0).toString(16).padStart(8, "0")).join("");
}
