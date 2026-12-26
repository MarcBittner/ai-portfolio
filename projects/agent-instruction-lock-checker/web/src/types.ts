export interface Check { id: string; text: string; kind: "only_when" | "from_variable" | "person_near" | "goal"; action: string;
  condition: string; input: string; variable: string; steps: number; volume: number }
export interface Work { script: string; checks: Check[]; costs: { person: number; agent: number; finished_pct: number } }
export type State = "holds" | "broken" | "idle" | "unknown" | "cannot run";
export interface Verdict { id: string; text: string; kind: Check["kind"]; says: string; state: State; why: string;
  steps: { line: number; text: string }[]; volume?: number; counts?: boolean }
export interface Report { checks: Verdict[]; ready: boolean; model: boolean; value: { now: number; ceiling: number };
  promises: { line: number; topic: string; text: string }[]; unread: { line: number; text: string }[];
  topics: { name: string; line: number; start: boolean;
    moves: { name: string; kind: string; target: string; line: number; lock: string }[] }[] }
export interface Repair { label: string; script: string; works: boolean; steps: number; breaks: string[];
  added: { line: number; text: string }[] }
export interface Reading { check: Check; says: string; source: string; dropped: string }
