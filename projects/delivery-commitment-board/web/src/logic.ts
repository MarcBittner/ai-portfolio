export type Commitment = {
  id: number; team: string; title: string; outcome: string; owner: string; due_week: number; week: number;
  status: "On track" | "At risk" | "Will miss"; cause: string; original_due: number | null;
  notice_weeks: number | null; reason: string | null; late_notice: boolean;
};
export type Board = {
  now: number; quarter_weeks: number;
  teams: { name: string; engineers: number }[];
  commitments: Commitment[];
  systems: { id: number; name: string; team: string; owner_id: number | null; owner: string | null; docs_age_days: number; stale: boolean }[];
  people: { id: number; name: string; team: string; role: string; goal: string | null }[];
  totals: { will_miss: number; at_risk: number; unowned: number; no_goal: number };
};

const RANK = { "Will miss": 0, "At risk": 1, "On track": 2 };
export const worstFirst = (rows: Commitment[]) =>
  [...rows].sort((a, b) => RANK[a.status] - RANK[b.status] || a.due_week - b.due_week);
export const canAnnounce = (c: Commitment) => c.status === "Will miss" || c.original_due !== null;
