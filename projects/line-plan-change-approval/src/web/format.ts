export const pct = (n: number) => `${(n * 100).toFixed(1)}%`;
export const money = (n: number) => `$${n.toFixed(2)}`;
export const cents = (n: number) => `${(n * 100).toFixed(2)}¢`;
export const yards = (n: number) => n.toLocaleString("en-US");
export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
