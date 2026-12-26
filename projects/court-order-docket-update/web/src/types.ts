export type Kind = "order" | "rule" | "service" | "agreed";

export interface Entry {
  id: string; name: string; key: string; kind: Kind; date: string | null; source: string; anchor: string;
  days: number | null; direction: string; mail: boolean; trigger: string | null; done: boolean; off: boolean;
}

export interface Workspace {
  id: string; version: number; today: string; entries: Entry[];
  history: { title: string; lines: string[] }[]; undo: Entry[] | null;
}

export type Status = "moves" | "stays" | "off" | "new" | "waits" | "done";

export interface Row {
  id: string; name: string; key: string; kind: Kind; source: string; before: string | null; after: string | null; status: Status;
  why: string[]; warnings: string[]; explicit: boolean; start: number | null; end: number | null;
}

export interface Hold {
  id: string; kind: string; question: string; start: number; end: number; answer: string | null; suggested: string;
  options: { value: string; label: string }[];
}

export interface Plan {
  rows: Row[]; holds: Hold[]; refused: { claim: string; quote: string; reason: string }[]; fingerprint: string; ready: boolean;
  changes: number; order_date: string | null; version: number; model_ops: unknown[] | null; label: string | null;
}

export interface Start { matter: string; orders: { id: string; title: string; text: string }[]; model: boolean }
