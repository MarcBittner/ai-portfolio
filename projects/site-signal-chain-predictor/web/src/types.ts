export type Reading = { kind: string; quote: string; source: string; why_not_model: string };

export type Signal = {
  id: string; date: string; source: string; place: string; kind: string | null; detail: string; new: boolean;
  agent: string | null; agent_companies: number | null;
  lot?: string | null; status?: "counted" | "echo" | "expired" | "out_of_order" | "retracted" | "elsewhere" | "cancels";
  reason?: string; points?: number; note_reading?: Reading | null;
};

export type Shared = { agent: string; lots: string[]; records: string[]; companies: number };
export type Link = Shared & { points: number };

export type Site = { id: string; name: string; kind: string; records: Signal[] };

export type Scored = Site & {
  links: Link[]; not_links: Shared[]; score: number; band: "Pursue" | "Watch" | "Leave"; limit: string;
  previous_score: number | null;
};

type Calendar = { week: number; as_of: string; last_week: number };
export type Records = Calendar & { sites: Site[] };
export type Board = Calendar & { sites: Scored[]; kinds: Record<string, string>; bands: { Pursue: number; Watch: number } };

export type Brief = { text: string; source: string; why_not_model: string };
