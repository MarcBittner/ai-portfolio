import type { Locale } from "./types";

/** Lower case without Latin accents, one character for one character, so positions stay valid. Kana and Hangul stay whole. */
export function fold(text: string): string {
  let out = "";
  for (const c of text) {
    const bare = c.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const low = (bare.length === c.length ? bare : c).toLowerCase();
    const one = low.length === c.length ? low : c;
    out += one === "’" ? "'" : one === "\u00a0" || one === "\u202f" ? " " : one;
  }
  return out;
}

export const clean = (text: string) => text.normalize("NFC").replace(/\r\n?/g, "\n");
export const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
export const words = (source: string) => source.split(/\s+/).filter((w) => /[\p{L}\d]/u.test(w)).length;
export const isEastAsian = (l: Locale) => l === "ja-JP" || l === "ko-KR";

export const LANGUAGE: Record<Locale, string> = {
  "de-DE": "German", "es-ES": "Spanish", "fr-FR": "French", "it-IT": "Italian", "ja-JP": "Japanese", "ko-KR": "Korean",
};

const EXTENSIONS = "dll|exe|sys|bat|ps1|sh|py|js|ts|json|ya?ml|toml|csv|txt|log|docx?|xlsx?|pdf|zip|iso|lnk|vbs|jar|so|bin|safetensors|gguf|html?|php";
const NAMES = new RegExp([
  "`[^`]+`",
  "https?://[^\\s\"'<>)、。]+",
  "\\bCVE-\\d{4}-\\d{4,}",
  "\\bT\\d{4}(?:\\.\\d{3})?(?!\\d)",
  "\\b\\d{1,3}(?:\\.\\d{1,3}){3}\\b",
  "(?<![\\da-fA-F])(?=[\\da-fA-F]*\\d)(?=[\\da-fA-F]*[a-fA-F])[\\da-fA-F]{16,}(?![\\da-fA-F])",
  `[\\p{L}\\d_-]+(?:\\.[\\p{L}\\d_-]+)*\\.(?:${EXTENSIONS})(?![A-Za-z\\d])`,
  "\\{/?[\\w.-]*/?\\}",
  "%(?:\\d\\$)?[sd](?![A-Za-z])",
  "</?[A-Za-z][^<>]*>",
].join("|"), "gu");

export interface Name { text: string; start: number; end: number }

/** Things a translator must copy unchanged: CVE numbers, file names, addresses, hashes, code, placeholders and tags. */
export const names = (text: string): Name[] =>
  [...text.matchAll(NAMES)].map((m) => ({ text: m[0], start: m.index, end: m.index + m[0].length }));

/** The same text with names blanked out, positions unchanged. */
export function withoutNames(text: string): string {
  let out = text;
  for (const n of names(text)) out = out.slice(0, n.start) + "\u0001".repeat(n.end - n.start) + out.slice(n.end);
  return out;
}
