import { createHash } from "node:crypto";

export const LANGS = { es: "Spanish", de: "German", fr: "French" } as const;
export type Lang = keyof typeof LANGS;
export const isLang = (s: string): s is Lang => s in LANGS;

export const phraseId = (text: string) => createHash("sha1").update(text).digest("hex").slice(0, 10);

export const tokens = (s: string): string[] => (s.match(/\{[a-zA-Z_]+\}|\d+/g) ?? []).sort();

export type Verdict = { ok: true } | { ok: false; reason: string };

/** Code decides whether a translation may be delivered, whichever provider wrote it. */
export function validate(source: string, out: string): Verdict {
  const text = out.trim();
  if (!text) return { ok: false, reason: "empty translation" };
  if (text.length > source.length * 3 + 20) return { ok: false, reason: "translation far longer than the source" };
  const a = tokens(source).join(" ");
  const b = tokens(text).join(" ");
  if (a !== b) return { ok: false, reason: `placeholders changed: [${a}] vs [${b}]` };
  return { ok: true };
}

export const cleanPhrase = (s: unknown): string | null => {
  if (typeof s !== "string") return null;
  const t = s.replace(/\s+/g, " ").trim();
  return t.length >= 2 && t.length <= 200 ? t : null;
};
