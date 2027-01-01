import * as THREE from "three";

// A fixed seed, so the stills and the live picture get the same grain.
export function random(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function draw(w: number, h: number, paint: (g: CanvasRenderingContext2D) => void, color = false): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  paint(canvas.getContext("2d")!);
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 8;
  if (color) texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

const grey = (v: number) => `rgb(${v},${v},${v})`;

/** Roughness of brushed metal: long fine streaks, with a little dust. */
export function brushed(seed: number) {
  const r = random(seed);
  return draw(512, 512, (g) => {
    g.fillStyle = grey(190);
    g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 5200; i++) {
      g.fillStyle = `rgba(${r() < 0.5 ? "120,120,120" : "255,255,255"},${0.08 + r() * 0.16})`;
      const x = r() * 512, y = r() * 512, w = 30 + r() * 220;
      g.fillRect(x, y, w, 1);
      g.fillRect(x - 512, y, w, 1);
    }
    g.fillStyle = grey(255);
    for (let i = 0; i < 260; i++) g.fillRect(r() * 512, r() * 512, 1 + r(), 1 + r());
  });
}

export function rings() {
  const r = random(5);
  return draw(512, 512, (g) => {
    g.fillStyle = grey(180);
    g.fillRect(0, 0, 512, 512);
    for (let radius = 2; radius < 256; radius += 1.5) {
      g.strokeStyle = `rgba(${r() < 0.5 ? "90,90,90" : "255,255,255"},${0.15 + r() * 0.3})`;
      g.beginPath();
      g.arc(256, 256, radius, 0, Math.PI * 2);
      g.stroke();
    }
  });
}

/** Turns a height field into a normal map. */
function normals(size: number, height: Float32Array, strength: number) {
  return draw(size, size, (g) => {
    const image = g.createImageData(size, size);
    const at = (x: number, y: number) => height[((y + size) % size) * size + ((x + size) % size)]!;
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const dx = (at(x - 1, y) - at(x + 1, y)) * strength;
        const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
        const len = Math.hypot(dx, dy, 1);
        image.data.set([(dx / len) * 127 + 128, (dy / len) * 127 + 128, (1 / len) * 127 + 128, 255], (y * size + x) * 4);
      }
    }
    g.putImageData(image, 0, 0);
  });
}

function noise(size: number, cells: number, r: () => number) {
  const lattice = Array.from({ length: cells * cells }, r);
  const at = (x: number, y: number) => lattice[(y % cells) * cells + (x % cells)]!;
  const out = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = (x / size) * cells, v = (y / size) * cells;
      const i = Math.floor(u), j = Math.floor(v);
      const a = (u - i) * (u - i) * (3 - 2 * (u - i)), b = (v - j) * (v - j) * (3 - 2 * (v - j));
      out[y * size + x] = (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
    }
  }
  return out;
}

/** Leather grain: small raised cells with creases between them. */
export function leather() {
  const size = 256, cells = 22, r = random(11);
  const points = Array.from({ length: cells * cells }, () => [r(), r()] as const);
  const height = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = (x / size) * cells, v = (y / size) * cells;
      let first = 9, second = 9;
      for (let j = -1; j <= 1; j++) {
        for (let i = -1; i <= 1; i++) {
          const cx = Math.floor(u) + i, cy = Math.floor(v) + j;
          const p = points[((cy + cells) % cells) * cells + ((cx + cells) % cells)]!;
          const d = Math.hypot(u - cx - p[0], v - cy - p[1]);
          if (d < first) [first, second] = [d, first];
          else if (d < second) second = d;
        }
      }
      height[y * size + x] = Math.min(1, (second - first) * 2.2);
    }
  }
  return normals(size, height, 1.6);
}

export function stone() {
  const size = 512, r = random(23);
  const coarse = noise(size, 7, r), middle = noise(size, 31, r), fine = noise(size, 160, r);
  const height = coarse.map((c, i) => c * 0.5 + middle[i]! * 0.35 + fine[i]! * 0.25);
  const paint = (value: (i: number) => [number, number, number], color: boolean) =>
    draw(size, size, (g) => {
      const image = g.createImageData(size, size);
      for (let i = 0; i < size * size; i++) image.data.set([...value(i), 255], i * 4);
      g.putImageData(image, 0, 0);
    }, color);
  const color = paint((i) => {
    const v = 175 + middle[i]! * 45 + (fine[i]! - 0.5) * 70;
    return [v * 0.96, v * 0.98, v];
  }, true);
  // Wet after rain: smooth where water stands, dull where the stone is drying.
  const rough = paint((i) => {
    const wet = Math.min(1, Math.max(0, (coarse[i]! - 0.38) * 4));
    const v = 165 + wet * 70 + (fine[i]! - 0.5) * 30;
    return [v, v, v];
  }, false);
  return { color, rough, normal: normals(size, height, 2.4) };
}
