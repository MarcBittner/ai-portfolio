export const RATE = 22050;
export const STEMS = ["drums", "bass", "chords", "hats"] as const;
export type Stem = (typeof STEMS)[number];

const hz = (semi: number) => 55 * 2 ** (semi / 12);

export function renderStem(stem: Stem, bpm: number, seconds: number, root: number): Float32Array {
  const n = RATE * seconds;
  const out = new Float32Array(n);
  const beat = (RATE * 60) / bpm;
  let noise = 12345 + root;
  for (let i = 0; i < n; i++) {
    const t = i / RATE;
    const inBeat = (i % beat) / beat;
    const env = Math.exp(-inBeat * 6);
    if (stem === "drums") {
      const f = 50 + 90 * Math.exp(-inBeat * 18);
      out[i] = Math.sin(2 * Math.PI * f * t) * env * 0.9;
    } else if (stem === "bass") {
      const f = hz(root + [0, 0, 7, 5][Math.floor(i / beat / 2) % 4]);
      out[i] = Math.sign(Math.sin(2 * Math.PI * f * t)) * 0.25 * (0.6 + 0.4 * env);
    } else if (stem === "chords") {
      let s = 0;
      for (const iv of [12, 15, 19]) s += Math.sin(2 * Math.PI * hz(root + iv) * t);
      out[i] = (s / 3) * 0.3 * (0.7 + 0.3 * Math.sin(Math.PI * ((i % (beat * 2)) / (beat * 2))));
    } else {
      noise = (noise * 1103515245 + 12345) & 0x7fffffff;
      const off = (i % (beat / 2)) / (beat / 2);
      out[i] = ((noise / 0x7fffffff) * 2 - 1) * Math.exp(-off * 25) * 0.25;
    }
  }
  return out;
}

export function toWav(samples: Float32Array): Uint8Array<ArrayBuffer> {
  const bytes = samples.length * 2;
  const buf = new ArrayBuffer(44 + bytes);
  const v = new DataView(buf);
  const w = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF");
  v.setUint32(4, 36 + bytes, true);
  w(8, "WAVEfmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, RATE, true);
  v.setUint32(28, RATE * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  w(36, "data");
  v.setUint32(40, bytes, true);
  samples.forEach((s, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 32767, true));
  return new Uint8Array(buf);
}

export async function etag(data: Uint8Array<ArrayBuffer>): Promise<string> {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
  return `"${Array.from(h.slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("")}"`;
}

export function parseRange(header: string | undefined, size: number): { start: number; end: number } | "bad" | null {
  if (!header) return null;
  const m = /^bytes=(\d*)-(\d*)$/.exec(header.trim());
  if (!m || (m[1] === "" && m[2] === "")) return "bad";
  let start: number;
  let end: number;
  if (m[1] === "") {
    start = Math.max(0, size - Number(m[2]));
    end = size - 1;
  } else {
    start = Number(m[1]);
    end = m[2] === "" ? size - 1 : Math.min(Number(m[2]), size - 1);
  }
  return start > end || start >= size ? "bad" : { start, end };
}
