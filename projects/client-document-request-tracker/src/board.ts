import { ITEMS, TODAY, type Item } from "./engagement";
import { monthName, type Match } from "./match";

export type Status = "received" | "needs_fix" | "waiting";
export interface Row { item: Item; status: Status; note: string; overdue: boolean; uploadIds: string[] }

export function monthSpans(months: number[]): string {
  const spans: [number, number][] = [];
  for (const m of months) {
    const last = spans[spans.length - 1];
    if (last && last[1] === m - 1) last[1] = m;
    else spans.push([m, m]);
  }
  return spans.map(([a, b]) => (a === b ? monthName(a) : `${monthName(a)} to ${monthName(b)}`)).join(", ");
}

export function buildBoard(matches: Match[]): Row[] {
  return ITEMS.map((item) => {
    const mine = matches.filter((m) => m.itemId === item.id);
    const good = mine.filter((m) => m.verdict === "accepted");
    let status: Status = "waiting";
    let note = "Nothing received yet.";
    if (item.rule.kind === "months") {
      const have = new Set(good.flatMap((m) => m.months ?? []));
      const { from, to } = item.rule;
      const missing = Array.from({ length: to - from + 1 }, (_, i) => from + i).filter((m) => !have.has(m));
      if (!missing.length) [status, note] = ["received", "All months received."];
      else if (have.size) [status, note] = ["needs_fix", `Still missing ${monthSpans(missing)}.`];
      else if (mine.length) [status, note] = ["needs_fix", mine[mine.length - 1].reason];
    } else if (good.length) {
      [status, note] = ["received", good[good.length - 1].reason];
    } else if (mine.length) {
      [status, note] = ["needs_fix", mine[mine.length - 1].reason];
    }
    return { item, status, note, overdue: status !== "received" && item.due < TODAY, uploadIds: mine.map((m) => m.uploadId) };
  });
}
