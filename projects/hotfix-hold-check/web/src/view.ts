import type { FixState, Plan, Settings, Verdict } from "./api";

export const HORIZON = 24 * 3600;
export const DEFAULTS: Settings = {
  start: "2026-11-12T03:12:00Z",
  reviewMinutes: 12,
  gainMinutes: 10,
  nextMergeMinutes: 358,
  nextReleaseMinutes: 560,
  selfHealSeconds: 5,
  gitPollSeconds: 180,
  allowHold: true,
};

/** Share of the strip, 0 to 100. Logarithmic, because one plan fails after 5 seconds and another after 6 hours. */
export function position(seconds: number): number {
  const t = Math.min(Math.max(seconds, 0), HORIZON);
  return (100 * Math.log1p(t / 4)) / Math.log1p(HORIZON / 4);
}

export const TICKS: [number, string][] = [
  [0, "now"], [10, "10 s"], [60, "1 min"], [600, "10 min"], [3600, "1 h"], [21600, "6 h"], [HORIZON, "24 h"],
];

export function span(seconds: number): string {
  if (seconds < 60) return `${seconds} s`;
  if (seconds < 3600) {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return s && m < 10 ? `${m} min ${s} s` : `${m} min`;
  }
  const minutes = Math.round(seconds / 60);
  return minutes % 60 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${minutes / 60} h`;
}

export function clock(start: string, seconds: number): string {
  return new Date(new Date(start).getTime() + seconds * 1000).toISOString().slice(11, 19);
}

export const VERDICT: Record<Verdict, { label: string; tone: "good" | "warn" | "bad" }> = {
  holds: { label: "Holds", tone: "good" },
  undone: { label: "Undone", tone: "bad" },
  never: { label: "Never takes effect", tone: "bad" },
  unrecorded: { label: "Stays, but Git does not know", tone: "warn" },
  "left-open": { label: "Leaves auto-sync off", tone: "warn" },
  refused: { label: "A command is refused", tone: "bad" },
};

export const STATE: Record<FixState, string> = {
  in: "Fix in place",
  out: "Fix not in place",
  unread: "Set, but the pods have not read it",
  latent: "Undone, lost at the next pod restart",
};

export function headline(plan: Plan): string {
  if (plan.verdict === "undone" && plan.undone) {
    return plan.undone.at < 60 ? `This fix lasts ${span(plan.undone.at - (plan.reliefAt ?? 0))}`
      : `This fix lasts until ${span(plan.undone.at)} from now`;
  }
  return {
    holds: "Nothing undoes this",
    undone: "This fix is undone",
    never: "This fix never reaches the pods",
    unrecorded: "This fix stays, and Git never learns of it",
    "left-open": "This fix stays, with auto-sync left off",
    refused: "A command is refused",
  }[plan.verdict];
}

export function explain(plan: Plan, start: string): string {
  if (plan.verdict === "undone" && plan.undone) {
    const { at, by, text, latent } = plan.undone;
    const tail = latent ? " Running pods keep the new value, so all looks well until one restarts." : "";
    const who = by === "autoscaler" ? "the autoscaler" : by === "you" ? "your own command" : `Argo CD (app ${by})`;
    return `At ${clock(start, at)}, ${who} puts the old value back. ${text[0].toUpperCase()}${text.slice(1)}.${tail}`;
  }
  if (plan.verdict === "never") return "The value changes in the cluster, but the pods read it only when they start.";
  if (plan.verdict === "unrecorded") return "The cluster and its declared state now differ, and no controller will correct either.";
  if (plan.verdict === "refused") return plan.failed.map((f) => f.reason).join(". ") + ".";
  return "The command changes no field that Argo CD or the autoscaler would set back.";
}

export function stripLabel(plan: Plan): string {
  return plan.tracks.fix.map((s) => `${STATE[s.state as FixState]} from ${span(s.from)} to ${span(s.to)}`).join(", ");
}
