export type Kind = "outside" | "sbc" | "firewall" | "contacts" | "flow";
export type Status = "proven" | "likely" | "open" | "clean";

export interface Settings {
  sbc_contact: "private" | "public";
  fw_sip_sources: string;
  sbc_rtp_low: number;
  sbc_rtp_high: number;
  fw_rtp_low: number;
  fw_rtp_high: number;
  udp_flood_pps: number;
  flow_on_error: "disconnect" | "queue";
  peak_calls: number;
}

export interface Brief { rule: string; owner: string; owner_name: string; status: Status; title: string }
export interface Verdict extends Brief { why: string[]; fix: string; need: string[]; mark: string[]; header: string }

export interface LadderRow {
  id: string; t: number; at: string; leg: "carrier" | "connect" | "audio"; in: boolean;
  outside: boolean; sbc: boolean; label: string; answer: boolean; src: string; dst: string; raw: string;
}

export interface Sound { packets: number; loss: number | null; jitter: number }
export interface Call {
  call_id: string; caller: string; dialled: string; started: string; ended: string; duration: number | null; contact_id: string;
  verdict: Verdict; also: string[]; says: { who: string; says: string }[];
  checks: { ask: string; state: "ok" | "bad" | "unknown"; answer: string }[];
  audio: Record<"in" | "out", Partial<Record<"outside" | "sbc", Sound>>>;
  ladder: LadderRow[]; refusals: string[]; clock: { offset: number; sure: boolean } | null;
  seen: { outside: boolean; sbc: boolean };
  paper: { title: string; text: string }; note: string; fix_settings?: Partial<Settings>;
}

export interface TicketRow {
  id: string; ticket: string; title: string; told: string; line: string; at: string;
  before: Brief; after: Brief; result: "fixed" | "same" | "worse" | "theirs"; result_text: string;
}
export interface Review {
  state: "none" | "hold" | "go"; headline: string; stops: string[]; rest: string[]; tickets: TicketRow[];
  risks: { id: string; name: string; ok: boolean; blocks: boolean; text: string }[];
  changes: { id: string; name: string; before: string; after: string }[]; settings: Settings; text: string; peak_calls: number;
}
