import { z } from "zod";
import { accounts, outbox, type Db } from "./db.ts";

export type Account = typeof accounts.$inferSelect;

export function businessCase(a: Account) {
  const annualPrice = a.seats * a.seatPrice * 12;
  const annualValue = a.seats * a.hoursSavedPerSeat * a.hourlyCost * 12;
  const atRisk = a.usagePct < 50 && a.renewalDays <= 90;
  return {
    account: a.name, seats: a.seats, annualPrice, annualValue,
    roiMultiple: Math.round((annualValue / annualPrice) * 10) / 10,
    usagePct: a.usagePct, renewalDays: a.renewalDays,
    recommendation: atRisk ? "retain first" : a.usagePct >= 85 ? "expand seats" : "nurture",
    suggestedSeats: !atRisk && a.usagePct >= 85 ? Math.ceil(a.seats * 0.25) : 0,
  };
}

// The playbook is searched by the signal code computed, not by the user's wording.
export function signalQuery(c: ReturnType<typeof businessCase>) {
  if (c.recommendation === "retain first") return "churn risk usage drop renewal onboarding";
  if (c.recommendation === "expand seats") return "expansion trigger seat saturation";
  return null;
}

export function opportunities(rows: Account[]) {
  return rows.map(businessCase)
    .sort((x, y) => y.suggestedSeats - x.suggestedSeats || y.usagePct - x.usagePct)
    .map(({ account, usagePct, renewalDays, recommendation, suggestedSeats }) => ({ account, usagePct, renewalDays, recommendation, suggestedSeats }));
}

export const TOOL_NAMES = ["find_opportunities", "lookup_account", "search_playbook", "build_business_case", "draft_followup"] as const;
export type ToolName = (typeof TOOL_NAMES)[number];

export const TOOLS: Record<ToolName, { description: string; input: z.ZodType; needsAccount: boolean; sideEffect: boolean }> = {
  find_opportunities: { description: "Rank accounts by expansion or churn signal", input: z.object({}), needsAccount: false, sideEffect: false },
  lookup_account: { description: "Read one account", input: z.object({ account: z.string().min(2) }), needsAccount: true, sideEffect: false },
  search_playbook: { description: "Search the sales playbook", input: z.object({ query: z.string().min(2) }), needsAccount: false, sideEffect: false },
  build_business_case: { description: "Compute annual value against price", input: z.object({ account: z.string().min(2) }), needsAccount: true, sideEffect: false },
  draft_followup: { description: "Draft a follow-up email; sending needs human approval", input: z.object({ account: z.string().min(2) }), needsAccount: true, sideEffect: true },
};

export async function runTool(db: Db, tenant: string, name: ToolName, args: unknown): Promise<unknown> {
  const tool = TOOLS[name];
  const input = tool.input.parse(args) as { account?: string; query?: string };
  if (name === "search_playbook") return db.search(tenant, input.query!);
  const rows = await db.listAccounts(tenant);
  if (name === "find_opportunities") return opportunities(rows);
  const account = rows.find((r) => r.name.toLowerCase() === input.account!.toLowerCase());
  if (!account) throw new Error("account not found for this tenant");
  if (name === "lookup_account") return account;
  const c = businessCase(account);
  if (name === "build_business_case") return c;
  const body = c.recommendation === "retain first"
    ? `Hi, we noticed usage at ${account.name} has dropped. Can we book an admin onboarding session before your renewal in ${c.renewalDays} days?`
    : `Hi, your ${account.name} team is using ${c.usagePct}% of its seats. At today's usage the estimated annual value is $${c.annualValue.toLocaleString("en-US")} against $${c.annualPrice.toLocaleString("en-US")}. Open to a short expansion review?`;
  return { account: account.name, to: "primary contact on file", body };
}

// Called only from an explicit human approval; no tool the model can name reaches it.
export async function queueSend(db: Db, tenant: string, account: string, body: string) {
  const [row] = await db.asTenant(tenant, (tx) => tx.insert(outbox).values({ tenant, account, body }).returning({ id: outbox.id }));
  return row!.id;
}
