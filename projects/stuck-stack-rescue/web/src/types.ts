export type Action = "skip" | "repair" | "wait" | "decide" | "leave";
export interface Change { setting: string; old: string; new: string }
export interface Red {
  token: string; stack: string; logical: string; type: string; physical: string; reason: string;
  kind: string; action: Action; why: string; how: string; skippable: boolean; changes: Change[];
}
export interface Draft { skip: string[]; done: string[] }
export interface Reason { token: string; why: string }
export interface Round { skip: string[]; status: string; errors: Reason[]; failed: Reason[]; command: string }
export interface Option { id: string; title: string; result: string; text: string; out_of_line: number | null }
export interface Patch { stack: string; text: string | null; diff: string; note: string }
export interface After {
  runs: { token: string; logical: string; type: string; runs: string; changes: Change[] }[];
  risks: string[]; patches: Patch[]; out_of_line: { token: string; kind: string; how: string }[];
}
export interface Plan {
  skip: string[]; repair: string[]; wait: string[]; decide: string[]; leave: string[];
  next_failures: string[]; red: number; complete: boolean;
}
export interface Result {
  stack: string; region: string; state: string; started: string; stopped: string; attempts: number;
  stacks: string[]; templates: string[];
  cause: { stack: string; logical: string; type: string; reason: string } | null;
  warnings: { text: string; command?: string }[]; red: Red[]; plan: Plan | null; rounds: Round[];
  advice: string; command: string; runbook: string; options: Option[]; after: After | null;
}
export type Templates = Record<string, { before: string; attempted: string }>;
export interface Sample { id: string; title: string; events: string; templates: Templates }
export interface Gate {
  clear: boolean; notes: string[];
  problems: { token: string; setting: string; template: string; running: string; why: string }[];
}
