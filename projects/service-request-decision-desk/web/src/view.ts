export function clock(status: string, daysLeft: number): { text: string; tone: "bad" | "warn" | "ok" } {
  if (status !== "open") return daysLeft < 0 ? { text: "Decided late", tone: "bad" } : { text: "Decided in time", tone: "ok" };
  if (daysLeft < 0) return { text: `Overdue by ${-daysLeft} day${daysLeft === -1 ? "" : "s"}`, tone: "bad" };
  if (daysLeft === 0) return { text: "Due today", tone: "warn" };
  return { text: `${daysLeft} day${daysLeft === 1 ? "" : "s"} left`, tone: "ok" };
}
