// Deterministic hashed bag-of-words embedding: no key needed and the eval reproduces exactly.
export const DIMS = 256;
const STOP = new Set("a an and the to of is are for with on in do we what how when our i it that this about".split(" "));

export function embed(text: string): number[] {
  const v = new Array<number>(DIMS).fill(0);
  for (const raw of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) {
    if (STOP.has(raw)) continue;
    const w = raw.length > 4 ? raw.replace(/(ing|ion|ed|es|s)$/, "") : raw;
    let h = 2166136261;
    for (let i = 0; i < w.length; i++) h = Math.imul(h ^ w.charCodeAt(i), 16777619);
    v[(h >>> 0) % DIMS]! += 1;
  }
  const n = Math.hypot(...v) || 1;
  return v.map((x) => x / n);
}
