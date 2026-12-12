export type RawPage = { text: string; scan?: undefined; grid?: undefined } | { scan: true; grid: string[]; text?: undefined };
export type PageInfo = { scan: boolean; rotation: number; repaired_chars: number; repair?: string };

const WIDTH = 64;
const COMMON = new Set([
  "the", "of", "and", "to", "shall", "is", "in", "by", "this", "that", "for", "be",
  "lease", "rent", "tenant", "landowner", "section", "any", "with", "as", "per",
]);

export function rotCw(lines: string[]): string[] {
  if (!lines.length) return lines;
  const w = Math.max(...lines.map((x) => x.length));
  const padded = lines.map((x) => x.padEnd(w)).reverse();
  return Array.from({ length: w }, (_, i) => padded.map((row) => row[i]).join(""));
}

const isAlpha = (c: string | undefined) => c !== undefined && /[A-Za-z]/.test(c);

function confuse(text: string): string {
  let nO = 0;
  let nL = 0;
  let out = "";
  for (let i = 0; i < text.length; i++) {
    let ch = text[i];
    const inside = i > 0 && i < text.length - 1 && isAlpha(text[i - 1]) && isAlpha(text[i + 1]);
    if (inside && ch === "o") {
      nO++;
      if (nO % 3 === 0) ch = "0";
    } else if (inside && ch === "l") {
      nL++;
      if (nL % 4 === 0) ch = "1";
    }
    out += ch;
  }
  return out;
}

function wrap(para: string): string[] {
  const words = para.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = "";
  for (const w of words) {
    if (cur && cur.length + 1 + w.length > WIDTH) {
      lines.push(cur);
      cur = w;
    } else cur = cur ? `${cur} ${w}` : w;
  }
  if (cur) lines.push(cur);
  return lines.length ? lines : [""];
}

export function makeScan(text: string, quarterTurns = 1): RawPage {
  let lines: string[] = [];
  for (const para of confuse(text).split("\n")) lines.push(...wrap(para));
  for (let i = 0; i < quarterTurns % 4; i++) lines = rotCw(lines);
  return { scan: true, grid: lines };
}

function score(lines: string[]): number {
  const words = lines.join(" ").toLowerCase().match(/[a-z]+/g) ?? [];
  let n = 0;
  for (const w of words) if (COMMON.has(w)) n++;
  return n / Math.max(words.length, 1);
}

export function repair(page: RawPage, enabled = true): { text: string; info: PageInfo } {
  if (page.text !== undefined) return { text: page.text, info: { scan: false, rotation: 0, repaired_chars: 0 } };
  const grid = page.grid;
  if (!enabled) {
    return {
      text: grid.map((x) => x.trimEnd()).join("\n"),
      info: { scan: true, rotation: 0, repaired_chars: 0, repair: "off" },
    };
  }
  let best = grid;
  let bestK = 0;
  let cur = grid;
  let bestS = score(grid);
  for (let k = 1; k < 4; k++) {
    cur = rotCw(cur);
    const s = score(cur);
    if (s > bestS) {
      best = cur;
      bestK = k;
      bestS = s;
    }
  }
  let text = best.map((x) => x.trimEnd()).join("\n");
  let n1 = 0;
  let n2 = 0;
  text = text.replace(/(?<=[A-Za-z])0(?=[A-Za-z])/g, () => (n1++, "o"));
  text = text.replace(/(?<=[A-Za-z])1(?=[A-Za-z])/g, () => (n2++, "l"));
  return { text, info: { scan: true, rotation: (((4 - bestK) % 4) * 90) || 0, repaired_chars: n1 + n2 } };
}
