import type { Desk, Result, Rule, RuleResult, Start } from "./types";

export const money = (n: number) => `${Math.round(n).toLocaleString("en-US")} USDT`;
export const hours = (n: number) => String(Math.round(n * 10) / 10);
/** Rounded down, so the screen never shows a bar as met when it is not. */
export const share = (n: number) => `${Math.floor(n * 1000 + 1e-9) / 10}%`;

export function parseNumber(text: string, min = 0, max = 1e12): number | null {
  if (!/^\s*\d*\.?\d+\s*$|^\s*\d+\.\s*$/.test(text)) return null;
  const n = Number(text);
  return n >= min && n <= max ? n : null;
}

export const freshDesk = (s: Start): Desk =>
  structuredClone({ settings: s.settings, rules: s.rules, csv: null, file: null });

export const patchRule = (desk: Desk, id: string, patch: Partial<Rule>): Desk =>
  ({ ...desk, rules: desk.rules.map((r) => (r.id === id ? { ...r, ...patch } : r)) });

export function adviceLabel(r: RuleResult, levels: Record<string, string>): string {
  const level = r.advice.level ? levels[r.advice.level] : "";
  switch (r.advice.action) {
    case "release": return `Release: ${level}`;
    case "lower": return `Lower to: ${level}`;
    case "keep": return "Keep as it is";
    case "stop": return "Turn off";
    case "fix": return r.best === "shadow" ? "Not proven" : "Tighten first";
    case "wait": return "Wait";
    case "blocked": return "Cannot judge";
  }
}

const list = (names: string[]) => names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;

export const weeks = ([a, b]: [number, number]) => (a === b ? `week ${a}` : `weeks ${a} to ${b}`);

/** The advice in one line, built from the same result as the table. */
export function headline(result: Result, rules: Rule[]): string {
  const named = (...actions: string[]) =>
    result.rules.filter((r) => actions.includes(r.advice.action)).map((r) => rules.find((x) => x.id === r.id)?.name ?? r.id);
  const parts = [
    ["Tighten", result.rules.filter((r) => r.advice.action === "fix" && r.best !== "shadow")
      .map((r) => rules.find((x) => x.id === r.id)?.name ?? r.id)],
    ["Turn off", named("stop")], ["Lower", named("lower")], ["Release", named("release")],
  ].filter(([, names]) => names.length) as [string, string[]][];
  const blocked = result.rules.filter((r) => r.advice.action === "blocked").length;
  if (!parts.length && blocked === result.rules.length) return "No rule can be judged on these accounts.";
  if (!parts.length) return blocked ? "Nothing to change in the rules that can be judged." : "Nothing to change this week.";
  return parts.map(([verb, names]) => `${verb} ${list(names)}.`).join(" ");
}

export function restore(text: string | null, s: Start): Desk {
  try {
    const saved = JSON.parse(text ?? "") as Desk;
    const ids = saved.rules.map((r) => r.id).join();
    if (ids === s.rules.map((r) => r.id).join() && saved.settings.analysts >= 0) return saved;
  } catch { /* nothing usable saved */ }
  return freshDesk(s);
}

export const startLabel = (rule: string) => `Start with ${rule}`;
export const signLabel = (level: string) => `Sign off: ${level}`;
export const turnOffLabel = (rule: string) => `Turn off ${rule}`;
