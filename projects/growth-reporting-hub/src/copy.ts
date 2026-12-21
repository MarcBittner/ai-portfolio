import { assets, concepts } from "./creative.ts";
import { chat } from "./llm.ts";

export const LIMITS = { headline: 30, body: 90 };

export interface Suggestion { tags: string[]; copy: { text: string; ok: boolean; why: string }[]; source: string; note: string }

export function checkCopy(text: string): { ok: boolean; why: string } {
  if (text.length > LIMITS.body) return { ok: false, why: `${text.length} characters, over the ${LIMITS.body} limit` };
  if (/\b(guarantee[sd]?|cure[sd]?|#1|best in the world)\b/i.test(text)) return { ok: false, why: "claims a store policy would reject" };
  return { ok: true, why: "" };
}

function fromRules(angle: string, name: string): { tags: string[]; lines: string[] } {
  const words = angle.split(/\s+/).filter((w) => w.length > 3);
  return {
    tags: [...new Set([...words, ...(/mp4|mov/i.test(name) ? ["video"] : ["static"])])].slice(0, 4),
    lines: [`Try ${angle} tonight.`, `${angle[0].toUpperCase()}${angle.slice(1)}, in minutes a day.`, "Start free for 7 days."],
  };
}

export async function suggest(assetId: string, visitor: string): Promise<Suggestion> {
  const asset = assets.find((a) => a.id === assetId);
  const concept = concepts.find((c) => c.id === asset?.conceptId);
  if (!asset || !concept) throw new Error("unknown asset");
  const rules = fromRules(concept.angle, asset.name);
  const reply = await chat(
    "You write mobile app ad copy. Reply with exactly 3 lines, one ad line each, under 90 characters, no numbering, no quotes, no medical claims.",
    `App concept: ${concept.name}. Angle: ${concept.angle}. Asset: ${asset.kind}.`,
    visitor,
    90,
  );
  const modelLines = reply?.text.split("\n").map((l) => l.replace(/^[-*\d.)\s"]+|"$/g, "").trim()).filter(Boolean).slice(0, 3) ?? [];
  const lines = modelLines.length ? modelLines : rules.lines;
  return {
    tags: rules.tags,
    copy: lines.map((text) => ({ text, ...checkCopy(text) })),
    source: modelLines.length ? reply!.label : "rules",
    note: modelLines.length
      ? `Drafted by ${reply!.label}${reply!.tier ? ` (${reply!.tier} tier)` : ""}; every line is checked by code before you can accept it.`
      : "No model answered, so these lines come from fixed templates.",
  };
}

export function accept(assetId: string, tags: string[], lines: string[]) {
  const asset = assets.find((a) => a.id === assetId);
  if (!asset) throw new Error("unknown asset");
  const bad = lines.find((l) => !checkCopy(l).ok);
  if (bad) throw new Error(`"${bad.slice(0, 40)}" fails the copy check`);
  asset.tags = [...new Set([...asset.tags, ...tags])].slice(0, 8);
  asset.copy = [...new Set([...asset.copy, ...lines])].slice(0, 8);
  return asset;
}
