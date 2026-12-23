export type Part = { text: string; hit: boolean };

/** Split a source record so the words the pipeline relied on can be highlighted. */
export function marks(body: string, terms: string[]): Part[] {
  const wanted = terms.filter(Boolean).sort((a, b) => b.length - a.length);
  if (!wanted.length) return [{ text: body, hit: false }];
  const pattern = new RegExp(`(${wanted.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return body
    .split(pattern)
    .map((text, i) => ({ text, hit: i % 2 === 1 }))
    .filter((p) => p.text);
}
