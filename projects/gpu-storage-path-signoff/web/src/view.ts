import type { Gpu, Layer, Report } from "./api";

export const LAYER_ORDER: Layer[] = ["storage", "wire", "nic_slot", "path", "gpu_slot"];

/** "holds" is what stops this GPU now. "low" is also too slow for the promise, but hidden behind it. */
export function cellState(g: Gpu, layer: Layer, needed: number, measuredEnough = false): "holds" | "limit" | "low" | "ok" {
  const share = g.shares[layer];
  if (share === undefined) return "ok";
  const short = share < needed && !measuredEnough;
  if (g.held_by === layer) return short ? "holds" : "limit";
  return short ? "low" : "ok";
}

export type Section = { head: string; start: number; lines: string[] };

export function sections(capture: string): Section[] {
  const out: Section[] = [];
  capture.split("\n").forEach((line, i) => {
    if (line.startsWith("##>")) out.push({ head: line.slice(3).trim(), start: i + 2, lines: [] });
    else out.at(-1)?.lines.push(line);
  });
  return out;
}

export function sectionOf(all: Section[], line: number): number {
  let at = 0;
  all.forEach((s, i) => { if (s.start <= line) at = i; });
  return at;
}

/** At most `size` lines of a section, with the wanted line near the middle. */
export function windowOf(s: Section, line: number | null, size = 400) {
  const want = line === null ? 0 : line - s.start;
  const from = Math.max(0, Math.min(want - size / 2, s.lines.length - size));
  return { from, lines: s.lines.slice(from, from + size) };
}

export function parsePromise(text: string): number | null {
  const n = Number(text.replace(",", ".").trim());
  return text.trim() !== "" && Number.isFinite(n) && n > 0 && n <= 1000 ? n : null;
}

/** The field belongs to whoever types in it; otherwise it shows the promise the answer was worked out for. */
export const promiseField = (text: string, answered: number, typing: boolean) => (typing ? text : String(answered));

export const show = (n: number | null | undefined) => (n === null || n === undefined ? "none" : n.toFixed(1));

export function nextStep(r: Report, run: string): string {
  if (r.assumed.length) return "The ceilings show the ticked fixes as done. A new capture has to prove them.";
  if (r.signable) return "Press Sign the design." +
    (run === "run3" && r.promise < 23 ? " Or raise the promise to 23 and see which small fault starts to matter." : "");
  if (!r.reachable) return `Lower the promise to ${r.best_promise}, or change the design in step 4.`;
  if (run === "run1") return "Tick the fixes in step 1 one by one and watch the next slow layer appear. Then open Run 2.";
  if (run === "run2" && r.changes.some((c) => c.status === "lost at reboot"))
    return "One fix was made and is gone again. See step 2, then open Run 3.";
  if (!r.plan.length) return "Read the checks in step 2. They say what is missing.";
  return "Start with the first fix in step 1, or read the checks in step 2.";
}
