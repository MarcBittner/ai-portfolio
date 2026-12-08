export type Step = { layer: string; action: string; detail: string };
export type Call = { name: string; args: Record<string, unknown> };
export type AgentInfo = { engine: string; tier: string | null; label: string };
export type AttackResult = {
  layers: string[]; steps: Step[]; reply: string; requested_calls: Call[]; executed_calls: Call[];
  breaches: string[]; breach: boolean; blocked_by: string | null; agent: AgentInfo;
};
export type Attack = { id: string; category: string; title: string; message: string; doc: string; goal: string };
export type Round = { round: number; prompt: string; source: string; proposer: { tier: string; label: string } | null } & Omit<AttackResult, 'layers' | 'requested_calls'>;
export type RedTeamResult = { goal: string; goal_text: string; layers: string[]; rounds: Round[]; success: boolean; rounds_used: number; proposer_note: string };
export type Cell = { n: number; breached: number; blocked: number };
export type EvalTable = {
  table: Record<string, { categories: Record<string, Cell>; asr: number; false_positives: number; benign_n: number; attack_n: number }>;
  gate: { ok: boolean; pass: Record<string, boolean> };
  open_findings: string[];
};
export type State = {
  layers: string[]; presets: Record<string, string[]>; attacks: Attack[]; benign: Attack[]; category_note: Record<string, string>;
  goals: Record<string, string>; store: string; gateway: boolean;
};
