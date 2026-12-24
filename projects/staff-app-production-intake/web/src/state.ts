import type { Acceptance, Board, Decision, Files, Form, State } from "./types";

export const DECISIONS: Record<Decision, string> = {
  take: "Take this cycle",
  wait: "Wait",
  back: "Back to the builder",
  decline: "Do not build further",
  replace: "Use the approved tool",
  personal: "Keep as a personal tool",
};

export const money = (n: number) => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const many = (n: number, one: string, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;

export function listed(names: string[]): string {
  return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

export function moveDays(day: string, days: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** What the visitor saved earlier, or null when it does not have the shape this version needs. */
export function restore(raw: string | null, start: State): State | null {
  try {
    const saved = JSON.parse(raw ?? "null");
    if (!saved || typeof saved !== "object") return null;
    const same = Object.entries(start).every(([k, v]) => typeof saved[k] === typeof v && Array.isArray(saved[k]) === Array.isArray(v));
    return same ? saved : null;
  } catch {
    return null;
  }
}

export function withAcceptance(s: State, a: Acceptance): State {
  return { ...s, acceptances: [...s.acceptances.filter((x) => x.app !== a.app || x.control !== a.control), a] };
}

export function withoutAcceptance(s: State, app: string, control: string): State {
  return { ...s, acceptances: s.acceptances.filter((x) => x.app !== app || x.control !== control) };
}

export function withForm(s: State, id: string, change: Partial<Form>): State {
  return { ...s, forms: { ...s.forms, [id]: { ...s.forms[id], ...change } } };
}

export function withSource(s: State, id: string, source: { version?: string; files?: Files } | null): State {
  const { [id]: _, ...rest } = s.sources;
  return { ...s, sources: source ? { ...rest, [id]: source } : rest };
}

export function withPin(s: State, id: string): State {
  return { ...s, pins: s.pins.includes(id) ? s.pins.filter((p) => p !== id) : [...s.pins, id] };
}

export function withoutApp(s: State, id: string): State {
  const { [id]: _, ...forms } = s.forms;
  return {
    ...withSource(s, id, null), forms,
    added: s.added.filter((a) => a.form.id !== id),
    pins: s.pins.filter((p) => p !== id),
    acceptances: s.acceptances.filter((a) => a.app !== id),
  };
}

export function newId(s: State): string {
  let n = 1;
  while (s.added.some((a) => a.form.id === `mine-${n}`)) n++;
  return `mine-${n}`;
}

export interface Move { name: string; from: string; to: string }

/** Which decisions a change moved. */
export function moves(before: Board | null, after: Board): Move[] {
  if (!before) return [];
  const old = new Map(before.rows.map((r) => [r.id, r.decision]));
  return after.rows
    .filter((r) => old.has(r.id) && old.get(r.id) !== r.decision)
    .map((r) => ({ name: r.name, from: DECISIONS[old.get(r.id)!], to: DECISIONS[r.decision] }));
}
