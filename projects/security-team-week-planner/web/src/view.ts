import type { Answer, GiveKind, Item, Kind, Plan, Setup, Skill } from "./types";

export const SKILLS: Record<Skill, string> = {
  appsec: "AppSec", cloud: "Cloud", infra: "Infrastructure", payments: "Payments", ai: "AI",
};
export const KINDS: Record<Kind, string> = { review: "Design reviews", finding: "Findings", project: "Projects" };
export const DATA = { card: "Card data", identity: "Traveler identity", customer: "Customer data", none: "None" };
export const WAYS: Record<GiveKind, string> = {
  pause: "pause the project", late_answer: "answer later, before launch", light: "light review",
  vendor: "vendor days", move_launch: "move the launch", extend_fix: "later fix date",
};

export function day(iso: string | null | undefined, year = false): string {
  if (!iso) return "";
  const d = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return iso;
  const part = (o: Intl.DateTimeFormatOptions) => d.toLocaleDateString("en-GB", { timeZone: "UTC", ...o });
  return `${part({ weekday: "short" })} ${d.getUTCDate()} ${part({ month: "short" })}${year ? ` ${d.getUTCFullYear()}` : ""}`;
}

export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** What waits for the manager, for the button on the first screen. */
export function waiting(p: Plan): string {
  const asks = p.gives.filter((g) => !g.agreed).length, up = missed(p);
  return [asks && plural(asks, "request"), up && plural(up, "escalation")].filter(Boolean).join(" and ");
}

export const missed = (p: Plan) => p.breaches.length + p.already_late.length;

export interface Change { added: string[]; dropped: string[]; before: number; after: number }

/** What a new answer or edit did to the plan, in the plan's own sentences. */
export function compare(before: Plan, after: Plan): Change {
  const lines = (p: Plan) => new Map([
    ...p.gives.map((g) => [`${g.item} ${g.give} ${g.weeks}`, g.what] as const),
    ...p.breaches.map((b) => [`${b.item} missed`, b.what] as const),
    ...p.already_late.map((b) => [`${b.item} late`, b.what] as const),
  ]);
  const a = lines(before), b = lines(after);
  return {
    added: [...b].filter(([k]) => !a.has(k)).map(([, v]) => v),
    dropped: [...a].filter(([k]) => !b.has(k)).map(([, v]) => v),
    before: missed(before), after: missed(after),
  };
}

export function groupBy<T>(rows: T[], key: (row: T) => string): [string, T[]][] {
  const out = new Map<string, T[]>();
  for (const row of rows) out.set(key(row), [...(out.get(key(row)) ?? []), row]);
  return [...out];
}

/** One person's week: each item once, with the days booked on it. */
export function cell(plan: Plan, person: string, monday: string): { item: string; days: number }[] {
  const from = Date.parse(monday), to = from + 7 * 86_400_000;
  const sums = new Map<string, number>();
  for (const d of [...plan.days].sort((a, b) => a.date.localeCompare(b.date))) {
    const t = Date.parse(d.date);
    if (d.person === person && t >= from && t < to) sums.set(d.item, (sums.get(d.item) ?? 0) + d.days);
  }
  return [...sums].map(([item, days]) => ({ item, days: Math.round(days * 10) / 10 }));
}

/** A second answer on the same way out of the same item replaces the first. */
export function withAnswer(answers: Answer[], next: Answer): Answer[] {
  return [...answers.filter((a) => !(a.item === next.item && a.give === next.give)), next];
}

export function freshId(items: Item[], kind: Kind): string {
  const letter = { review: "R", finding: "F", project: "P" }[kind];
  const used = new Set(items.map((i) => i.id));
  let n = 1;
  while (used.has(`${letter}${n}`)) n++;
  return `${letter}${n}`;
}

export function addItems(setup: Setup, rows: Item[], replace: boolean): Setup {
  const items = replace ? [] : [...setup.items];
  for (const row of rows) items.push({ ...row, id: freshId(items, row.kind) });
  return { ...setup, items };
}

const KEY = "security-team-week-planner";

export function restore(text: string | null): { setup: Setup; answers: Answer[] } | null {
  try {
    const saved = JSON.parse(text ?? "null");
    const s = saved?.setup;
    if (!Array.isArray(s?.items) || !Array.isArray(s?.people) || !Array.isArray(s?.holidays)
      || typeof s?.policy !== "object" || !Array.isArray(saved.answers)) return null;
    return saved;
  } catch {
    return null;
  }
}

export const load = () => {
  try { return restore(localStorage.getItem(KEY)); } catch { return null; }
};
export const save = (setup: Setup, answers: Answer[]) => {
  try { localStorage.setItem(KEY, JSON.stringify({ setup, answers })); } catch { /* private mode: the tab still works */ }
};
