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

export const PROVE = "A cleared tunnel is down until it has renegotiated. Clear one peer, see it return, then clear the next.";

export function fixLabel(n: number): string {
  return n > 1 ? `Apply all ${n} fixes` : "Apply the fix";
}

/** What a number field takes when the reader leaves it. */
export function within(text: string, min: number, max: number, old: number): number {
  return text.trim() && Number.isFinite(Number(text)) ? Math.min(max, Math.max(min, Number(text))) : old;
}

/** The server's first complaint about a field, in the reader's words. */
export function refusal(sent: unknown, detail: { loc: (string | number)[]; msg: string }[]): string {
  const { loc, msg } = detail[0];
  const path = loc.slice(1).filter((x) => x !== "package");
  const p = ((sent as { package?: unknown })?.package ?? sent) as { devices?: { name: string }[]; changes?: { id: string }[] };
  const n = Number(path[1]);
  const who = path[0] === "devices" && path.length > 1 ? p.devices?.[n]?.name || `Gateway ${n + 1}`
    : path[0] === "changes" && path.length > 1 ? `Change ${p.changes?.[n]?.id || n + 1}` : null;
  const field = path.slice(who ? 2 : 0).join(" ").replace(/_/g, " ");
  const most = /at most (\d+) (character|item)/.exec(msg);
  const text = /at least 1 (character|item)/.test(msg) ? "must not be empty" : most ? `too long, at most ${most[1]} ${most[2]}s` : msg;
  return `${[who, field].filter(Boolean).join(", ")}: ${text}.`;
}

export function runbook(a: Analysis): string {
  const out = ["CUTOVER RUNBOOK", `${a.verdict.call}. ${a.verdict.text}`, ""];
  a.plan.steps.forEach((s, i) => {
    if (i === a.plan.fits) out.push(`===== WINDOW CLOSES ${a.window_end}. STOP HERE. The rest waits for the next window. =====`, "");
    out.push(`STEP ${i + 1}  ${s.clock}  ${s.id}  ${stepName(s)}`, "  1. Paste:", ...s.paste.map((c) => `    ${c}`),
      `  2. Prove it. ${PROVE}`, ...s.prove.map((c) => `    ${c}`));
    if (s.expect.length) out.push("  Expect:", ...s.expect.map((e) => `    ${e}`));
    out.push("  3. Keep it only if the output matches:", ...s.keep.map((c) => `    ${c}`));
    out.push(`  If it fails: ${s.back}`, "");
  });
  if (a.plan.held.length) out.push("WITHHELD", ...a.plan.held.map((h) => `  ${h.id} ${h.device}: ${h.why}`));
  return out.join("\n") + "\n";
}
