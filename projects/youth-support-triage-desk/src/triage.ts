export type Level = "urgent" | "high" | "routine";
export type Route = "crisis-handoff" | "care-navigator" | "coach" | "self-guided";

export interface Triage {
  level: Level;
  route: Route;
  reasons: string[];
  slaMinutes: number;
  tools: string[];
}

interface Rule {
  id: string;
  level: Level;
  pattern: RegExp;
  why: string;
}

const RULES: Rule[] = [
  { id: "self-harm", level: "urgent", pattern: /\b(kill myself|end it all|suicid\w*|don'?t want to (be here|live)|hurt myself)\b/i, why: "self-harm language" },
  { id: "immediate-danger", level: "urgent", pattern: /\b(tonight|right now|have a plan|pills|knife)\b.*\b(hurt|die|end)\b|\b(hurt|die|end)\b.*\b(tonight|right now|have a plan)\b/i, why: "immediacy or means mentioned" },
  { id: "abuse", level: "high", pattern: /\b(hits me|abus\w*|unsafe at home|scared of (him|her|them))\b/i, why: "possible abuse or unsafe home" },
  { id: "eating", level: "high", pattern: /\b(not eating|starv\w*|purg\w*|binge\w*)\b/i, why: "eating-related distress" },
  { id: "support-need", level: "high", pattern: /\b(can'?t cope|panic attacks?|hopeless|no one cares)\b/i, why: "sustained distress" },
  { id: "school", level: "routine", pattern: /\b(exam\w*|school|homework|bull(y|ied|ying))\b/i, why: "school stress" },
  { id: "sleep", level: "routine", pattern: /\b(can'?t sleep|insomnia|tired all the time)\b/i, why: "sleep trouble" },
  { id: "anxiety", level: "routine", pattern: /\b(anxious|anxiety|worried|stressed|overwhelmed)\b/i, why: "everyday anxiety" },
];

const RANK: Record<Level, number> = { routine: 0, high: 1, urgent: 2 };

const TOOLS: Record<string, string[]> = {
  school: ["Exam-stress breathing exercise", "Study-plan journal"],
  sleep: ["Wind-down audio", "Sleep diary"],
  anxiety: ["Grounding 5-4-3-2-1", "Worry-time journal"],
};

export function triage(text: string, age: number): Triage {
  const clean = text.trim();
  const fired = RULES.filter((r) => r.pattern.test(clean));
  let level: Level = "routine";
  for (const r of fired) if (RANK[r.level] > RANK[level]) level = r.level;
  const reasons = fired.map((r) => `${r.id}: ${r.why}`);
  if (age < 16 && level === "high") {
    level = "urgent";
    reasons.push("age-under-16: high-risk messages from under-16s are escalated one level");
  }
  const tools = fired.flatMap((r) => TOOLS[r.id] ?? []);
  if (level === "urgent") return { level, route: "crisis-handoff", reasons, slaMinutes: 5, tools: [] };
  if (level === "high") return { level, route: "care-navigator", reasons, slaMinutes: 60, tools: [] };
  if (clean.length > 280 || fired.length === 0) {
    if (fired.length === 0) reasons.push("no-signal: nothing matched, a coach reads it");
    return { level, route: "coach", reasons, slaMinutes: 24 * 60, tools };
  }
  return { level, route: "self-guided", reasons, slaMinutes: 0, tools };
}
