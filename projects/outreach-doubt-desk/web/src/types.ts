export type Status = "ask" | "feed" | "send" | "rep" | "no" | "sent";
export type Play = "renew" | "expand" | "intro";
export type FeedName = "crm" | "billing" | "product" | "support" | "people";
export type TableName = FeedName | "messages";

export interface RecordRow { system: string; label: string; id: string; name: string; domain: string; says: string; joined?: string }
export interface Side { key: string; name: string; records: RecordRow[] }
export interface Outcome { status: Status | "open"; why: string }
export interface Question {
  kind: "match" | "feed"; if_yes: Outcome; if_no: Outcome;
  a?: string; b?: string; reason?: string; left?: Side; right?: Side; feed?: FeedName; hides?: string;
}
export interface Message {
  id: string; agent: string; company: string; email: string; person: string; because: string; play: Play; first_play: Play;
  status: Status; why: string; question: Question | null; not_asked: string[]; open_questions: number; rule: string; better: Play | "";
  ticket: string; owner: string; draft: string; seen: string; records: RecordRow[];
}
export interface FeedState {
  name: FeedName; label: string; synced: string; age_hours: number; limit_hours: number; late: boolean; messages: number;
}
export interface View {
  now: string; messages: Message[]; counts: Record<Status, number>; feeds: FeedState[];
  answers: { index: number; a: string; b: string; same: boolean }[]; doubts: { found: number; matter: number };
}
export interface Sent { message: string; company: string; email: string; play: Play; text: string; at: string }
export interface Rules { quiet_days: number; full_percent: number; renew_days: number; deal_days: number; claims: string[] }
export interface Workspace {
  now: string; tables: Record<TableName, string>;
  feeds: Record<FeedName, { synced: string; limit_hours: number; pending: string }>;
  rules: Rules; answers: unknown[]; switches: Record<string, Play>; sent: Sent[];
}
export interface Draft { by: "model" | "template"; text: string; refused: string[]; tries: number; note: string }
export interface Sample { workspace: Workspace; view: View; columns: Record<TableName, string[]>; model: boolean }
