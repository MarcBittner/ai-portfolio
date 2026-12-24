export const words = (s: string) => s.toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean);

/** True when every word of `phrase` stands in `text` side by side, on word edges. */
export function hasPhrase(text: string[], phrase: string[]): boolean {
  if (!phrase.length) return false;
  return text.some((_, i) => phrase.every((w, j) => text[i + j] === w));
}

export const num = (n: number) => Math.round(n).toLocaleString("en-US").replace(/^-0$/, "0");
export const signed = (n: number) => (Math.round(n) > 0 ? "+" : "") + num(n);
/** Two figures are as much as a forecast can promise. */
export function rough(n: number): number {
  if (n < 10) return Math.round(n);
  const step = 10 ** (Math.floor(Math.log10(n)) - 1);
  return Math.round(n / step) * step;
}
export const money = (n: number) => "$" + num(n);
export const pct = (before: number, now: number) => (before ? Math.round((now / before - 1) * 100) : 0);
export const pos = (n: number | null) => (n === null ? "none" : n.toFixed(1));
export const plural = (n: number, one: string, many = one + "s") => `${num(n)} ${Math.round(n) === 1 ? one : many}`;
export const shortPage = (page: string) => page.replace(/^[^/]+(?=\/)/, "") || page;
export const slugWords = (page: string) => words(shortPage(page).split("/").filter(Boolean).pop() ?? page).join(" ");
