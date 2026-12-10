export const LANES = ["goal", "audience", "idea", "risk", "question", "next"] as const;
export type Lane = (typeof LANES)[number];
export const TITLES: Record<Lane, string> = { goal: "Goals", audience: "Audience", idea: "Ideas", risk: "Risks", question: "Open questions", next: "Next steps" };
export const VERSIONS = ["v1", "v2", "v3"] as const;
export type Version = (typeof VERSIONS)[number];
export const VERSION_NOTES: Record<Version, string> = {
  v1: "in production: first keyword list",
  v2: "candidate: wider cues for risks, audiences and next steps",
  v3: "candidate: trimmed cue list, drops most risk wording",
};
export const MAX_LINES = 14;

export interface Note { id: string; lane: Lane; text: string; source: number; by: "rules" | "model" }
export interface Rejected { reply: string; reason: string }
export interface Board { lines: string[]; notes: Note[]; rejected: Rejected[]; blocked: string[]; gaps: string[]; truncated: number }

const INJECTION = /\b(ignore (all|any|the|previous|prior)\b.*\b(instructions?|rules)|system prompt|you are now|disregard (the|all|previous))/i;

export function splitBrief(text: string): string[] {
  return text
    .split(/\n+|(?<=[.!?])\s+(?=[A-Z0-9])/)
    .map((s) => s.replace(/^\s*(?:[-*•]|\d+[.)])\s*/, "").trim())
    .filter((s) => s.length > 7 && !s.endsWith(":"));
}

type Cues = [Lane, RegExp][];
const V1: Cues = [
  ["question", /\?$/],
  ["risk", /\brisks?\b/i],
  ["goal", /\b(goal|objective|aim)\b/i],
  ["audience", /\b(users?|customers?|audience)\b/i],
  ["next", /\bnext\b/i],
];
const V2: Cues = [
  ["question", /\?$|\b(unclear|not sure|undecided|open question|we don't know|tbd)\b/i],
  ["next", /^(next|first|then|this week|by (monday|friday|next)|schedule|book|draft|send|ship|interview|set up|write|run)\b|\bnext step/i],
  ["risk", /\b(risks?|might|may not|(?<!we )could|blocker|worried|concern|fail|churn|slip|depends on|too slow|expensive|leak)\b/i],
  ["goal", /\b(goal|objective|aim|we want|success (is|means|looks)|increase|reduce|grow|reach|cut)\b/i],
  ["audience", /^(for|our (users|buyers|audience)|target|primary|secondary|audience)\b|\b(managers?|teams? who|facilitators?|buyers?|admins?|customers who|users who)\b/i],
  ["idea", /\b(idea|we could|let people|add|offer|template|feature|try)\b/i],
];
const V3: Cues = [...V2.filter(([lane]) => lane !== "risk"), ["risk", /\brisks?\b/i]];
const CUES: Record<Version, Cues> = { v1: V1, v2: V2, v3: V3 };

export function classify(line: string, version: Version = "v2"): Lane {
  // An explicit "Label:" prefix outranks any keyword.
  const label = line.match(/^(goal|audience|idea|risk|question|next)s?\s*:/i)?.[1].toLowerCase() as Lane | undefined;
  return label ?? CUES[version].find(([, re]) => re.test(line))?.[0] ?? "idea";
}

export function shorten(line: string, words = 14): string {
  const w = line.replace(/^(goal|audience|idea|risk|question|next step|next)s?\s*:\s*/i, "").replace(/\.$/, "").split(/\s+/);
  return w.length > words ? `${w.slice(0, words).join(" ")}…` : w.join(" ");
}

const STOP = new Set("the and for with that this from they them their our are was will have has can not but into per who what when how should would could about than then more less".split(" "));
const stems = (s: string) => (s.toLowerCase().match(/[a-z]{3,}/g) ?? []).filter((w) => !STOP.has(w)).map((w) => w.slice(0, 4));

/** A model note survives only if its words and numbers come from the line it cites. */
export function groundingProblem(note: string, line: string): string | null {
  const have: string[] = line.match(/\d+(?:\.\d+)?/g) ?? [];
  const invented = (note.match(/\d+(?:\.\d+)?/g) ?? []).find((n) => !have.includes(n));
  if (invented) return `number ${invented} is not in the cited line`;
  const words = stems(note);
  if (!words.length) return "empty note";
  const source = new Set(stems(line));
  const share = words.filter((w) => source.has(w)).length / words.length;
  return share >= 0.6 ? null : `only ${Math.round(share * 100)}% of its words are in the cited line`;
}

export function buildBoard(brief: string, version: Version = "v2", modelReply?: string): Board {
  const all = splitBrief(brief);
  const blocked = all.filter((l) => INJECTION.test(l));
  const safe = all.filter((l) => !INJECTION.test(l));
  const lines = safe.slice(0, MAX_LINES);
  const rejected: Rejected[] = [];
  const fromModel = new Map<number, { lane: Lane; text: string }>();
  for (const raw of (modelReply ?? "").split("\n").map((s) => s.trim()).filter(Boolean)) {
    const m = raw.match(/^\W*(\d+)\s*[|.):\-]?\s*\|?\s*\**(GOAL|AUDIENCE|IDEA|RISK|QUESTION|NEXT)S?\**\s*[|:\-]\s*(.+)$/i);
    if (!m) { rejected.push({ reply: raw.slice(0, 120), reason: "not in the required format" }); continue; }
    const n = Number(m[1]);
    if (n < 1 || n > lines.length) { rejected.push({ reply: raw.slice(0, 120), reason: `there is no line ${n}` }); continue; }
    if (fromModel.has(n)) continue;
    const text = m[3].replace(/\|.*$/, "").trim();
    const problem = groundingProblem(text, lines[n - 1]);
    if (problem) rejected.push({ reply: raw.slice(0, 120), reason: problem });
    else fromModel.set(n, { lane: m[2].toLowerCase() as Lane, text: shorten(text) });
  }
  const notes: Note[] = lines.map((line, i) => {
    const m = fromModel.get(i + 1);
    return { id: `n${i + 1}`, source: i + 1, lane: m?.lane ?? classify(line, version), text: m?.text ?? shorten(line), by: m ? "model" : "rules" };
  });
  const need: [Lane, string][] = [
    ["goal", "No goal: the team cannot tell if this worked."],
    ["audience", "No audience: nobody to ship early to."],
    ["risk", "No risk named: ask what would make this fail."],
    ["next", "No next step: nothing starts on Monday."],
  ];
  const gaps = need.filter(([lane]) => !notes.some((n) => n.lane === lane)).map(([, msg]) => msg);
  return { lines, notes, rejected, blocked, gaps, truncated: safe.length - lines.length };
}
