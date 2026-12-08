const WORDS: Record<string, number> = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18,
  nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, hundred: 100,
};

export function numbersIn(text: string): number[] {
  const out: number[] = [];
  for (const m of text.toLowerCase().matchAll(/-?\d+(?:[.,]\d+)?|[a-z]+/g)) {
    const tok = m[0];
    if (/^-?\d/.test(tok)) out.push(Number(tok.replace(",", ".")));
    else if (tok in WORDS) out.push(WORDS[tok]);
  }
  return out;
}

export const num = (s: string): number => Number(s.replace(",", "."));
export const fix1 = (n: number): string => n.toFixed(1);
export const trim = (n: number): string => String(Number(n.toFixed(2)));
