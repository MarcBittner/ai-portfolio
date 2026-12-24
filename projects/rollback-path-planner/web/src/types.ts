export type Files = Record<string, string>;
export type Settings = Record<string, string | number | boolean>;

export interface Problem {
  layer: string; text: string; level: "broken" | "look"; code: number; service: string;
  release: "" | "current" | "previous"; where: string; sql: string; line: number; new: boolean; before: boolean;
}
export interface Step {
  id: string; kind: string; title: string; why: string; command: string; skip: boolean; sql?: string;
  problems: Problem[]; status: "ok" | "look" | "broken" | "skipped"; at: number;
}
export interface Rehearsal {
  steps: Step[]; safe: boolean; rolled_back: boolean; minutes: number; total_minutes: number; broken_steps: number; left: string[];
}
export interface Option {
  key: string; title: string; verdict: string; minutes: number; reason: string; rehearsal: Rehearsal | null;
}
export interface Coverage { path: string; layer: string; state: string; note: string }
export interface Advice {
  options: Option[]; recommended: string; headline: { do: string; why: string }; coverage: Coverage[];
  settings: Settings; failing_choices: string[]; failing_flag: string; before: Problem[];
  facts: {
    services: { name: string; platform: string; old: string; new: string }[];
    migration: string; autosync: boolean | null; apps: string[]; flags_on: string[];
  };
}
export interface Check { text: string; ok: boolean; detail: string }
export interface Draft { sql: string; source: "model" | "rules"; label: string; note: string; rejected: string; checks: Check[] }
export interface Sample { files: Files; layers: Record<string, string>; model: boolean }
