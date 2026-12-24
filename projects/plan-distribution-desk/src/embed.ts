export const DIMS = 256;
const STOP = new Set("a an and are as at be before by can do for from has have i in is it may me my not of on or so that the to was what when who with you your".split(" "));

const stem = (w: string) => w.replace(/(?:ings|ing|ed|es|s)$/, "").replace(/(.)\1$/, "$1");

function fnv(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
  return h;
}

/** Hashed word and word-pair counts, length 1. Not a learned embedding model. */
export function embed(text: string): number[] {
  const words = (text.toLowerCase().match(/[a-z0-9]+/g) ?? []).filter((w) => !STOP.has(w)).map(stem);
  const v = new Array<number>(DIMS).fill(0);
  words.forEach((w, i) => {
    v[fnv(w) % DIMS] += 1;
    if (i) v[fnv(words[i - 1] + " " + w) % DIMS] += 0.5;
  });
  const n = Math.hypot(...v) || 1;
  return v.map((x) => x / n);
}
