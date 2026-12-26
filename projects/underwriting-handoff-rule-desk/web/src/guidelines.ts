import type { FactId, Facts, Limits, Route, Value } from "./types";

export interface OpsClass {
  name: string;
  appetite: "in" | "refer" | "out";
  fireLoad: boolean;
}

const cls = (name: string, appetite: OpsClass["appetite"], fireLoad = false): OpsClass => ({ name, appetite, fireLoad });

export const CLASSES: OpsClass[] = [
  cls("Retail shop", "in"),
  cls("Office", "in"),
  cls("Dental practice", "in"),
  cls("Print shop", "in"),
  cls("Hotel", "in"),
  cls("Banquet hall", "in"),
  cls("Building supply", "in"),
  cls("Dry goods warehouse", "in"),
  cls("Metal furniture making", "in"),
  cls("Bakery", "in", true),
  cls("Restaurant", "in", true),
  cls("Cabinet making", "in", true),
  cls("Laundry", "in", true),
  cls("Cold storage", "in", true),
  cls("Climbing gear making", "refer"),
  cls("Battery storage", "refer"),
  cls("Roofing contractor", "out"),
  cls("Fireworks wholesale", "out"),
  cls("Nightclub", "out"),
];

export const DEFAULT_LIMITS: Limits = {
  coastMiles: 5,
  roofYears: 15,
  coastTiv: 10_000_000,
  authorityTiv: 25_000_000,
  fireLoadTiv: 5_000_000,
  lossesRefer: 250_000,
  lossesDecline: 750_000,
};

export const FACTS: FactId[] = ["ops", "tiv", "coast", "roof", "sprinklers", "losses"];
export const FACT_NAME: Record<FactId, string> = {
  ops: "Operations",
  tiv: "Total insured value",
  coast: "Distance to coast",
  roof: "Roof age",
  sprinklers: "Sprinklers",
  losses: "Losses, five years",
};
export const QUESTION: Record<FactId, string> = {
  ops: "What does this business do?",
  tiv: "What is the total insured value?",
  coast: "How far is the building from the coast?",
  roof: "How old is the roof?",
  sprinklers: "Is the building sprinklered?",
  losses: "What were the losses over the last five years?",
};

export const money = (n: number) => "$" + Math.round(n).toLocaleString("en-US");

export function show(fact: FactId, value: Value): string {
  if (fact === "tiv" || fact === "losses") return money(Number(value));
  if (fact === "coast") return `${value} ${value === 1 ? "mile" : "miles"}`;
  if (fact === "roof") return `${value} ${value === 1 ? "year" : "years"}`;
  if (fact === "sprinklers") return value === "yes" ? "Sprinklered" : "Not sprinklered";
  return String(value);
}

const classOf = (value: Value) => CLASSES.find((c) => c.name === value) ?? CLASSES[0];

export interface Hit {
  route: Route;
  text: string;
  /** The fact to look at first when this reason seems wrong. */
  fact: FactId;
}

interface Line {
  fact: FactId;
  route: Exclude<Route, "Quote">;
  when: (f: Facts, l: Limits, c: OpsClass) => boolean;
  text: (l: Limits, c: OpsClass) => string;
}

const coastal = (f: Facts, l: Limits) => Number(f.coast) <= l.coastMiles;

/** The desk's guidelines. The most severe line that applies decides. */
export const LINES: Line[] = [
  { fact: "ops", route: "Decline", when: (_f, _l, c) => c.appetite === "out", text: (_l, c) => `${c.name} is outside appetite` },
  {
    fact: "roof",
    route: "Decline",
    when: (f, l) => coastal(f, l) && Number(f.roof) > l.roofYears,
    text: (l) => `Within ${l.coastMiles} miles of the coast with a roof over ${l.roofYears} years old`,
  },
  { fact: "losses", route: "Decline", when: (f, l) => Number(f.losses) > l.lossesDecline, text: (l) => `Losses over ${money(l.lossesDecline)} in five years` },
  { fact: "ops", route: "Refer", when: (_f, _l, c) => c.appetite === "refer", text: (_l, c) => `${c.name} is a referral class` },
  {
    fact: "tiv",
    route: "Refer",
    when: (f, l) => coastal(f, l) && Number(f.tiv) > l.coastTiv,
    text: (l) => `Within ${l.coastMiles} miles of the coast and insured for over ${money(l.coastTiv)}`,
  },
  { fact: "tiv", route: "Refer", when: (f, l) => Number(f.tiv) > l.authorityTiv, text: (l) => `Insured for over the desk's authority of ${money(l.authorityTiv)}` },
  {
    fact: "sprinklers",
    route: "Refer",
    when: (f, l, c) => c.fireLoad && f.sprinklers === "no" && Number(f.tiv) > l.fireLoadTiv,
    text: (l, c) => `${c.name} without sprinklers, insured for over ${money(l.fireLoadTiv)}`,
  },
  { fact: "losses", route: "Refer", when: (f, l) => Number(f.losses) > l.lossesRefer, text: (l) => `Losses over ${money(l.lossesRefer)} in five years` },
];

export function routeOf(f: Facts, l: Limits): Route {
  const c = classOf(f.ops);
  return LINES.find((x) => x.when(f, l, c))?.route ?? "Quote";
}

/** The lines behind a decision that hold whichever of these versions of the facts is true. */
export function reasons(versions: Facts[], route: Route, l: Limits): Hit[] {
  const c = classOf(versions[0].ops);
  return LINES.filter((x) => x.route === route && versions.every((f) => x.when(f, l, classOf(f.ops)))).map((x) => ({ route, text: x.text(l, c), fact: x.fact }));
}

export interface Band {
  label: string;
  /** A value inside the band; the guidelines treat the whole band alike. */
  sample: Value;
  holds: (v: Value) => boolean;
}

/** Every range of a fact that the guidelines can tell apart. */
export function bands(fact: FactId, l: Limits): Band[] {
  if (fact === "sprinklers")
    return ["yes", "no"].map((s) => ({ label: show("sprinklers", s), sample: s, holds: (v) => v === s }));
  if (fact === "ops")
    return [
      ["An in-appetite class with no fire load", "in", false],
      ["An in-appetite class with a fire load", "in", true],
      ["A referral class", "refer", false],
      ["A class outside appetite", "out", false],
    ].map(([label, appetite, fire]) => {
      const same = (c: OpsClass) => c.appetite === appetite && c.fireLoad === fire;
      return { label: String(label), sample: CLASSES.find(same)!.name, holds: (v) => same(classOf(v)) };
    });
  const cuts = {
    tiv: [l.fireLoadTiv, l.coastTiv, l.authorityTiv],
    coast: [l.coastMiles],
    roof: [l.roofYears],
    losses: [l.lossesRefer, l.lossesDecline],
  }[fact];
  const edges = [...new Set(cuts)].sort((a, b) => a - b);
  return [...edges, Infinity].map((hi, i) => {
    const lo = i ? edges[i - 1] : -Infinity;
    const label = i === 0 ? `${show(fact, hi)} or less` : hi === Infinity ? `Over ${show(fact, lo)}` : `Over ${show(fact, lo)}, up to ${show(fact, hi)}`;
    return { label, sample: hi === Infinity ? lo + 1 : hi, holds: (v) => Number(v) > lo && Number(v) <= hi };
  });
}
