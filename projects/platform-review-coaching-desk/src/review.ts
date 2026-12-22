import { CHANGES, ENGINEERS, type Change } from "./data.js";
import { RULES, kindOf, type Rule, type Theme } from "./standard.js";

export interface Waiver { ruleId: string; changeId: string; reason: string; owner: string; days: number }
export interface Finding {
  ruleId: string; title: string; impact: string; fix: string; theme: Theme;
  severity: Rule["severity"]; waivable: boolean; line: number; text: string; waived?: Waiver;
}
export type Verdict = "Block" | "Changes needed" | "Approve";

export const MAX_WAIVER_DAYS = 30;

export function findings(change: Pick<Change, "path" | "code">): Finding[] {
  const lines = change.code.split("\n");
  const kind = kindOf(change.path);
  const out: Finding[] = [];
  for (const r of RULES.filter((x) => x.kind === kind)) {
    let hits: number[] = [];
    if (r.line) hits = lines.flatMap((l, i) => (r.line!.test(l) ? [i] : []));
    else if (!lines.some((l) => r.needs!.test(l))) {
      const i = lines.findIndex((l) => r.when!.test(l));
      if (i >= 0) hits = [i];
    }
    if (!hits.length) continue;
    const i = hits[0];
    out.push({ ruleId: r.id, title: r.title, impact: r.impact, fix: r.fix, theme: r.theme,
      severity: r.severity, waivable: r.waivable, line: i + 1, text: lines[i].trim() });
  }
  return out.sort((a, b) => a.line - b.line);
}

export function checkWaiver(w: Waiver): string | null {
  const rule = RULES.find((r) => r.id === w.ruleId);
  if (!rule) return "Unknown rule.";
  if (!rule.waivable) return `${rule.id} is a security rule and is never waived. The change has to be fixed.`;
  if (w.reason.trim().length < 30) return "Say why in at least 30 characters: what breaks if we fix it now.";
  if (!w.owner.trim()) return "Name the person who will close this.";
  if (!Number.isInteger(w.days) || w.days < 1 || w.days > MAX_WAIVER_DAYS)
    return `A waiver expires: choose 1 to ${MAX_WAIVER_DAYS} days.`;
  return null;
}

export function review(change: Change, waivers: Waiver[] = []) {
  const list = findings(change).map((f) => {
    const w = waivers.find((x) => x.ruleId === f.ruleId && x.changeId === change.id && !checkWaiver(x));
    return w ? { ...f, waived: w } : f;
  });
  const open = list.filter((f) => !f.waived);
  const verdict: Verdict = open.some((f) => f.severity === "blocker") ? "Block" : open.length ? "Changes needed" : "Approve";
  return { change, findings: list, verdict, note: coachingNote(change, list) };
}

const STRETCH: Record<Theme, string> = {
  "network and access": "Own the access review for one service: write its least-privilege role and present it at team review.",
  "safe delivery": "Own the release path for one service, including a rollback drill you run for the team.",
  "data safety": "Write the team's expand-and-contract migration guide and pair on the next schema change.",
  reliability: "Set the SLO and alerts for one service and lead its next game day.",
};

export function themes(author: string): [Theme, number][] {
  const count = new Map<Theme, number>();
  for (const c of CHANGES.filter((x) => x.author === author))
    for (const f of findings(c)) count.set(f.theme, (count.get(f.theme) ?? 0) + 1);
  return [...count].sort((a, b) => b[1] - a[1]);
}

export function coachingNote(change: Change, list: Finding[]): string {
  const open = list.filter((f) => !f.waived);
  const who = change.author;
  const parts = [`${who}, on ${change.id} (${change.title}):`];
  if (!open.length) parts.push("This meets the standard. Please keep the same shape on the next one.");
  for (const f of open)
    parts.push(`Line ${f.line} \`${f.text}\`\nWhat it causes: ${f.impact}\nChange to make: ${f.fix}`);
  const top = themes(who)[0];
  const person = ENGINEERS[who];
  if (top && person)
    parts.push(`Stretch opportunity (${person.goal.toLowerCase()}): ${top[0]} comes up most in your recent changes (findings: ${top[1]}). ${STRETCH[top[0]]}`);
  return parts.join("\n\n");
}

const VAGUE = /\b(sloppy|careless|obviously|just do better|be more careful|bad code|you always|you never)\b/i;

export function checkNote(note: string, list: Finding[]): string[] {
  const problems: string[] = [];
  const vague = note.match(VAGUE);
  if (vague) problems.push(`"${vague[0]}" judges the person. Say what the line does instead.`);
  for (const f of list.filter((x) => !x.waived))
    if (!new RegExp(`\\bline ${f.line}\\b`, "i").test(note)) problems.push(`Open finding on line ${f.line} (${f.ruleId}) is not mentioned.`);
  if (note.trim().length < 60) problems.push("Too short to act on.");
  return problems;
}
