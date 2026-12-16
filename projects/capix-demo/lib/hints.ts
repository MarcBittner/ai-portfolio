export type HintTab = "search" | "profile" | "crm" | "audit";

export const START_HINT = "Press step 1 to run the intent query. No model is called.";

const FUND_NAMES: Record<string, string> = { "fund-a": "Fund A", "fund-b": "Fund B" };

export function tabHint(tab: HintTab, fund: string): string {
  const name = FUND_NAMES[fund] ?? fund;
  switch (tab) {
    case "search":
      return "Pick a guided query or type your own. Every chip links to its source, or says not found.";
    case "profile":
      return "Open a company from the results to see its timeline, freshness and what changed since the last refresh.";
    case "crm":
      return `Workspace ${name}: upload the 20-row CSV, or open the review queue for low-confidence fields.`;
    case "audit":
      return `${name}'s audit log is hash-chained: each row commits to the one before it.`;
  }
}

export interface FundSwitchReset<S> {
  src: S | null;
  err: string;
  look: string;
}

export function fundSwitchReset<S>(fund: string): FundSwitchReset<S> {
  const name = FUND_NAMES[fund] ?? fund;
  return { src: null, err: "", look: `Switched to ${name}. Its watchlist, queue and audit log are its own; the other fund's rows and sources are not shown here.` };
}

export type NavEvent = { type: "tab"; from: HintTab; to: HintTab } | { type: "company" };

export function sourceAfterNav<S>(src: S | null, ev: NavEvent): S | null {
  if (ev.type === "tab" && ev.from === ev.to) return src;
  return null;
}
