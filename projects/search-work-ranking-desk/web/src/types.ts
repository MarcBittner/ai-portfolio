export type Kind = "title" | "merge" | "refresh" | "citation" | "fix" | "new" | "groundwork";
export type Team = "dev" | "content" | "claims";
export type Status = "do" | "next" | "held" | "blocked" | "drop";
export type Cited = "us" | "others" | "none";

export interface Host { host: string; label: string; visit_value: number; sells: boolean }
export interface Settings {
  dev: number; content: number; claims: number; brand_terms: string[]; hosts: Host[];
  citation_value: number; hour_cost: number; small_value: number;
}
export interface Req {
  id: string; title: string; kind: Kind; asked_by?: string; asked_clicks?: number; pages?: string[]; queries?: string[];
  searches?: number; ai_answer?: boolean; places?: number; dev?: number; content?: number; wording?: string;
  needs?: string[]; pinned?: boolean;
}
export interface Shipped {
  id: string; title: string; kind: Kind; expected: number; changed_before: number[]; changed_after: number[];
  untouched_before: number[]; untouched_after: number[]; brand_before: number[]; brand_after: number[]; counted: boolean;
}
export interface Workspace { export: string; settings: Settings; requests: Req[]; results: Shipped[] }

export interface Item {
  id: string; title: string; status: Status; reason: string; members: string[]; clicks: number; views: number; value: number;
  asked: number; hours: Record<Team, number>; pinned: boolean; cost: number | null;
  displaces: { id: string; title: string }[]; rank: number | null;
}
export interface Fact {
  status: string; reason: string; clicks: number; views: number; value: number; share: number; existing: string | null;
  sells: boolean; site: string; pages: string[]; brand_views: number; all_views: number; cited: Record<string, [number, number]>; hours: Record<Team, number>;
  steps: { label: string; clicks: number; note: string }[];
  claims: { level: "clear" | "review" | "stop"; findings: { level: string; phrase: string; why: string }[] };
  evidence: { query: string; page: string; clicks: number; views: number; position: number; brand: boolean; engines: Record<string, Cited> }[];
}
export interface Measured {
  id: string; title: string; kind: Kind; expected: number; raw: number; brand: number; market: number; work: number;
  margin: number; monthly: number; verdict: "worked" | "hurt" | "unclear" | "early" | "unusable"; note: string; counts: boolean;
  line: { actual: number; normal: number; after: boolean }[];
}
export interface Plan {
  items: Item[]; facts: Record<string, Fact>; results: Measured[]; notes: string[]; pin_note: string;
  delivery: Record<Kind, number>;
  teams: Record<Team, { have: number; used: number; asked: number; price: number }>;
  totals: { asked: number; clicks: number; month_clicks: number; month_views: number; month_value: number };
  data: { rows: number; hosts: string[]; views: number; clicks: number; brand_clicks: number };
}
export interface Ticket {
  title: string; pages: string[]; searches: string[]; wording: string; expect: string; check: string; accept: string[];
  why: string; do: string; by: "model" | "rules"; note: string; hours: Record<Team, number>; signed: boolean;
}
export type Apply = (change: (ws: Workspace) => Workspace) => Promise<boolean>;
