import type { Report, State, Verdict, Work } from "./types";

export const LABEL: Record<State, string> = {
  broken: "Can be broken", holds: "Holds", idle: "Holds, but never runs", unknown: "Not certain", "cannot run": "Cannot be checked",
};

export const label = (v: Verdict) =>
  v.kind === "goal" && v.state === "broken" ? "Customer is stuck" : v.kind === "goal" && v.state === "holds" ? "Works" : LABEL[v.state];

export function headline(r: Report): string {
  if (!r.checks.length) return "No rules to check yet";
  if (r.ready) return `Ready: all ${r.checks.length} checks hold`;
  const bad = r.checks.filter((c) => c.state !== "holds").length;
  return `Not ready: ${bad} of ${r.checks.length} checks ${bad === 1 ? "does" : "do"} not pass`;
}

/** What changed between two reports, in the order of the list. */
export function changes(before: Report, after: Report): string[] {
  const old = new Map(before.checks.map((c) => [c.id, c]));
  return after.checks.flatMap((c) => {
    const was = old.get(c.id);
    if (!was) return [`${c.text}: ${label(c).toLowerCase()}.`];
    return label(was) === label(c) ? [] : [`${c.text}: was "${label(was).toLowerCase()}", now "${label(c).toLowerCase()}".`];
  });
}

export const dollars = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;

export function nextId(taken: string[], letter: string): string {
  let n = 1;
  while (taken.includes(`${letter}${n}`)) n += 1;
  return `${letter}${n}`;
}

export function reopen(text: string | null): Work | null {
  try {
    const w = JSON.parse(text ?? "");
    return w && typeof w.script === "string" && Array.isArray(w.checks) && typeof w.costs === "object" ? (w as Work) : null;
  } catch {
    return null;
  }
}
