export type Loss = number | "no limit";
export type Source = "deployed" | "fixed" | "own";

export interface Step {
  n: number | null; at: string; hour: number; by_thief: boolean; text: string; rule: string; loss_so_far: Loss;
}
export interface Outcome { loss: Loss; breaks_rule: boolean; ends: string; steps: Step[] }
export interface Signer { name: string; how: string[]; from_outside: string[] }
export interface Row extends Outcome {
  id: string; kind: "key" | "login"; title: string; names: string[]; holder: string; signers: Signer[]; may: string[];
}
export interface Pair extends Outcome { a: string; b: string }
export interface Report {
  hours: number; design_needs: number; needs: number | null; sentence: string; rows: Row[]; pairs: Pair[];
  smallest_sets: string[][]; read_as_allowed: string[]; states: number; searches: number; ms: number;
  fix?: string; description?: string;
}
export interface Told { n: number; at_minute: number; ok: boolean; answer: string }
export interface Run {
  design: string; stolen: string[]; found_in: string; computed: Loss; outcome: Outcome | null; told: Told[];
  finished: boolean; problem: string | null;
}
export interface Entry { minute: number; ms: number; what: string; text: string }
export interface LogLine { n: number; hour: string; who: string; key: string; what: string; decision: string; before: string; hash: string }
export interface Live {
  seconds_left: number; minute: number; run: Run; tokens: number | null; bonds: number | null; without_a_bond: number | null;
  price: number | null; paused: string | null; minting: string; measured: Loss | null;
  pause_after: { minutes: number; ms: number } | null; custodian_answers: boolean; watcher_runs: boolean;
  journal: Entry[]; log_lines: number; log: LogLine[];
}
export interface ChangeRequest { id: string; title: string; says: string; diff: string }
export interface Decision {
  verdict: "pass" | "person" | "blocked"; exit_code: number; reasons: string[]; needs_before: number | null; needs_after: number | null;
  one_key_costs: { what: string; before: Loss; after: Loss }[]; attack?: Outcome & { stolen: string[] }; read_as_allowed: string[];
  states: number; ms: number;
}
