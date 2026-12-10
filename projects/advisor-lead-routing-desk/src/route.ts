import type { Advisor, Inquiry } from "./domain";
import type { Reading } from "./extract";

export type Strategy = "least-loaded" | "best-fit";
export type Candidate = { id: string; name: string; score: number | null; why: string };
export type Decision = { advisor: Advisor | null; strategy: Strategy; candidates: Candidate[] };

export function route(inquiry: Inquiry, reading: Reading, team: Advisor[], strategy: Strategy): Decision {
  const candidates: (Candidate & { advisor: Advisor })[] = team.map((a) => {
    const base = { id: a.id, name: a.name, advisor: a };
    const blocked = !a.metros.includes(inquiry.metro)
      ? `does not cover ${inquiry.metro}`
      : !a.languages.includes(inquiry.language)
        ? `does not speak ${inquiry.language}`
        : !a.specialties.includes(reading.careType)
          ? `does not handle ${reading.careType}`
          : a.open >= a.capacity
            ? "at capacity"
            : "";
    if (blocked) return { ...base, score: null, why: blocked };
    const free = 1 - a.open / a.capacity;
    const focus = 1 / a.specialties.length;
    const score = strategy === "best-fit" ? 0.6 * focus + 0.4 * free : free;
    return {
      ...base,
      score: Math.round(score * 100) / 100,
      why: `${a.capacity - a.open} of ${a.capacity} slots free, ${a.specialties.length} specialties`,
    };
  });
  candidates.sort((x, y) => (y.score ?? -1) - (x.score ?? -1) || x.id.localeCompare(y.id));
  const best = candidates[0]?.score == null ? null : candidates[0].advisor;
  return { advisor: best, strategy, candidates: candidates.map(({ advisor: _, ...c }) => c) };
}
