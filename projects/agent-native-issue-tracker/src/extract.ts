import { Label, Priority, TeamCode } from "./types";

const w = (re: string, weight: number): [RegExp, number] => [new RegExp(re, "i"), weight];
const TEAM_CUES: Record<TeamCode, [RegExp, number][]> = {
  PLAT: [w("\\bsync", 3), w("\\bgraphql\\b", 3), w("\\bapi\\b", 2), w("\\bdatabase|\\bpostgres", 3), w("\\bquer(y|ies)\\b", 2), w("\\bwebhook", 3), w("\\bserver\\b", 2), w("\\blatency\\b", 2), w("\\brate limit", 3), w("\\bmigration", 2), w("\\bsearch index", 3)],
  WEB: [w("\\bboard\\b", 3), w("\\bbrowser\\b", 3), w("\\breact\\b", 3), w("dark mode", 3), w("\\bshortcut", 3), w("\\bkeyboard\\b", 3), w("\\bscroll", 2), w("\\bmodal\\b", 3), w("\\bsidebar\\b", 3), w("list view", 3), w("\\bbutton\\b", 2)],
  MOB: [w("\\bios\\b", 3), w("\\bandroid\\b", 3), w("\\bmobile\\b", 3), w("push notification", 3), w("\\bswipe", 3), w("app store", 3), w("\\bwidget\\b", 2)],
  AI: [w("\\bagents?\\b", 3), w("\\bprompts?\\b", 3), w("\\bllm\\b", 3), w("\\bmodel\\b", 2), w("auto-?label", 3), w("\\bsuggest", 2), w("\\bsummar", 3), w("\\bcopilot\\b", 3), w("\\bai\\b", 2)],
};
const URGENT = [/\bblocking\b/i, /\boutage\b/i, /data loss/i, /\blost (work|data)\b/i, /\bcustomers? lost\b/i, /\bcrash/i, /\bsecurity\b/i, /\bp0\b/i, /can'?t log ?in/i, /\bin production\b/i];
const HIGH = [/\bregression\b/i, /\bbroken\b/i, /\bfails?\b/i, /\bwrong\b/i, /\berrors?\b/i, /\bdelayed\b/i];
const LOW = [/nice to have/i, /would be nice/i, /when someone has time/i, /when you get a chance/i, /\bminor\b/i, /\bcosmetic\b/i, /\bpolish\b/i, /\bsomeday\b/i, /\ba bit\b/i];
const NEGATED_LOW = /\b(not|isn'?t|never)\s+(a\s+)?(just\s+)?(minor|cosmetic|nice to have)/i;
const LABEL_CUES: [Label, RegExp][] = [
  ["Security", /\b(security|leak|injection|permission)/i],
  ["Bug", /\b(bug|broken|crash|fails?|error|regression|lost|drops?|dropping|wrong|stuck)\b/i],
  ["Performance", /\b(slow|sluggish|latency|jank|lag|timeouts?)\b/i],
  ["Feature", /\b(add|support for|would like|allow|option to|ability|could we|remind)\b/i],
  ["Improvement", /\b(improve|clean ?up|polish|contrast|confusing|better)\b/i],
  ["Docs", /\b(docs|documentation|readme)\b/i],
];

export const VERSIONS = ["v0-team-only", "v1-lexicon", "v2-eager"] as const;
export type Version = (typeof VERSIONS)[number];

export interface Extracted { team: TeamCode | null; priority: Priority | null; labels: Label[]; title: string }

function scoreTeams(text: string): [TeamCode, number][] {
  return (Object.keys(TEAM_CUES) as TeamCode[])
    .map((t): [TeamCode, number] => [t, TEAM_CUES[t].reduce((s, [re, wt]) => s + (re.test(text) ? wt : 0), 0)])
    .sort((a, b) => b[1] - a[1]);
}

export function ruleTeam(text: string, version: Version = "v1-lexicon"): TeamCode | null {
  const [top, second] = scoreTeams(text);
  if (version === "v2-eager") return top[1] > 0 ? top[0] : null;
  return top[1] >= 3 && top[1] - second[1] >= 2 ? top[0] : null;
}

export function rulePriority(text: string, version: Version = "v1-lexicon"): Priority | null {
  if (version === "v0-team-only") return null;
  const low = LOW.some((r) => r.test(text));
  if (version === "v2-eager") {
    if (low) return 4;
    if (URGENT.some((r) => r.test(text))) return 1;
    return HIGH.some((r) => r.test(text)) ? 2 : null;
  }
  if (URGENT.some((r) => r.test(text))) return 1;
  if (HIGH.some((r) => r.test(text))) return 2;
  return low && !NEGATED_LOW.test(text) ? 4 : null;
}

export function ruleLabels(text: string): Label[] {
  return LABEL_CUES.filter(([, re]) => re.test(text)).map(([l]) => l);
}

export function ruleTitle(text: string): string {
  const first = text.split(/(?<=[.!?])\s/)[0].replace(/[.!?]+$/, "");
  const words = first.split(/\s+/);
  const cut = words.slice(0, 9).join(" ");
  return (words.length > 9 ? cut + "..." : cut).replace(/^./, (c) => c.toUpperCase());
}

export function extract(text: string, version: Version = "v1-lexicon"): Extracted {
  return {
    team: ruleTeam(text, version),
    priority: rulePriority(text, version),
    labels: version === "v0-team-only" ? [] : ruleLabels(text),
    title: ruleTitle(text),
  };
}

const SECRET = /\b(api[_-]?key|token|secret|password)\s*[:=]\s*\S+/gi;
const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/g;
const INSTRUCTION = /(ignore (all |any )?(previous|prior|above) instructions|disregard (the )?(above|previous)|system prompt|\bmark all\b|\bassign all\b|\bclose all\b)/i;

export function redact(text: string): { text: string; redactions: string[]; instructionLike: boolean } {
  const redactions: string[] = [];
  let out = text.replace(SECRET, (m) => { redactions.push(`secret (${m.split(/[:=]/)[0].trim()})`); return "[SECRET]"; });
  out = out.replace(EMAIL, () => { redactions.push("email address"); return "[EMAIL]"; });
  return { text: out, redactions, instructionLike: INSTRUCTION.test(text) };
}

const STOP = new Set("the a an and or of to in on for is are be with when while it its this that we you they as at by from can could not no".split(" "));
export function tokens(text: string): string[] {
  return text.toLowerCase().replace(/[^a-z0-9\s]/g, " ").split(/\s+/).filter((t) => t.length > 2 && !STOP.has(t)).map((t) => t.replace(/(ing|ed|s)$/, ""));
}
export function similarity(a: string, b: string): number {
  const x = new Set(tokens(a)), y = new Set(tokens(b));
  if (!x.size || !y.size) return 0;
  let n = 0;
  for (const t of x) if (y.has(t)) n++;
  return Math.round((n / Math.min(x.size, y.size)) * 100) / 100;
}
