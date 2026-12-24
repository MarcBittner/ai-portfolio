export type Tables = Record<string, string>;
export type After = "none" | "team" | "vendor";
export type Plan = {
  starts: Record<string, string>; desk: boolean; hire: boolean; after: After; page_people: number; vendor_donor: boolean;
  approval: "all" | "donor"; reply_hours: number; goal: number; budget: number;
};
export type Site = { site: string; staff: number; tickets: number; lost: number; today: number; rate: number; wait: number; rating: number | null };
export type Ticket = {
  id: string; opened: string; site: string; what: string; kind: string; impact: string; people: number; minutes: number; donor: boolean;
  by: string; picked: string | null; solved: string | null; lost: number; waited: number; paged: boolean; approvalWait: boolean;
  rating: number | null; today: number;
};
export type Step = {
  kind: string; text: string; change: Partial<Plan>; saved: number; cost: number; perHour: number | null; breaks: string[]; mostFrom: number;
  overBudget: boolean; oneTicket: { id: string; what: string; saved: number } | null;
};
export type StripRow = { name: string; kind: "site" | "team" | "outside"; local: string; from: number; to: number };
export type Review = {
  code: "ok" | "gap" | "rules" | "budget"; over: string[]; breaks: string[]; cost: number; lost: number; today: number; weeks: number;
  sites: Site[]; replyMet: number; bands: { label: string; count: number; rating: number | null }[]; pages: Record<string, number>;
  tickets: Ticket[]; strip: { day: string; rows: StripRow[] }[]; steps: Step[];
  rules: { donorHours: number; donorTickets: number; outside: boolean; approvalHours: number; apps: number; donorApps: number };
  team: { name: string; zone: string; start: string; usual: string; onCall: boolean; donor: boolean }[];
  costs: Record<"desk" | "hire" | "team" | "vendor", number>; case: { label: string; text: string }[];
};
export const TODAY: Plan = {
  starts: {}, desk: false, hire: false, after: "none", page_people: 5, vendor_donor: false, approval: "all", reply_hours: 8,
  goal: 40, budget: 60000,
};

export class ApiError extends Error {
  constructor(message: string, readonly table?: string, readonly line?: number) { super(message); }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? { signal: AbortSignal.timeout(30000) } : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30000),
    });
  } catch { throw new ApiError("The server did not answer. Wait a moment, then try again."); }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new ApiError(data?.message ?? "The server could not answer this.", data?.table, data?.line);
  return data as T;
}
export const getSample = () => call<Tables>("/api/sample");
export const review = (plan: Plan, tables: Tables | null) => call<Review>("/api/review", { plan, tables });

export const hours = (n: number) => { const v = Math.abs(n) >= 20 ? Math.round(n) : Math.round(n * 10) / 10; return `${v.toLocaleString("en")} ${v === 1 ? "hour" : "hours"}`; };
export const count = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
export const money = (n: number) => Math.round(n).toLocaleString("en");
