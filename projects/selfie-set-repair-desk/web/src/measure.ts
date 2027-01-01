// Measures a photo on this device. Nothing in this file sends a picture anywhere.
import { FaceLandmarker, FilesetResolver } from "@mediapipe/tasks-vision";
import { cameraTime } from "./exif";
import type { Measured } from "./rules";

let model: Promise<FaceLandmarker> | null = null;
export function faceModel(base = "/"): Promise<FaceLandmarker> {
  model ??= FilesetResolver.forVisionTasks(base + "wasm")
    .then((files) => FaceLandmarker.createFromOptions(files, {
      baseOptions: { modelAssetPath: base + "model/face_landmarker.task", delegate: "CPU" },
      numFaces: 3, outputFacialTransformationMatrixes: true,
    }));
  model.catch(() => { model = null; });
  return model;
}

const pixels = (src: CanvasImageSource, x: number, y: number, w: number, h: number, W: number, H: number): Float32Array => {
  const c = document.createElement("canvas");
  c.width = W;
  c.height = H;
  const g = c.getContext("2d", { willReadFrequently: true })!;
  g.imageSmoothingQuality = "high";
  g.drawImage(src, x, y, w, h, 0, 0, W, H);
  const d = g.getImageData(0, 0, W, H).data;
  return Float32Array.from({ length: W * H }, (_, i) => 0.299 * d[i * 4] + 0.587 * d[i * 4 + 1] + 0.114 * d[i * 4 + 2]);
};

/** Edge strength (variance of the Laplacian) for each unit of contrast, so that a dark skin or a dim room does not read as blur. */
export function sharpness(g: Float32Array, W: number, H: number): number {
  let sum = 0, sq = 0, n = 0;
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
    const i = y * W + x, l = 4 * g[i] - g[i - 1] - g[i + 1] - g[i - W] - g[i + W];
    sum += l;
    sq += l * l;
    n++;
  }
  const mean = g.reduce((a, b) => a + b, 0) / g.length, spread = g.reduce((a, b) => a + (b - mean) ** 2, 0) / g.length;
  return n ? (1000 * (sq / n - (sum / n) ** 2)) / (spread + 25) : 0;
}

/** 256 bits: is each cell of a 17 by 16 grid clearly lighter than the next one? */
export function pictureHash(g: Float32Array): string {
  let s = "";
  for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x += 4) {
    let n = 0;
    for (let k = 0; k < 4; k++) n = n * 2 + (g[y * 17 + x + k] > g[y * 17 + x + k + 1] + 3 ? 1 : 0);
    s += n.toString(16);
  }
  return s;
}

export class CannotOpen extends Error {}

export async function measure(file: Blob, base = "/"): Promise<Measured> {
  const camera = cameraTime(await file.slice(0, 262144).arrayBuffer());
  let pic: ImageBitmap;
  try {
    pic = await createImageBitmap(file);
  } catch {
    throw new CannotOpen("This browser cannot open the file as a picture. Use a JPEG or PNG.");
  }
  const { width, height } = pic;
  try {
    const scale = Math.min(1, 1024 / Math.max(width, height));
    const small = document.createElement("canvas");
    small.width = Math.max(1, Math.round(width * scale));
    small.height = Math.max(1, Math.round(height * scale));
    small.getContext("2d")!.drawImage(pic, 0, 0, small.width, small.height);
    const hash = pictureHash(pixels(pic, 0, 0, width, height, 17, 16));
    let faces: number | null = null, yaw = 0, pitch = 0, box = { x: 0.2, y: 0.2, w: 0.6, h: 0.6 };
    try {
      const r = (await faceModel(base)).detect(small);
      faces = r.faceLandmarks.length;
      if (faces) {
        const tall = (f: { y: number }[]) => Math.max(...f.map((p) => p.y)) - Math.min(...f.map((p) => p.y));
        const k = r.faceLandmarks.reduce((b, f, i, a) => (tall(f) > tall(a[b]) ? i : b), 0), f = r.faceLandmarks[k];
        const m = r.facialTransformationMatrixes[k].data, deg = 180 / Math.PI;
        yaw = Math.atan2(m[8], m[10]) * deg;
        pitch = Math.asin(Math.max(-1, Math.min(1, m[9]))) * deg;
        const x0 = Math.max(0, Math.min(...f.map((p) => p.x))), x1 = Math.min(1, Math.max(...f.map((p) => p.x)));
        const y0 = Math.max(0, Math.min(...f.map((p) => p.y))), y1 = Math.min(1, Math.max(...f.map((p) => p.y)));
        if (x1 > x0 && y1 > y0) box = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
      }
    } catch {
      faces = null; // the set then waits for a second try instead of passing unseen
    }
    const H = Math.max(8, Math.min(600, Math.round((200 * box.h * height) / (box.w * width))));
    const face = pixels(pic, box.x * width, box.y * height, box.w * width, box.h * height, 200, H);
    const r1 = (n: number) => Math.round(n * 10) / 10;
    return {
      width, height, camera, faces, yaw: r1(yaw), pitch: r1(pitch), faceShare: faces ? Math.round(box.h * 100) / 100 : 0,
      sharp: Math.round(sharpness(face, 200, H)), glare: Math.round((100 * face.filter((x) => x >= 250).length) / face.length),
      // The lightest tenth of the whole picture, not the face: the face alone would fail dark skin in good light.
      light: Math.round(Float32Array.from(pixels(pic, 0, 0, width, height, 90, 120)).sort()[Math.floor(90 * 120 * 0.9)]), hash,
    };
  } finally {
    pic.close();
  }
}
