export type Step = {
  tool: string;
  chosen_by: string;
  refused: { asked: string; reason: string } | null;
  output: Record<string, unknown>;
};
export type Run = {
  id: string;
  status: string;
  summary: string;
  steps: Step[];
  pending: { tool: string; description: string } | null;
  model_answered: boolean;
};
export type Catalog = {
  hospitals: { key: string; name: string; beds: number; agents: string[] }[];
  agents: { key: string; name: string; product: string; goal: string; tools: string[] }[];
  tools: { name: string; description: string; writes: boolean; used_by: string[] }[];
};

export function chooser(step: Step): string {
  if (step.chosen_by === "model") return "model";
  if (step.chosen_by === "runtime") return "runtime default";
  if (step.chosen_by === "only one left") return step.chosen_by;
  return "approved by " + step.chosen_by;
}

export function show(output: Record<string, unknown>): string {
  return Object.entries(output)
    .map(([k, v]) => `${k.replaceAll("_", " ")}: ${format(v)}`)
    .join(" · ");
}

function format(v: unknown): string {
  if (Array.isArray(v)) return v.map(format).join("; ");
  if (v && typeof v === "object") return Object.values(v).join(" ");
  return String(v);
}
