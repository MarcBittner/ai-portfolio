export type Lang = "en" | "zh";
export type Both = { en: string; zh: string };
export type Side = "client" | "factory" | "us";
export type Value = string | number;
export type Reading = { field: string; value: Value | null; unit: string; stance: string; quote: string };
export type Reply = { side: Side; date: string; text: string; tr: string };
export type Message = {
  id: string; side: Side; date: string; text: string;
  tr?: string; trBy?: string; readings?: Reading[]; who?: string;
};
export type Decision =
  | { kind: "accept"; field: string; value: number }
  | { kind: "route"; field: string; to: "client" | "factory" }
  | { kind: "set_aside"; claim: string; reason: string }
  | { kind: "confirm"; claim: string }
  | { kind: "read"; msg: string };
export type Step = { messages: Message[]; decisions: Decision[]; used?: Item["used"] };
export type Released = { revision: number; targets: Record<string, Value> };
export type Item = {
  sku: string; name: Both; unit: "piece" | "pair"; qty: number; max_price: number | null; max_lead: number | null;
  required: string[]; messages: Message[]; decisions: Decision[];
  erp: { version: number; record: Record<string, Value>; log?: string[] };
  released?: Released; replies?: { factory: Reply[]; client: Reply[] }; used?: { factory: number; client: number };
  sheet?: Sheet; pending?: boolean; past?: Step[];
};
export type Seen = {
  id?: string; msg: string; side: Side; value: Value | null; quote: string; date: string; text: Both;
  start?: number; end?: number; stance?: string; source?: "rules" | "model"; note?: Both | null; sum?: string | null;
};
export type Row = {
  field: string; label: Both; code: string; owner: "client" | "buyer"; status: string; reason: Both; blocks: boolean;
  approved: Seen | null; factory: Seen | null; erp: Both | null; target: Value | null; ask: "client" | "factory" | null;
  choice: boolean; limit?: Both; accepted?: boolean; check?: Seen; history?: Seen[];
};
export type Change = {
  field: string; code: string; from_text: Both | null; to_text: Both; quote: string; msg: string; impact: Both | null;
};
export type ToRead = { msg: string; topics: Both[]; numbers: string[]; words: string[]; date: string; side: Both };
export type Evaluation = {
  state: "hold" | "save" | "ready" | "released" | "stop"; blockers: string[]; rows: Row[]; changes: Change[];
  to_read: ToRead[]; refused_readings: { msg: string; field: string; why: Both }[]; value: number | null; quantity: Both;
  drafts: { factory?: Both; client?: Both };
};
export type Sheet = {
  sku: string; name: Both; quantity: Both; erp_version: number; revision: number; notes: Both[];
  lines: { label: Both; code: string; quote: string; date: string; side: Side; text: Both; accepted: boolean }[];
};
export type FieldInfo = { id: string; label: Both; code: string; owner: "client" | "buyer" };
export type Sample = { items: Item[]; fields: FieldInfo[]; model: boolean };
