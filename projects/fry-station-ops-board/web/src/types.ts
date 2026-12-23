export type Store = {
  id: string; name: string; status: "No signal" | "Needs attention" | "Running"; uptime: number | null;
  up_minutes: number; fault_minutes: number; silent_minutes: number; baskets: number; forecast: number; late: number;
};
export type Fleet = {
  stores: Store[];
  pipeline: { accepted: number; duplicates: number; rejected: number };
  rejects: { id: number; message_id: string; reason: string }[];
  shift: { from: string; to: string };
};
export type Segment = { state: "up" | "fault" | "no_signal"; start: number; minutes: number };
export type Hour = { hour: number; label: string; forecast: number; cooked: number; late: number };
export type Detail = {
  store: Store; segments: Segment[]; hours: Hour[];
  faults: { from: string; to: string; minutes: number; label: string; action: string }[];
  gaps: { from: string; to: string; minutes: number }[];
};
export type Report = { text: string; source: string; checked: string };
export type Upload = { accepted: number; duplicates: number; rejected: number };
