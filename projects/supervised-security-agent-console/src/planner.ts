import { Action, Ask } from "./types";

export interface Ranking {
  order: string[];
  fromModel: number;
  filled: number;
  tier: string;
  label: string;
  note: string;
}

const SYSTEM = "You plan a security assessment of a shop with a web app, cloud account and AI assistant. Reply only with probe ids separated by commas, most valuable first.";

export function rankPrompt(probes: Action[]): string {
  return probes.map((p) => `${p.id}: ${p.purpose}`).join("\n");
}

export function parseRanking(text: string, probes: Action[]): string[] {
  const known = new Set(probes.map((p) => p.id));
  const seen = new Set<string>();
  const out: string[] = [];
  for (const m of text.toUpperCase().match(/P\d+/g) ?? []) {
    if (known.has(m) && !seen.has(m)) { seen.add(m); out.push(m); }
  }
  return out;
}

export async function rankProbes(ask: Ask | undefined, probes: Action[]): Promise<Ranking> {
  const base = probes.map((p) => p.id);
  if (!ask) return { order: base, fromModel: 0, filled: base.length, tier: "none", label: "", note: "no model: discovery order" };
  try {
    const r = await ask(SYSTEM, rankPrompt(probes), 60);
    const picked = parseRanking(r.text, probes);
    const order = [...picked, ...base.filter((id) => !picked.includes(id))];
    const note = picked.length ? `model ordered ${picked.length} of ${base.length}; code filled the rest` : "model reply held no valid probe ids; discovery order used";
    return { order, fromModel: picked.length, filled: base.length - picked.length, tier: r.tier, label: r.label, note };
  } catch (e) {
    return { order: base, fromModel: 0, filled: base.length, tier: "error", label: "", note: e instanceof Error ? e.message : String(e) };
  }
}
