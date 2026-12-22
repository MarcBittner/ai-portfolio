import { CAST, type Actor, type Line, type Panel, type Setting, type Shot } from "./model";

export const W = 600;
export const H = 600;

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

export function wrap(text: string, width: number): string[] {
  const out: string[] = [];
  let line = "";
  for (let word of text.trim().split(/\s+/)) {
    while (word.length > width) {
      if (line) out.push(line);
      out.push(word.slice(0, width));
      word = word.slice(width);
      line = "";
    }
    if (line && line.length + 1 + word.length > width) {
      out.push(line);
      line = word;
    } else line = line ? `${line} ${word}` : word;
  }
  if (line) out.push(line);
  return out;
}

function scenery(setting: Setting): string {
  const rect = (x: number, y: number, w: number, h: number, fill: string) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"/>`;
  switch (setting) {
    case "rooftop at dusk":
      return rect(0, 0, W, H, "#ffb37a") + `<circle cx="470" cy="190" r="60" fill="#fff1c1"/>` +
        [0, 90, 170, 300, 390, 500].map((x, i) => rect(x, 300 + (i % 3) * 30, 80, 300, "#5b3a6e")).join("") + rect(0, 470, W, 130, "#3b2a4a");
    case "arcade":
      return rect(0, 0, W, H, "#1b1440") + [20, 170, 320, 470].map((x, i) =>
        rect(x, 190, 110, 300, "#35286e") + rect(x + 14, 215, 82, 70, ["#22d3ee", "#f472b6", "#a3e635", "#facc15"][i])).join("") + rect(0, 470, W, 130, "#0f0b26");
    case "classroom":
      return rect(0, 0, W, H, "#f6ead2") + rect(90, 150, 420, 200, "#2f5d50") + rect(0, 470, W, 130, "#b98a55");
    case "night forest":
      return rect(0, 0, W, H, "#0f2740") + `<circle cx="120" cy="170" r="40" fill="#e8f0ff"/>` +
        [30, 130, 250, 390, 500, 580].map((x, i) => `<path d="M${x - 70} 480 L${x} ${180 + (i % 3) * 50} L${x + 70} 480Z" fill="#14432f"/>`).join("") + rect(0, 470, W, 130, "#0b2a1d");
  }
}

const MOUTH = {
  calm: `<path d="M-14 26 H14" />`,
  happy: `<path d="M-20 20 Q0 44 20 20" />`,
  shocked: `<ellipse cx="0" cy="30" rx="10" ry="14" fill="#5a1f2b"/>`,
  angry: `<path d="M-18 34 Q0 16 18 34" /><path d="M-32 -26 L-10 -16 M32 -26 L10 -16" />`,
  sad: `<path d="M-14 34 Q0 22 14 34" /><path d="M22 8 q6 14 0 18 q-6 -4 0 -18" fill="#7cc7ff"/>`,
};

function figure(actor: Actor, x: number): string {
  const c = CAST.find((m) => m.id === actor.who)!;
  return `<g transform="translate(${x} 0)">` +
    `<path d="M-70 600 V450 Q-70 390 0 390 Q70 390 70 450 V600Z" fill="${c.shirt}" stroke="#171717" stroke-width="5"/>` +
    `<circle cx="0" cy="320" r="72" fill="#ffd9b8" stroke="#171717" stroke-width="5"/>` +
    `<path d="M-76 322 Q-86 226 0 236 Q86 226 76 322 Q52 268 14 272 L-6 300 L-18 272 Q-56 276 -76 322Z" fill="${c.hair}" stroke="#171717" stroke-width="4"/>` +
    `<g transform="translate(0 325)" stroke="#171717" stroke-width="5" fill="none" stroke-linecap="round">` +
    `<circle cx="-24" cy="-2" r="7" fill="#171717"/><circle cx="24" cy="-2" r="7" fill="#171717"/>${MOUTH[actor.mood]}</g></g>`;
}

const CAMERA: Record<Shot, { zoom: number; focusY: number }> = {
  wide: { zoom: 0.6, focusY: 600 },
  medium: { zoom: 1, focusY: 600 },
  close: { zoom: 1.7, focusY: 400 },
};

function bubble(line: Line, x: number, y: number): { svg: string; height: number } {
  const rows = wrap(line.text || "...", 22);
  const height = rows.length * 24 + 24;
  const width = Math.min(280, Math.max(...rows.map((r) => r.length)) * 11.5 + 36);
  const left = Math.min(Math.max(x - width / 2, 8), W - width - 8);
  const tail = Math.min(Math.max(x, left + 24), left + width - 24);
  const shout = line.kind === "shout";
  const stroke = `stroke="#171717" stroke-width="${shout ? 6 : 3}"`;
  const pointer = line.kind === "thought"
    ? `<circle cx="${tail}" cy="${y + height + 10}" r="7" fill="#fff" ${stroke}/><circle cx="${tail}" cy="${y + height + 27}" r="4" fill="#fff" ${stroke}/>`
    : `<path d="M${tail - 12} ${y + height - 2} L${tail} ${y + height + 24} L${tail + 12} ${y + height - 2}" fill="#fff" ${stroke}/>`;
  const rx = shout ? 2 : line.kind === "thought" ? 30 : 18;
  const svg = pointer +
    `<rect x="${left}" y="${y}" width="${width}" height="${height}" rx="${rx}" fill="#fff" ${stroke}/>` +
    rows.map((r, i) => `<text x="${left + width / 2}" y="${y + 30 + i * 24}" text-anchor="middle" font-size="19" font-weight="${shout ? 800 : 500}" fill="#171717">${esc(r)}</text>`).join("");
  return { svg, height };
}

/** One panel as a standalone SVG. The editor and the published reader both call this. */
export function renderPanel(panel: Panel, label: string): string {
  const xs = panel.cast.length > 1 ? [200, 400] : [300];
  const { zoom, focusY } = CAMERA[panel.shot];
  const onScreen = (x: number) => 300 + (x - 300) * zoom;
  const figures = panel.cast.map((a, i) => figure(a, xs[i])).join("");
  let y = 14;
  const bubbles = panel.lines.map((line) => {
    const i = panel.cast.findIndex((a) => a.who === line.who);
    const b = bubble(line, i < 0 ? 300 : onScreen(xs[i]), y);
    y += b.height + 34;
    return b.svg;
  }).join("");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}" font-family="system-ui, sans-serif">` +
    scenery(panel.setting) +
    `<g transform="translate(300 ${focusY}) scale(${zoom}) translate(-300 ${-focusY})">${figures}</g>` +
    bubbles + `</svg>`;
}
