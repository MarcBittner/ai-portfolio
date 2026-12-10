import type { Chat } from "./llm";
import { score } from "./store";
import { DEFECT_TYPES, type Brief, type Finding, type Segment } from "./types";

const words = (t: string) => t.replace("_", " ");

export function template(segment: Segment, kept: Finding[]): string {
  if (!kept.length) return `Segment ${segment.id} on ${segment.street}: no defects confirmed. Keep it on the normal inspection cycle.`;
  const risk = score(segment, kept);
  const list = kept.map((f) => `${words(f.type)} at ${f.atM} m (grade ${f.grade})`).join(", ");
  const action = risk.band === "high" ? "Schedule repair this month." : risk.band === "medium" ? "Plan repair this quarter." : "Re-inspect next year.";
  return `Segment ${segment.id} on ${segment.street}, ${segment.diameterMm} mm ${segment.material}: ${list}. Risk score ${risk.score} (${risk.band}). ${action}`;
}

/** Returns why a model draft may not be shown, or null when every number and defect in it is backed by the facts. */
export function check(draft: string, facts: string, kept: Finding[]): string | null {
  if (!draft || draft.length > 700) return "empty or too long";
  const allowed = new Set(facts.match(/\d+(?:\.\d+)?/g) ?? []);
  const stray = (draft.match(/\d+(?:\.\d+)?/g) ?? []).find((n) => !allowed.has(n));
  if (stray) return `it states the number ${stray}, which is not in the reviewed findings`;
  const present = new Set(kept.map((f) => f.type));
  const lower = draft.toLowerCase();
  const patterns = { crack: /\bcrack/, roots: /\broots?\b/, deposit: /\bdeposit/, joint_offset: /\boffset joint|\bjoint offset/ };
  const invented = DEFECT_TYPES.find((t) => !present.has(t) && patterns[t].test(lower));
  return invented ? `it mentions ${words(invented)}, which no reviewer confirmed here` : null;
}

export async function writeBrief(segment: Segment, kept: Finding[], chat: Chat, visitor: string): Promise<Brief> {
  const facts = template(segment, kept);
  const system = "You write a short work order for a sewer repair crew. Use only the facts given. Two or three plain sentences. Do not add numbers, defects or places.";
  try {
    const reply = await chat(system, facts, visitor);
    const problem = check(reply.text, facts, kept);
    if (problem) return { text: facts, writtenBy: "template", model: reply.label, rejected: `Model draft rejected: ${problem}.` };
    return { text: reply.text, writtenBy: "model", model: reply.label };
  } catch (e) {
    return { text: facts, writtenBy: "template", rejected: `Model unavailable: ${(e as Error).message}.` };
  }
}
