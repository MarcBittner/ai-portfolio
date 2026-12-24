import type { Files, Row, Wave } from "./types";

export const SAY: Record<Wave["verdict"], string> = { GO: "Go", HOLD: "Hold", DECIDE: "Your decision", WAITS: "Waits" };

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;

export function headline(w: Wave): string {
  if (w.stops.length) return `Wave ${w.number} would stop ${plural(w.stops.length, "service")}. Do not cut over.`;
  if (w.verdict === "HOLD") return `Wave ${w.number} is not ready.`;
  if (w.verdict === "DECIDE") return `Wave ${w.number} stops no listed service. ${plural(w.strays.length, "connection")} still ${w.strays.length === 1 ? "needs" : "need"} your decision.`;
  if (w.verdict === "WAITS") return `Wave ${w.number} is ready, but an earlier wave is not.`;
  return `Wave ${w.number} can go. No listed service stops.`;
}

/** What the button did to the draft: a rule that stood too low is moved, not written again. */
export function writtenTitle(added: { moved: boolean }[], wave: number): string {
  const moved = added.filter((a) => a.moved).length;
  const done = [added.length - moved ? `${plural(added.length - moved, "rule")} written` : "", moved ? `${plural(moved, "rule")} moved` : ""].filter(Boolean);
  return done.length ? `${done.join(" and ")} in the draft for wave ${wave}` : `No rule to write for wave ${wave}`;
}

/** Said above a script that nobody should run yet. */
export function scriptWarning(w: Wave): string {
  if (w.stops.length) return `Do not run this yet: wave ${w.number} would stop ${plural(w.stops.length, "service")}.`;
  if (w.verdict === "GO") return "";
  return `Do not run this yet: ${w.reasons.join("; ")}.`;
}

export function day(iso: string): string {
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" });
}

/** The wave to look at first: the earliest one that cannot go. */
export function firstOpen(waves: Wave[]): number {
  return (waves.find((w) => w.verdict !== "GO") ?? waves[0])?.number ?? 1;
}

/** Where the path ends for this row, as a person would say it. */
export function stoppedAt(r: Row): string {
  const t = r.traces[0];
  const last = t?.hops[t.hops.length - 1];
  return last ? `${last.device}, ${last.where || "no rule set"}` : "no route";
}

export function changed(running: Files, files: Files): string[] {
  return [...new Set([...Object.keys(files), ...Object.keys(running)])].filter((n) => running[n] !== files[n]);
}

export function asText(lines: string[]): string {
  return lines.join("\n") + "\n";
}
