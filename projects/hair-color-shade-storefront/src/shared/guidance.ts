import { SHADES } from "./catalog";
import { DEFAULT_PROFILE, matchShades, salonReason, type Profile } from "./match";

export interface Answer {
  text: string;
  shadeIds: string[];
  salon: boolean;
  source: "model" | "rules" | "safety";
  note: string;
}

export type Complete = (system: string, prompt: string) => Promise<string>;

const WORD_LEVELS: [RegExp, number][] = [
  [/\bblack\b/, 2],
  [/\bdark brown\b/, 3],
  [/\blight brown\b/, 6],
  [/\bbrown\b|\bbrunette\b/, 4],
  [/\bdark blond/, 7],
  [/\bblond/, 8],
];

/** Reads what the shopper typed over the shade finder's current answers. */
export function readQuestion(q: string, base: Profile = DEFAULT_PROFILE): Profile {
  const t = q.toLowerCase();
  const p = { ...base };
  const now = t.split(/\b(?:want|go(?:ing)?|make it|to be)\b/)[0] ?? t;
  const level = WORD_LEVELS.find(([re]) => re.test(now));
  if (level) p.level = level[1];
  const pct = t.match(/(\d{1,3})\s*%/);
  if (pct) p.gray = Math.min(100, Number(pct[1]));
  else if (/\b(all|mostly|fully) gr[ae]y/.test(t)) p.gray = 80;
  else if (/gr[ae]y|roots/.test(t)) p.gray = Math.max(p.gray, 30);
  if (/lighter|brighten|blonder|go blond/.test(t)) p.goal = "lighter";
  else if (/darker|deeper|richer/.test(t)) p.goal = "darker";
  else if (/gr[ae]y|cover/.test(t)) p.goal = "cover-gray";
  if (/\bwarm|golden|caramel|copper|honey/.test(t)) p.tone = "warm";
  else if (/\bcool|ash|brassy/.test(t)) p.tone = "cool";
  if (/henna/.test(t)) p.history = "henna";
  else if (/bleach|highlight/.test(t)) p.history = "bleach";
  else if (/box (dye|color)|drugstore/.test(t)) p.history = "box-dye";
  if (/allerg|rash|reaction|itch|swell|burn(ed|ing)? my/.test(t)) p.reaction = true;
  return p;
}

const BANNED = /\b(guarantee[sd]?|allergy[- ]free|hypoallergenic|no patch test|skip (the|a) patch test|100% safe|completely safe|damage[- ]free)\b/i;

/** The model may only explain the shades the rules already chose. */
export function checkModelText(text: string, allowed: string[]): string | null {
  if (text.length < 30 || text.length > 600) return "answer was the wrong length";
  if (BANNED.test(text)) return "answer made a safety promise";
  const lower = text.toLowerCase();
  // Longest names first, so "Dark Blonde" is not also read as another shade's name.
  let rest = lower;
  const named: string[] = [];
  for (const s of [...SHADES].sort((a, b) => b.name.length - a.name.length)) {
    if (rest.includes(s.name.toLowerCase())) {
      named.push(s.id);
      rest = rest.split(s.name.toLowerCase()).join(" ");
    }
  }
  if (named.some((id) => !allowed.includes(id))) return "answer named a shade that does not suit this hair";
  if (!named.length) return "answer named no shade";
  return null;
}

const SYSTEM =
  "You are a hair color guide for an online store. Recommend only the shades listed by the user, by their exact names. " +
  "Answer in two or three short plain sentences. No promises about safety or results. No lists or markdown.";

export async function answerQuestion(question: string, base: Profile, complete?: Complete): Promise<Answer> {
  const profile = readQuestion(question, base);
  const reason = salonReason(profile);
  if (reason) return { text: reason, shadeIds: [], salon: true, source: "safety", note: "Safety rule. No model was asked." };
  const matches = matchShades(profile);
  const best = matches[0];
  if (!best)
    return { text: "I cannot reach that result safely at home. A colorist can plan it with you in a salon.", shadeIds: [], salon: true, source: "safety", note: "No home shade fits." };
  const shadeIds = matches.map((m) => m.shade.id);
  const rules = (note: string): Answer => ({
    text: `Start with ${best.shade.name}: ${best.why}.` + (matches[1] ? ` ${matches[1].shade.name} is the other one to look at.` : "") + " Do a patch test 48 hours before you color.",
    shadeIds,
    salon: false,
    source: "rules",
    note,
  });
  if (!complete) return rules("Written by the store's own rules.");
  try {
    const list = matches.map((m) => `${m.shade.name} (${m.why})`).join("; ");
    const text = (await complete(SYSTEM, `Shopper wrote: ${JSON.stringify(question)}\nShades that suit them: ${list}`)).trim();
    const problem = checkModelText(text, shadeIds);
    if (problem) return rules(`The model's answer was rejected (${problem}). Written by the store's own rules.`);
    return { text, shadeIds, salon: false, source: "model", note: "Written by a language model and checked against the shade rules." };
  } catch {
    return rules("The model did not answer. Written by the store's own rules.");
  }
}
