import { makeDrivers } from "./data";
import { metrics, simulate } from "./sim";
import { Ask, Job, Metrics } from "./types";

export interface Report {
  equipment: string; before: Metrics; after: Metrics; target: number; met: boolean;
  shipped: string; learned: string; next: string; numbers: string[]; duplicatesDropped: number;
}

const f = (n: number) => String(Math.round(n * 10) / 10);

export function buildReport(equipment: string, before: Metrics, after: Metrics, target: number, duplicatesDropped: number, fleet: number): Report {
  const met = after.p90 <= target;
  const cut = before.p90 > 0 ? Math.round(((before.p90 - after.p90) / before.p90) * 100) : 0;
  const shipped = `Auto-assign on job creation replaced the ${f(12)}-minute manual sweep for ${equipment} jobs: p90 time to assign went from ${f(before.p90)} to ${f(after.p90)} minutes (${cut} percent lower).`;
  const learned = met
    ? `The target of ${f(target)} minutes at p90 is met; deadhead moved from ${f(before.deadheadMi)} to ${f(after.deadheadMi)} miles.`
    : `The target of ${f(target)} minutes at p90 is not met: the remaining wait is queueing: ${after.n} ${equipment} jobs share ${fleet} ${equipment} drivers, and assignment logic cannot add drivers.`;
  const next = met ? "Watch it for a week, then retire the manual sweep." : "Ask ops about on-call overflow drivers or an equipment-substitution rule, then re-run this comparison.";
  const numbers = [before.p90, after.p90, cut, target, before.deadheadMi, after.deadheadMi, fleet, after.n, 12].map(f);
  return { equipment, before, after, target, met, shipped, learned, next, numbers, duplicatesDropped };
}

export function shipReport(equipment: Job["equipment"], target: number) {
  const before = simulate("manual-sweep"), after = simulate("auto-nearest");
  const fleet = makeDrivers().filter((d) => d.equipment === equipment).length;
  const report = buildReport(equipment, metrics(before, equipment), metrics(after, equipment), target, after.bus.duplicates, fleet);
  return { report, events: after.bus.log.slice(0, 10).map((m) => `${m.subject} ${m.id} ${JSON.stringify(m.data)}`) };
}

export function unknownNumbers(text: string, allowed: string[]): string[] {
  const ok = new Set(allowed);
  return (text.match(/(?<![A-Za-z\d.])\d+(?:\.\d+)?/g) ?? []).filter((n) => !ok.has(n));
}

const SYSTEM = "You write the weekly shipping note for an engineering team. Two plain sentences: what shipped and what it told us. Use only the numbers provided. Do not invent any other number.";

export async function narrate(r: Report, ai?: Ask): Promise<{ text: string; source: "model" | "code"; tier?: string; label?: string; rejected?: string[]; note?: string }> {
  const code = `${r.shipped} ${r.learned}`;
  if (!ai) return { text: code, source: "code" };
  try {
    const facts = `Shipped: ${r.shipped}\nLearned: ${r.learned}`;
    const out = await ai(SYSTEM, facts, 110);
    const text = out.text.replace(/\s+/g, " ").trim();
    const bad = unknownNumbers(text, r.numbers);
    if (!text || bad.length) return { text: code, source: "code", tier: out.tier, label: out.label, rejected: bad.length ? bad : ["empty"] };
    return { text, source: "model", tier: out.tier, label: out.label };
  } catch (e) {
    return { text: code, source: "code", note: e instanceof Error ? e.message : String(e) };
  }
}
