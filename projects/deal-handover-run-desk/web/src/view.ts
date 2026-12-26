import type { Case, Claim, View } from "./types";

/** Cuts a paper into plain and quoted parts, so that each fact can be seen where it was found. */
export function marked(text: string, claims: Claim[]): { text: string; fields: string[] }[] {
  const at: { from: number; to: number; field: string }[] = [];
  for (const c of claims) {
    const pattern = c.quote.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
    const m = pattern ? new RegExp(pattern, "i").exec(text) : null;
    if (m) at.push({ from: m.index, to: m.index + m[0].length, field: c.field });
  }
  const cuts = [...new Set([0, text.length, ...at.flatMap((a) => [a.from, a.to])])].sort((a, b) => a - b);
  return cuts.slice(1).map((to, i) => ({
    text: text.slice(cuts[i], to), fields: [...new Set(at.filter((a) => a.from <= cuts[i] && a.to >= to).map((a) => a.field))],
  }));
}

export function headline(v: View): string {
  const n = v.questions.length;
  return {
    read: "Reading the papers",
    decide: `${v.changed ? "Stopped: a colleague changed the deal. " : ""}${n} ${n === 1 ? "decision" : "decisions"} before the agent may write`,
    approve: "Ready for approval: four writes", run: "Approved. Nothing is written yet", check: "Stopped halfway: one write is uncertain",
    done: "Handover done: each system was written once",
  }[v.stage];
}

const NAMES: Record<string, [string, string]> = {
  projects: ["onboarding project", "onboarding projects"], subscriptions: ["subscription", "subscriptions"], drafts: ["draft", "drafts"],
};
const count = (kind: string, n: number) => `${n} ${NAMES[kind]?.[n === 1 ? 0 : 1] ?? kind}`;

/** What a script that sends again after silence would have left, next to what this run left. */
export function compare(v: View): string {
  if (v.changed) return "A colleague had changed the deal, so the agent stopped before the first write and asked a person.";
  return Object.entries(v.plain).map(([k, n]) => n > (v.left[k] ?? 0)
    ? `A script that just sends again would have left ${count(k, n)}. This run left ${count(k, v.left[k])}.`
    : `The write had not arrived, so it was sent again. This run left ${count(k, v.left[k])}.`).join(" ");
}

export const show = (x: unknown): string => (Array.isArray(x) ? (x.length ? x.join("; ") : "none") : x === null || x === undefined ? "empty"
  : typeof x === "number" ? x.toLocaleString("en-US") : String(x));

export const words = (key: string) => key.replaceAll("_", " ");

export function reopen(text: string | null): Case | null {
  try {
    const c = JSON.parse(text ?? "");
    return c && typeof c.id === "string" && Array.isArray(c.docs) && Array.isArray(c.claims) ? (c as Case) : null;
  } catch {
    return null;
  }
}
