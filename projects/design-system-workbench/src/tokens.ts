export interface Tokens {
  surface: string; ink: string; muted: string; brand: string;
  brandInk: string; line: string; danger: string; radius: number;
}
export type TokenName = keyof Tokens;

export const THEMES: Record<string, Tokens> = {
  light: { surface: "#ffffff", ink: "#111827", muted: "#4b5563", brand: "#1d4ed8", brandInk: "#ffffff", line: "#6b7280", danger: "#b91c1c", radius: 8 },
  dark: { surface: "#0f172a", ink: "#f1f5f9", muted: "#cbd5e1", brand: "#93c5fd", brandInk: "#0f172a", line: "#94a3b8", danger: "#fca5a5", radius: 8 },
  "off-brand": { surface: "#ffffff", ink: "#111827", muted: "#9ca3af", brand: "#38bdf8", brandInk: "#ffffff", line: "#e5e7eb", danger: "#f87171", radius: 8 },
};

export const BASELINE = THEMES.light;

export function parseHex(hex: string): [number, number, number] | null {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function channel(v: number): number {
  const s = v / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function luminance(hex: string): number {
  const rgb = parseHex(hex);
  if (!rgb) return 0;
  return 0.2126 * channel(rgb[0]) + 0.7152 * channel(rgb[1]) + 0.0722 * channel(rgb[2]);
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

export function cssVars(t: Tokens): Record<string, string> {
  return {
    "--ds-surface": t.surface, "--ds-ink": t.ink, "--ds-muted": t.muted, "--ds-brand": t.brand,
    "--ds-brand-ink": t.brandInk, "--ds-line": t.line, "--ds-danger": t.danger, "--ds-radius": `${t.radius}px`,
  };
}

export interface TokenChange { name: TokenName; from: string | number; to: string | number }

export function diffTokens(base: Tokens, next: Tokens): TokenChange[] {
  return (Object.keys(base) as TokenName[])
    .filter((k) => base[k] !== next[k])
    .map((name) => ({ name, from: base[name], to: next[name] }));
}

export function suggestBump(changes: TokenChange[], failures: number): "none" | "patch" | "minor" | "major" {
  if (changes.length === 0) return "none";
  if (failures > 0) return "major";
  return changes.some((c) => c.name !== "radius") ? "minor" : "patch";
}
