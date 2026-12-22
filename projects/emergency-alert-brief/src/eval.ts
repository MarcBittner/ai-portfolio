import { buildIncidents, type Options } from "./brief.js";
import { ALERTS, TRUTH } from "./data.js";

export interface Row {
  name: string;
  change: string;
  cards: number;
  wronglyMerged: number;
  missedMerges: number;
  factsFound: number;
  factsTotal: number;
  wrongFacts: number;
  questions: number;
}

const VARIANTS: { name: string; change: string; options: Options }[] = [
  { name: "Raw feed", change: "one card per alert, device data only", options: { merge: false, readText: false } },
  { name: "Read the text", change: "add facts from the written messages", options: { merge: false, readText: true } },
  { name: "Read and merge", change: "join alerts from the same event", options: { merge: true, readText: true } },
];

const pairs = (ids: string[]): string[] => ids.flatMap((a, i) => ids.slice(i + 1).map((b) => [a, b].sort().join("+")));

export function evaluate(): Row[] {
  const truthPairs = new Set(Object.values(TRUTH).flatMap((t) => pairs(t.alerts)));
  return VARIANTS.map(({ name, change, options }) => {
    const incidents = buildIncidents(ALERTS, options);
    const made = incidents.flatMap((i) => pairs(i.alerts.map((a) => a.id)));
    const found = new Set<string>();
    let wrong = 0;
    for (const incident of incidents) {
      for (const fact of incident.facts) {
        const event = Object.entries(TRUTH).find(([, t]) => t.alerts.includes(fact.alertId))!;
        const key = `${fact.field}:${fact.value}`;
        if (event[1].facts.includes(key)) found.add(`${event[0]} ${key}`);
        else wrong += 1;
      }
    }
    return {
      name,
      change,
      cards: incidents.length,
      wronglyMerged: made.filter((p) => !truthPairs.has(p)).length,
      missedMerges: [...truthPairs].filter((p) => !made.includes(p)).length,
      factsFound: found.size,
      factsTotal: Object.values(TRUTH).reduce((n, t) => n + t.facts.length, 0),
      wrongFacts: wrong,
      questions: incidents.reduce((n, i) => n + i.ask.length, 0),
    };
  });
}
