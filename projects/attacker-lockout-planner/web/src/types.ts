export type Docs = { iam: string; trail: string; estate: string };
export type Break = { service: string; minutes: number | null };
export type Choice = { id: string; label: string; about: string; breaks: Break[]; minutes: number };
export type Step = Choice & { commands: string[]; clock: string; undone: string; closed_by: number | null };
export type Row = { id: string; kind: string; name: string; seen: string; cells: { held: boolean; why: string }[] };
export type Report = {
  rows: Row[]; steps: Step[]; locked_out: boolean; held_now: number; ways: number; locked_at: string | null; locked_minutes: number | null;
  evidence: { host: string; state: "open" | "kept" | "lost" }[]; start: string; warnings: string[];
  gate: { ok: boolean; title: string; detail: string }[]; menu: Choice[]; services: string[];
};
export type Work = { documents: Docs; plan: string[] };
