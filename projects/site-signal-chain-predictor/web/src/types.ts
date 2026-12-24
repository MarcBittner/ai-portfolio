export type Summary = { id: string; name: string; kind: string; as_of: string; count: number; week: number; more: boolean };

export type Reading = { kind: string; quote: string; source: string; why_not_model: string };

export type Signal = {
  id: string; date: string; source: string; place: string; kind: string | null; detail: string; new: boolean;
  lot?: string | null; status?: "counted" | "echo" | "expired" | "out_of_order" | "retracted" | "elsewhere" | "cancels";
  reason?: string; points?: number; note_reading?: Reading | null;
};

export type Link = { agent: string; lots: string[]; records: string[]; points: number };

export type Raw = Summary & { records: Signal[] };

export type Analysis = Summary & {
  records: Signal[]; links: Link[]; score: number; band: "Pursue" | "Watch" | "Leave"; limit: string;
  previous_score: number | null; kinds: Record<string, string>;
};

export type Brief = { text: string; source: string; why_not_model: string; problems: string[] };
