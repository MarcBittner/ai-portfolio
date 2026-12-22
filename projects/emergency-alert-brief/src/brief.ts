import { deviceFacts, readWithRules } from "./extract.js";
import type { Alert, Fact, Incident } from "./types.js";

export interface Options {
  merge: boolean;
  readText: boolean;
  extra?: Fact[];
}

export const seconds = (at: string): number => at.split(":").reduce((t, n) => t * 60 + Number(n), 0);

export function metres(a: Alert, b: Alert): number {
  const rad = Math.PI / 180;
  const x = (b.lon - a.lon) * rad * Math.cos(((a.lat + b.lat) / 2) * rad);
  const y = (b.lat - a.lat) * rad;
  return Math.hypot(x, y) * 6_371_000;
}

const typesOf = (facts: Fact[]): string[] => [...new Set(facts.filter((f) => f.field === "type").map((f) => f.value))];

const COMPATIBLE: [string, string][] = [["crash", "medical"], ["crash", "fire"], ["fall", "medical"], ["gas", "medical"]];

function sameEvent(a: string[], b: string[]): boolean {
  if (!a.length || !b.length) return true;
  return a.some((x) => b.some((y) => x === y || COMPATIBLE.some(([p, q]) => (x === p && y === q) || (x === q && y === p))));
}

const reachM = (a: Alert, b: Alert): number => Math.min(300, Math.max(75, a.accuracyM + b.accuracyM));

const SEND: Record<string, string[]> = {
  crash: ["ambulance", "police"],
  fire: ["fire engine", "ambulance"],
  fall: ["ambulance"],
  gas: ["fire engine"],
  medical: ["ambulance"],
  threat: ["police"],
};

function compose(id: string, alerts: Alert[], facts: Fact[]): Incident {
  const best = [...alerts].sort((a, b) => a.accuracyM - b.accuracyM)[0]!;
  const address = alerts.find((a) => a.address)?.address ?? "no street address";
  const types = typesOf(facts);
  const type = ["threat", "crash", "fire", "gas", "fall", "medical"].find((t) => types.includes(t)) ?? "unknown";
  const has = (field: string, value?: string) => facts.some((f) => f.field === field && (!value || f.value === value));
  const send = new Set(types.flatMap((t) => SEND[t] ?? []));
  if (has("injury")) send.add("ambulance");
  if (has("hazard", "fire") || has("hazard", "fuel leak")) send.add("fire engine");
  if (has("hazard", "weapon")) send.add("police");
  const ask: string[] = [];
  if (type === "unknown") ask.push("What happened?");
  if (address === "no street address" && best.accuracyM > 50) ask.push("Where exactly are you?");
  const counts = [...new Set(facts.filter((f) => f.field === "people").map((f) => f.value))];
  if (!counts.length) ask.push("How many people are involved?");
  if (counts.length > 1) ask.push(`Reports disagree on the number of people (${counts.join(" or ")}). How many?`);
  if (!has("injury")) ask.push("Is anyone hurt, awake and breathing?");
  if (!has("hazard") && (type === "crash" || type === "unknown")) ask.push("Any fire, smoke, leak or weapon?");
  const urgent = has("injury", "not breathing") || has("injury", "unconscious") || has("hazard", "fire") || has("hazard", "weapon");
  return {
    id,
    alerts,
    type,
    location: { address, lat: best.lat, lon: best.lon, accuracyM: best.accuracyM, from: best.source },
    facts,
    send: [...send],
    ask,
    priority: urgent ? 1 : has("injury") || type !== "unknown" ? 2 : 3,
  };
}

export function buildIncidents(alerts: Alert[], options: Options): Incident[] {
  const factsFor = (a: Alert): Fact[] => [
    ...deviceFacts(a),
    ...(options.readText ? readWithRules(a) : []),
    ...(options.extra ?? []).filter((f) => f.alertId === a.id),
  ];
  const groups: { alerts: Alert[]; facts: Fact[] }[] = [];
  for (const alert of [...alerts].sort((a, b) => seconds(a.at) - seconds(b.at))) {
    const facts = factsFor(alert);
    const home = options.merge
      ? groups.find(
          (g) =>
            g.alerts.some((o) => metres(o, alert) <= reachM(o, alert) && seconds(alert.at) - seconds(o.at) <= 180) &&
            sameEvent(typesOf(g.facts), typesOf(facts)),
        )
      : undefined;
    if (home) {
      home.alerts.push(alert);
      home.facts.push(...facts);
    } else groups.push({ alerts: [alert], facts: [...facts] });
  }
  const incidents = groups.map((g) => {
    const unique = g.facts.filter((f, i) => g.facts.findIndex((o) => o.field === f.field && o.value === f.value) === i);
    return compose(g.alerts[0]!.id, g.alerts, unique);
  });
  return incidents.sort((a, b) => a.priority - b.priority || seconds(a.alerts[0]!.at) - seconds(b.alerts[0]!.at));
}
