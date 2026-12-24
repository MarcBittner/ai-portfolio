import type { Analysis, Lane, Package, Segment, Step } from "./types";

/** How far right the clock runs: two hours past the window or the last paste, whichever is later. */
export function horizon(window: number, pastes: { at: number }[]): number {
  return Math.max(window, ...pastes.map((p) => p.at)) + 120;
}

export function clip(segments: Segment[], end: number): Segment[] {
  return segments.filter((s) => s.from < end).map((s) => ({ ...s, to: Math.min(s.to, end) }));
}

/** Outages that begin after the drawn part of the clock. They must be said in words. */
export function later(lanes: Lane[], end: number): { site: string; clock: string; paths: number }[] {
  return lanes.flatMap((l) =>
    l.segments.filter((s, i) => s.from >= end && i > 0 && s.paths < l.segments[i - 1].paths)
      .map((s) => ({ site: l.site, clock: s.clock, paths: s.paths })));
}

/** Lanes for a planned order. Each state holds until the next step. */
export function planLanes(a: Analysis, end: number): Lane[] {
  return a.sites.map(({ site, full }) => {
    const segments: Segment[] = [];
    const push = (from: number, paths: number, clock: string) => {
      const last = segments[segments.length - 1];
      if (last) last.to = from;
      if (!last || last.paths !== paths) segments.push({ from, to: end, paths, leak: false, why: "", clock });
      else last.to = end;
    };
    push(0, full, "");
    for (const s of a.plan.steps) push(s.at, s.paths[site], s.clock);
    return { site, segments: segments.filter((s) => s.to > s.from) };
  });
}

export function tone(paths: number, full: number, leak = false): "up" | "less" | "dark" | "leak" {
  if (leak) return "leak";
  if (paths === 0) return "dark";
  return paths < full ? "less" : "up";
}

export function label(paths: number, leak: boolean): string {
  const text = paths === 0 ? "dark" : paths === 1 ? "1 path" : `${paths} paths`;
  return leak ? `${text}, one layer exposed` : text;
}

export function stepName(s: { device: string; title: string }): string {
  return s.title ? `${s.device}: ${s.title.charAt(0).toLowerCase()}${s.title.slice(1)}` : s.device;
}

/** Marking a step failed: everything before it went in, the step itself was rolled back. */
export function failStep(pkg: Package, steps: Step[], id: string): Package {
  const run = pkg.run ?? { done: [], failed: [] };
  const before = steps.slice(0, steps.findIndex((s) => s.id === id)).map((s) => s.id);
  return { ...pkg, run: { done: [...run.done, ...before], failed: [...run.failed, id] } };
}

export function runbook(a: Analysis): string {
  const out = ["CUTOVER RUNBOOK", `${a.verdict.call}. ${a.verdict.text}`, ""];
  a.plan.steps.forEach((s, i) => {
    if (i === a.plan.fits) out.push(`===== WINDOW CLOSES ${a.window_end}. STOP HERE. The rest waits for the next window. =====`, "");
    out.push(`STEP ${i + 1}  ${s.clock}  ${s.id}  ${stepName(s)}`, ...s.commands.map((c) => `    ${c}`));
    if (s.expect.length) out.push("  Expect:", ...s.expect.map((e) => `    ${e}`));
    out.push(`  If it fails: ${s.back}`, "");
  });
  if (a.plan.held.length) out.push("WITHHELD", ...a.plan.held.map((h) => `  ${h.id} ${h.device}: ${h.why}`));
  return out.join("\n") + "\n";
}
