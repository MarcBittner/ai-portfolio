import { Ask } from "./types";
import { OUTAGE, PolicyResult, SLO } from "./sim";

export interface Verdict { slo: number; meets: boolean; numbers: string[]; facts: string; code: string }

const pct = (x: number) => (x * 100).toFixed(1);
const hhmm = (m: number) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;

export function verdict(single: PolicyResult, failover: PolicyResult): Verdict {
  const worst = failover.worstWindow;
  const facts =
    `Without failover ${pct(single.reliability)}% of ${single.total} requests were assigned; with retry, failover and a circuit breaker ${pct(failover.reliability)}%. ` +
    `One provider (${OUTAGE.provider}) was down from minute ${OUTAGE.from} to ${OUTAGE.to}. ` +
    `The goal is ${pct(SLO)}%: ${failover.reliability >= SLO ? "met" : "not met"}. ` +
    `${failover.escalated} request${failover.escalated === 1 ? "" : "s"} went to a human. Worst hour with failover: ${pct(worst.reliability)}% (${hhmm(worst.from)} to ${hhmm(worst.to)}).`;
  const numbers = [single.total, pct(single.reliability), pct(failover.reliability), OUTAGE.from, OUTAGE.to, pct(SLO), failover.escalated, pct(worst.reliability), ...hhmm(worst.from).split(":"), ...hhmm(worst.to).split(":")].flatMap((n) => { const t = String(n).replace(/^0+(?=\d)/, ""); return t.endsWith(".0") ? [t, t.slice(0, -2)] : [t]; });
  const code = `${facts}`;
  return { slo: SLO, meets: failover.reliability >= SLO, numbers, facts, code };
}

export function unknownNumbers(text: string, allowed: string[]): string[] {
  const ok = new Set(allowed);
  return (text.match(/(?<![A-Za-z\d.])\d+(?:\.\d+)?/g) ?? []).map((n) => n.replace(/^0+(?=\d)/, "")).filter((n) => !ok.has(n));
}

export const NOTE_SYSTEM = "You write a two-sentence reliability note for the on-call engineer of a phone concierge service for older adults. Use only the numbers given. Do not invent numbers.";

export async function incidentNote(v: Verdict, ai?: Ask) {
  if (!ai) return { text: v.code, source: "code" as const };
  try {
    const out = await ai(NOTE_SYSTEM, v.facts, 60);
    const text = out.text.replace(/\s+/g, " ").trim();
    const bad = unknownNumbers(text, v.numbers);
    const why = !text ? "it was empty" : bad.length ? `it used numbers the code did not compute (${bad.join(", ")})` : !/[.!?]$/.test(text) ? "it was cut off mid-sentence" : "";
    if (why) return { text: v.code, source: "code" as const, tier: out.tier, label: out.label, rejected: why };
    return { text, source: "model" as const, tier: out.tier, label: out.label, facts: v.code };
  } catch (e) {
    return { text: v.code, source: "code" as const, note: e instanceof Error ? e.message : String(e) };
  }
}
