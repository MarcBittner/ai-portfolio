export type Section = "shop" | "learn";
export type Team = "dev" | "content" | "claims" | "seo";
export type Hours = Record<Team, number>;
export const TEAMS: Team[] = ["dev", "content", "claims", "seo"];
export const TEAM_NAME: Record<Team, string> = { dev: "Development", content: "Content", claims: "Claims review", seo: "SEO" };

export interface ExportRow { page: string; query: string; clicks: number; impressions: number; position: number }
export type AnswerMark = "none" | "shown" | "cited";
export interface TrackerRow {
  query: string; before: AnswerMark; now: AnswerMark;
  chatgpt: boolean | null; perplexity: boolean | null; gemini: boolean | null;
}
export interface RevenueRow { page: string; sessions: number; revenue: number }
export interface Data { prev: ExportRow[]; cur: ExportRow[]; tracker: TrackerRow[]; revenue: RevenueRow[] }

export type WorkType = "restore" | "snippet" | "refresh" | "cite" | "consolidate" | "technical" | "new";
export const TYPE_NAME: Record<WorkType, string> = {
  restore: "Bring the page back",
  snippet: "Rewrite title and description",
  refresh: "Refresh for ranking",
  cite: "Become the cited source",
  consolidate: "Merge competing pages",
  technical: "Speed or template fix",
  new: "New page",
};
export const TYPES = Object.keys(TYPE_NAME) as WorkType[];

export interface Push { date: string; channel: string; topic: string }

export interface Settings {
  brandTerms: string[];
  pushes: Push[];
  caps: Hours;
  rates: Record<WorkType, number>;
  articleClickValue: number;
  shopClickValue: number;
  answerValue: number;
  citedLift: number;
  batchBelow: number;
  prevLabel: string;
  curLabel: string;
  launchBy: string;
}

export const defaults: Settings = {
  brandTerms: [],
  pushes: [],
  caps: { dev: 24, content: 60, claims: 10, seo: 28 },
  rates: { restore: 0.8, snippet: 0.4, refresh: 0.35, cite: 0.3, consolidate: 0.5, technical: 0.1, new: 0.3 },
  articleClickValue: 0.12,
  shopClickValue: 1.9,
  answerValue: 8,
  citedLift: 0.35,
  batchBelow: 40,
  prevLabel: "previous period",
  curLabel: "current period",
  launchBy: "",
};

export interface Causes { demand: number; ranking: number; ai: number; snippet: number }
export interface Curve { a: number; b: number; source: "fitted" | "default"; bins: number }
export interface Cell { clicks: number; impressions: number; position: number }

export interface QueryDiag extends Causes { page: string; query: string; prev: Cell | null; cur: Cell | null; tracker: TrackerRow | null }
export interface PageDiag extends Causes {
  page: string; section: Section; clickValue: number;
  before: number; now: number; positionBefore: number | null; positionNow: number | null; left: boolean;
  queries: QueryDiag[];
}
export interface Totals {
  before: number; now: number; brandedBefore: number; brandedNow: number;
  openBefore: number; openNow: number; hiddenBefore: number; hiddenNow: number;
}
export interface Diagnosis {
  totals: Totals; causes: Causes; pages: PageDiag[]; curve: Curve;
  pushClicks: number; answers: { cited: number; tracked: number };
}

export interface WorkItem {
  id: string; type: WorkType; pages: string[]; title: string; wording: string; requester: string;
  source: "found" | "request"; searches?: number; hours?: Partial<Hours>;
}
export interface Range { base: number; expected: number; low: number; high: number }
export interface ClaimCheck { level: "green" | "amber" | "red"; reasons: string[]; hours: number; suggestion?: string }
export interface Evaluated extends Omit<WorkItem, "hours"> {
  hours: Hours; clicks: Range; answers: Range; value: number; basis: string; claims: ClaimCheck;
  readable: number; before: number; instead?: string; tried?: string; members?: Evaluated[];
}
export type Status = "go" | "wait" | "held" | "none";
export interface Line extends Evaluated { status: Status; rank: number | null; score: number; share: number; reason: string }
export interface Plan { lines: Line[]; used: Hours; caps: Hours }
export interface Move { id: string; title: string; from: Status | "new"; to: Status | "gone"; reason: string }
