import type { Change, Decision, Kind, Plan, Result } from "./types";

export const dollars = (n: number) => (n < -0.5 ? "-" : "") + "$" + Math.abs(Math.round(n)).toLocaleString("en-US");
export const people = (n: number) => Math.round(n).toLocaleString("en-US");
export const pct = (n: number) => `${n.toFixed(1)}%`;
export const day = (iso: string) =>
  new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
export const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export const SHORT: Record<Kind, string> = {
  ship: "Ship now", keep: "Keep the old response too", patch: "Patch old apps first", wait: "Wait", drop: "Leave out",
};

export function says(d: Pick<Decision, "kind" | "until" | "patched_pct">): string {
  if (d.kind === "wait" && d.until) return `Wait until ${day(d.until)}`;
  if (d.patched_pct !== null && d.kind === "ship") return "Go: switch the server on";
  return SHORT[d.kind];
}

/** What moved between two answers, each with the reason the old choice no longer holds. */
export function moved(before: Result, after: Result): { title: string; from: string; to: string; why: string }[] {
  return after.decisions.flatMap((d) => {
    const old = before.decisions.find((o) => o.id === d.id);
    if (!old || (old.kind === d.kind && old.until === d.until)) return [];
    const why = d.options.find((o) => o.kind === old.kind)?.verdict ?? "";
    return [{ title: d.title, from: says(old), to: says(d), why }];
  });
}

/** Thursday: this patch has a measured reach, and the work already begun on the others stays as planned. */
export function thursday(plan: Plan, result: Result, id: string, reach: number): Plan {
  const started = plan.changes.some((c) => c.patched_pct !== null);
  return {
    ...plan,
    changes: plan.changes.map((c) => {
      if (c.id === id) return { ...c, locked: null, patched_pct: reach };
      if (started) return c;
      return { ...c, locked: result.decisions.find((d) => d.id === c.id)?.kind ?? c.locked };
    }),
  };
}

export const monday = (plan: Plan): Plan => ({
  ...plan, changes: plan.changes.map((c) => ({ ...c, locked: null, patched_pct: null })),
});

export function blankChange(plan: Plan): Change {
  const n = Array.from({ length: 99 }, (_, i) => i + 1).find((i) => !plan.changes.some((c) => c.id === `change-${i}`))!;
  const endpoint = Object.keys(plan.builds[0]?.reads ?? {})[0] ?? "GET /";
  const known = plan.changes.find((c) => c.endpoint === endpoint)?.before ?? {};
  return {
    id: `change-${n}`, title: `New change ${n}`, endpoint, before: known, after: known, value_per_week: 5000,
    loss_per_user_week: 0.5, loses: "a screen", work: { backend: 1 }, keep_old: { backend: 2 }, carry_days: 0.25,
    patch_days: 1, locked: null, patched_pct: null,
  };
}
