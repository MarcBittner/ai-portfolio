export type Skill = "agent" | "integration" | "validation" | "platform";
export type HubId = "east" | "west";
export type Call = "stop" | "continue" | "go";
export type Decision = "stop" | "continue" | "pause" | "wait" | "transfer" | "scale";
export type PerSkill = Record<Skill, number>;

export interface Bet {
  id: string; name: string; function: string; stage: "labs" | "product"; hub: HubId; asks: "continue" | "transfer" | "scale";
  bar: number; claimed: number; owner: string; value_per_case: number; cases_per_year: number; invoice: number; invited: number;
  squad_logins: string[]; missing: string[]; extension_used: boolean; in_region_only: boolean; squad: PerSkill; needs: PerSkill;
}
export interface Rules { extension_weeks: number; gateway_pct: number; min_people: number; top_share_pct: number; handover_pct: number }
export interface Review { bets: Bet[]; log: string; hubs: Record<HubId, PerSkill>; rules: Rules; calls: Record<string, Call> }

export interface Check { key: string; state: "ok" | "open" | "fail"; label: string; found: string; needs: string }
export interface BetResult {
  id: string; kept: number; cases: number; squad_cases: number; squad_kept: number; rate: number; low: number; high: number;
  advice: "stop" | "continue" | "go"; decision: Decision; weeks: number; overruled: boolean; refused: string | null; net: number;
  why: string; next: string; extension: string | null; checks: Check[];
}
export interface PeopleRow { skill: Skill; hub: HubId; have: number; held: number; used: number; lent: number; left: number }
export interface Plan {
  bets: BetResult[]; people: PeopleRow[]; net: number; headline: string; change: string | null; hire: string | null; minutes: string;
  pushed_out: string[]; brought_in: string[]; net_change: number;
}
export interface Note { text: string; source: "model" | "rules"; why_not: string | null }
export type Edit = (now: Review) => Review;
