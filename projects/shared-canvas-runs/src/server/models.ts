import type { Kind, Media } from "../shared/graph.ts";

export type Asset = { key: string; media: Media; content: string; model: string; cost: number; inputs: string[] };
export type ModelCall = { kind: Kind; model: string; text: string; inputs: Asset[]; seed: string; attempt: number };

/* Stand-ins for hosted model APIs: deterministic output from the inputs, with a real delay and real failures. */
export type Provider = (call: ModelCall) => Promise<string>;

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (seed: string, i: number) => parseInt(seed.slice(i * 2, i * 2 + 4), 16) || 0;
const svg = (body: string) => `data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90">${body}</svg>`)}`;

function scene(seed: string, hd: boolean, caption: string): string {
  const hue = 190 + (num(seed, 0) % 60);
  const sun = 25 + (num(seed, 1) % 110);
  const waves = Array.from({ length: hd ? 7 : 4 }, (_, i) => {
    const y = 55 + i * (hd ? 5 : 9);
    const d = 8 + (num(seed, i + 2) % 14);
    return `<path d="M0 ${y} Q40 ${y - d} 80 ${y} T160 ${y} V90 H0 Z" fill="hsl(${hue},45%,${30 - i * 3}%)"/>`;
  }).join("");
  return `<rect width="160" height="90" fill="hsl(${hue},50%,18%)"/><circle cx="${sun}" cy="28" r="${hd ? 11 : 8}" fill="#ffc45c"/>${waves}<text x="5" y="11" font-size="7" font-family="sans-serif" fill="#fff">${esc(caption.slice(0, 34))}</text>`;
}

const DELAY: Record<Kind, number> = { brief: 0, prompt: 250, image: 700, video: 1100, audio: 600, mix: 500 };

export const mockProvider: Provider = async ({ kind, model, text, inputs, seed, attempt }) => {
  await new Promise((r) => setTimeout(r, DELAY[kind]));
  if (kind === "audio" && attempt === 1) throw new Error("score-1 timed out");
  if (/\bfail\b/i.test(text)) throw new Error(`${model} rejected the request`);
  const source = inputs.find((a) => a.media === "text")?.content ?? "";
  switch (kind) {
    case "brief":
      return text.trim();
    case "prompt":
      return [source, text, model === "scribe-large" ? "35mm, shallow depth of field, volumetric light" : ""].filter(Boolean).join(", ");
    case "image":
      return svg(scene(seed, model === "sketch-2-hd", text));
    case "video": {
      const still = inputs.find((a) => a.media === "image")!;
      const inner = decodeURIComponent(still.content.split(",")[1]).replace(/^<svg[^>]*>|<\/svg>$/g, "");
      return svg(`<g>${inner}<animateTransform attributeName="transform" type="scale" values="1;1.18;1" dur="5s" repeatCount="indefinite"/></g><text x="5" y="85" font-size="7" font-family="sans-serif" fill="#fff">▶ ${esc(text.slice(0, 30))}</text>`);
    }
    case "audio":
      return svg(`<rect width="160" height="90" fill="#171a2b"/>${Array.from({ length: 32 }, (_, i) => {
        const h = 6 + (num(seed, i % 28) % 60);
        return `<rect x="${i * 5 + 1}" y="${45 - h / 2}" width="3" height="${h}" fill="#8f7cff"/>`;
      }).join("")}`);
    case "mix": {
      const video = inputs.find((a) => a.media === "video")!;
      const inner = decodeURIComponent(video.content.split(",")[1]).replace(/^<svg[^>]*>|<\/svg>$/g, "");
      return svg(`${inner}<rect y="0" width="160" height="6" fill="#000"/><rect y="84" width="160" height="6" fill="#000"/><text x="110" y="83" font-size="7" font-family="sans-serif" fill="#ffc45c">♪ scored</text>`);
    }
  }
};
