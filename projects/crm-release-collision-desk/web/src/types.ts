export type FileMap = Record<string, string>;
export interface Replace { field: string; from: string; to: string }
export interface Change {
  id: string; title: string; owner: string; asked_by: string; hours: number; saves: number;
  deletes: string[]; replaces: Replace[]; files: FileMap;
}
export interface Workspace { org: FileMap; changes: Change[]; records: string; events: string; admins: Record<string, number> }
export interface Fix { id: string; title: string; file: string; owner: string; hours: number; diff: string[] }
export interface Issue {
  id: string; kind: string; file: string; loud: boolean; title: string; detail: string; records: string[]; premium: number;
  line: number; line_text: string; fix: Fix | null; changes: string[]; goes_away_with: string[];
}
export interface Trace { name: string; premium: number; before: string[]; after: string[] }
export interface Report {
  included: string[]; issues: Issue[]; not_checked: { file: string; why: string }[]; fixes: Fix[];
  hours: Record<string, { used: number; has: number }>; over: string[]; verdict: "stop" | "unsure" | "go";
  confirm: { text: string; records: number }[]; traces: Record<string, Trace>;
  today: { emails: number; tasks: number }; after: { emails: number; tasks: number }; saves: number; records: number; money: string;
}
export interface Best { included: string[]; fixes: string[]; saves: number; complete: boolean; left_out: { id: string; why: string }[] }
export interface Work { workspace: Workspace; included: string[]; fixes: string[]; best: Best | null }
