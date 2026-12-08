import { LABELS, TEAMS } from "./data";
import { extract, redact, similarity } from "./extract";
import { Ask } from "./llm";
import { Tracker } from "./store";
import { Field, Intake, Label, Priority, TeamCode } from "./types";

const TEAM_SYSTEM = "You route software issue reports. Teams: PLAT=backend, API, sync, database; WEB=browser app and UI; MOB=iOS and Android apps; AI=agents and AI features. Answer with the team code only.";
const PRIORITY_SYSTEM = "You rate the urgency of a software issue report. 1=urgent, 2=high, 3=medium, 4=low. Answer with one digit only.";
const TITLE_SYSTEM = "Write a short issue title of at most 8 words for this report. Answer with the title only.";
export const DUPLICATE_THRESHOLD = 0.5;

export function parseTeam(raw: string): TeamCode | null {
  const m = raw.toUpperCase().match(/\b(PLAT|WEB|MOB|AI)\b/);
  return m ? (m[1] as TeamCode) : null;
}
export function parsePriority(raw: string): Priority | null {
  const m = raw.trim().match(/^[^0-9]{0,3}([1-4])\b/);
  return m ? (Number(m[1]) as Priority) : null;
}
export function parseTitle(raw: string): string | null {
  const t = raw.split("\n")[0].replace(/^["'\s]+|["'.\s]+$/g, "");
  return t.length >= 3 && t.length <= 70 && t.split(/\s+/).length <= 12 ? t : null;
}

export async function intake(text: string, tracker: Tracker, ask: Ask | undefined): Promise<Intake> {
  const red = redact(text.slice(0, 600));
  const rules = extract(red.text);
  const out: Intake = {
    redactedText: red.text, redactions: red.redactions, instructionLike: red.instructionLike,
    title: { value: rules.title, source: "rules" }, team: { value: rules.team, source: "rules" }, priority: { value: rules.priority, source: "rules" },
    labels: rules.labels, assignee: null, duplicates: [], modelCalls: 0, tierLabel: "", note: ask ? "" : "No model configured: fields the rules cannot fill stay open for a person.",
  };
  if (ask) {
    const prompt = red.text.slice(0, 400);
    const use = async <T>(field: Field<T>, system: string, tokens: number, parse: (s: string) => T | null, what: string) => {
      try {
        const a = await ask(system, prompt, tokens);
        out.modelCalls++;
        out.tierLabel = a.label || a.tier;
        const v = parse(a.text);
        if (v === null) { field.note = `model said "${a.text.slice(0, 30)}": not a valid ${what}, rejected`; return; }
        field.value = v; field.source = "model"; field.note = `model proposal (${out.tierLabel})`;
      } catch (e) {
        out.note = e instanceof Error ? e.message : String(e);
      }
    };
    if (out.team.value === null) await use(out.team, TEAM_SYSTEM, 6, parseTeam, "team code");
    if (out.priority.value === null) await use(out.priority, PRIORITY_SYSTEM, 4, parsePriority, "priority");
    await use(out.title, TITLE_SYSTEM, 24, parseTitle, "title");
  }
  if (out.team.value) out.assignee = tracker.leadOf(out.team.value);
  if (out.priority.value === null) out.priority = { value: 0, source: "default", note: "no cue found: left as No priority for triage" };
  if (out.team.value === null && !out.team.note) out.team.note = "no team cue found: stays in triage";
  out.duplicates = [...tracker.issues.values()]
    .map((i) => ({ id: i.id, title: i.title, score: similarity(red.text, `${i.title} ${i.text}`) }))
    .filter((d) => d.score >= DUPLICATE_THRESHOLD).sort((a, b) => b.score - a.score).slice(0, 3);
  return out;
}

export function validateDraft(d: Record<string, unknown>): { ok: true; value: { title: string; text: string; team: TeamCode; priority: Priority; labels: Label[]; assignee: string | null } } | { ok: false; error: string } {
  const team = TEAMS.find((t) => t.code === d.team);
  if (!team) return { ok: false, error: `unknown team "${String(d.team)}"` };
  if (typeof d.title !== "string" || d.title.trim().length < 3 || d.title.length > 100) return { ok: false, error: "title must be 3 to 100 characters" };
  if (![0, 1, 2, 3, 4].includes(d.priority as number)) return { ok: false, error: "priority must be 0 to 4" };
  const labels = Array.isArray(d.labels) ? d.labels : [];
  if (!labels.every((l) => LABELS.includes(l as Label))) return { ok: false, error: "unknown label" };
  return { ok: true, value: { title: d.title.trim(), text: String(d.text ?? "").slice(0, 600), team: team.code, priority: d.priority as Priority, labels: labels as Label[], assignee: team.lead } };
}
