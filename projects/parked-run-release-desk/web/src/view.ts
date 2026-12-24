import type { Files, Finding, Fix, Report, Run, Status } from "./types";

const DAY = 86_400_000;

export const STATUS: Record<Status, string> = {
  fails: "Fails",
  safe: "Safe",
  ends: "Ends before",
  unknown: "Check by hand",
  already: "Already broken",
  restarted: "Start again",
};

export function statusText(run: Run): string {
  return run.status === "fails" && !run.certain ? "Can fail" : STATUS[run.status];
}

/** The stretch of time the chart shows, with room for the window line. */
export function span(runs: Run[], window: string): { from: number; to: number } {
  const at = Date.parse(window);
  const starts = runs.map((r) => Date.parse(r.started));
  const ends = runs.map((r) => (r.ends ? Date.parse(r.ends) : at));
  const from = Math.min(at, ...starts);
  // A run without a limit is drawn to the edge, so a far limit must not squeeze the rest.
  const to = Math.min(Math.max(at + DAY, ...ends), at + 30 * DAY);
  return { from, to };
}

export function place(time: number, view: { from: number; to: number }): number {
  const share = ((time - view.from) / (view.to - view.from)) * 100;
  return Math.min(100, Math.max(0, share));
}

export function ticks(view: { from: number; to: number }): number[] {
  const days = (view.to - view.from) / DAY;
  const step = Math.max(1, Math.ceil(days / 6)) * DAY;
  const found = [];
  for (let at = Math.ceil(view.from / DAY) * DAY; at < view.from + (view.to - view.from) * 0.92; at += step) found.push(at);
  return found;
}

export function when(time: string | number): string {
  return new Date(time).toLocaleString("en-GB", {
    weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC",
  });
}

export function dayOnly(time: number): string {
  return new Date(time).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

function many(count: number): string {
  return `${count} open run${count === 1 ? "" : "s"}`;
}

/** What went wrong, in one sentence a release lead would say. */
export function title(finding: Finding): string {
  const name = finding.target.split(":")[0];
  const called = finding.target.split(":").slice(1).join(":");
  const count = finding.runs.length;
  const who = count ? many(count) : `new ${finding.newRuns.join(", ")} runs`;
  switch (finding.kind) {
    case "gone":
      return `The plan removes ${finding.target}, and ${who} still ${count === 1 ? "needs" : "need"} it`;
    case "payload":
      return `The new ${name} refuses what ${who} will send it`;
    case "shape":
      return `${who[0].toUpperCase()}${who.slice(1)} will not find what ${count === 1 ? "it reads" : "they read"} at ${finding.state}`;
    case "denied":
      return `Role ${name} does not let ${who} call ${called}`;
    default:
      return `The plan replaces ${name} and stops ${who}`;
  }
}

/** The window to ask for: the one on the page, or none (the export time) when the runs were exported after it. */
export function windowFor(runs: string, window: string): string | null {
  try {
    const exported = Date.parse((JSON.parse(runs) as { exportedAt: string }).exportedAt);
    return exported > Date.parse(window) ? null : window;
  } catch {
    return window;
  }
}

/** Picking a way out again takes it back. */
export function toggle(fixes: Fix[], finding: string, option: string): Fix[] {
  const at = fixes.findIndex((f) => f.finding === finding);
  if (at < 0) return [...fixes, { finding, option }];
  if (fixes[at].option === option) return fixes.filter((f) => f.finding !== finding);
  return fixes.map((f) => (f.finding === finding ? { finding, option } : f));
}

export function missingFields(needs: unknown, sent: unknown): string[] {
  const required = (needs as { required?: unknown } | null)?.required;
  if (!Array.isArray(required) || typeof sent !== "object" || sent === null) return [];
  return required.filter((name): name is string => typeof name === "string" && !(name in sent));
}

export function readFiles(files: Files): { plan: unknown; contracts: unknown; runs: unknown } {
  const read = (part: keyof Files): unknown => {
    let found: unknown;
    try {
      found = JSON.parse(files[part]);
    } catch (error) {
      throw new Error(`${part}: this is not valid JSON (${(error as Error).message})`);
    }
    if (typeof found !== "object" || found === null || Array.isArray(found)) {
      throw new Error(`${part}: expected a JSON object`);
    }
    return found;
  };
  return { plan: read("plan"), contracts: read("contracts"), runs: read("runs") };
}

export function runbookText(report: Report): string {
  const steps = report.runbook.map((step, i) => `${i + 1}. ${step}`).join("\n");
  const edits = report.edits.map((e) => `## ${e.title}\n\n\`\`\`hcl\n${e.code}\n\`\`\``).join("\n\n");
  return `# Release runbook\n\n${report.headline}\n${report.because}\n\n${steps}\n\n${edits}\n`;
}
