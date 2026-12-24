import type { Data, Settings, Sorted } from "./engine";

export interface BookRow { code: string; name: string; book: "run" | "change"; charged: number; sorted: number; chargedCost: number; sortedCost: number }

/** Hours and cost per charge code, as booked and as the tickets say. */
export function ledger(data: Data, lines: Sorted[]): BookRow[] {
  const rate = new Map(data.people.map((p) => [p.name, p.rate]));
  const rows = new Map<string, BookRow>();
  const row = (code: string) => {
    if (!rows.has(code)) {
      const name = code === "RUN" ? "Keeping the platform running" : code === "NONE" ? "New work that no approved item covers" : data.items.find((i) => i.code === code)?.name ?? code;
      rows.set(code, { code, name, book: code === "RUN" ? "run" : "change", charged: 0, sorted: 0, chargedCost: 0, sortedCost: 0 });
    }
    return rows.get(code)!;
  };
  row("RUN");
  for (const l of lines) {
    const cost = l.hours * rate.get(l.person)!;
    const a = row(l.charged);
    a.charged += l.hours;
    a.chargedCost += cost;
    const b = row(l.to);
    b.sorted += l.hours;
    b.sortedCost += cost;
  }
  return [...rows.values()].sort((a, b) => Number(b.code === "RUN") - Number(a.code === "RUN") || Number(a.code === "NONE") - Number(b.code === "NONE") || a.code.localeCompare(b.code));
}

export function bookTotals(rows: BookRow[], set: Settings) {
  return (["run", "change"] as const).map((book) => {
    const mine = rows.filter((r) => r.book === book);
    const add = (f: (r: BookRow) => number) => mine.reduce((a, r) => a + f(r), 0);
    const budget = book === "run" ? set.runBudget : set.changeBudget;
    return { book, budget, charged: add((r) => r.chargedCost), sorted: add((r) => r.sortedCost), gap: add((r) => r.sortedCost) - budget };
  });
}
