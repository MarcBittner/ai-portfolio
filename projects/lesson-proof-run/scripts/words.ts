const ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ");
const TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split(" ");

/** 106 → "one hundred and six" */
export function words(n: number): string {
  if (n < 0) return `minus ${words(-n)}`;
  if (n < 20) return ONES[n]!;
  if (n < 100) return TENS[Math.floor(n / 10)]! + (n % 10 ? `-${ONES[n % 10]}` : "");
  if (n < 1000) return `${ONES[Math.floor(n / 100)]} hundred${n % 100 ? ` and ${words(n % 100)}` : ""}`;
  return `${words(Math.floor(n / 1000))} thousand${n % 1000 ? `${n % 1000 < 100 ? " and" : ""} ${words(n % 1000)}` : ""}`;
}

const PARTS: Record<number, [string, string]> = { 2: ["half", "halves"], 3: ["third", "thirds"], 4: ["quarter", "quarters"], 5: ["fifth", "fifths"], 6: ["sixth", "sixths"], 8: ["eighth", "eighths"], 10: ["tenth", "tenths"], 12: ["twelfth", "twelfths"] };

/** "3/4" → "three quarters" */
export function fractionWords(f: string): string {
  const [n, d] = f.split("/").map(Number) as [number, number];
  return `${words(n)} ${PARTS[d]![n === 1 ? 0 : 1]}`;
}

export const upper = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
