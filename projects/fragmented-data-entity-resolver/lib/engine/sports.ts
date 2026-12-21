import gate from "./gate.sports.json";
import { fixed, pyRound } from "./pyfmt";
import { PairSet } from "./pyset";
import { MERGE, NO_MATCH, REVIEW, type Athlete, type Feats, type Listing, type Pair, type PairDecision, type Proposal, type Spec } from "./types";

export const CLASSES = ["FR", "SO", "JR", "SR", "GR"];
export const FIELDS = ["first", "last", "sport", "position", "class", "home_town", "height", "previous_school"] as const;
const NAMES = ["first", "last"];
const FIRST: [string, string | null][] = [
  ["Christopher", "Chris"], ["Matthew", "Matt"], ["Joshua", "Josh"], ["Nicholas", "Nick"], ["Cameron", "Cam"], ["Zachary", "Zach"],
  ["Benjamin", "Ben"], ["Samuel", "Sam"], ["Jacob", "Jake"], ["Dominic", "Dom"], ["Elijah", "Eli"], ["Alexander", "Alex"],
];
const NICK = new Map(FIRST.flatMap(([f, n]) => (n ? [[n.toLowerCase(), f.toLowerCase()] as [string, string]] : [])));
const SCHOOLS: Record<string, string> = {
  "Lakeshore State": "Lakeshore St.", "Carver Tech": "Carver Tech", "Northern Prairie": "N. Prairie", "Bayou Central": "Bayou Cent.",
  "Summit Valley State": "Summit Valley St.", Harlan: "Harlan", "Coastal Piedmont": "Coastal Pied.", "Red Mesa State": "Red Mesa St.",
  "Fort Ellison": "Ft. Ellison", "Great Basin Tech": "Great Basin Tech", "Millbrook State": "Millbrook St.", "Tidewater A&T": "Tidewater A&T",
};
const JUCOS = ["Copper Ridge CC", "Delta Plains CC", "Sandhill JC", "Pine Belt CC", "Mesa Verde JC"];
const POSITIONS: Record<string, Record<string, string>> = {
  Football: { WR: "ATH", RB: "ATH", QB: "QB", CB: "DB", S: "DB", LB: "LB", EDGE: "DL", OT: "OL" },
  Basketball: { PG: "G", SG: "G", SF: "F", PF: "F", C: "C" },
  Baseball: { RHP: "P", LHP: "P", SS: "INF", "2B": "INF", OF: "OF", C: "C" },
};
const WEIGHTS: Record<string, number> = { first: 0.15, last: 0.15, sport: 0.05, position: 0.1, class: 0.05, home_town: 0.2, height: 0.1, previous_school: 0.2 };
const strip = (s: string) => s.toLowerCase().replace(/[^a-z]/g, "");
const CANON = new Map(Object.entries(SCHOOLS).map(([k, v]) => [strip(v), k]));

const grams = (s: string) => {
  const t = Array.from(`^${s}$`);
  return new Set(t.slice(0, -1).map((c, i) => c + t[i + 1]));
};

export function similar(a: string, b: string): number {
  const x = grams(a), y = grams(b);
  let both = 0;
  for (const g of x) if (y.has(g)) both++;
  return pyRound((2 * both) / (x.size + y.size), 3);
}

export const normFirst = (s: string) => {
  const t = strip(s);
  return NICK.get(t) ?? t;
};
export const normLast = (s: string) => strip(s.toLowerCase().replace(/\b(jr|sr|ii|iii)\b\.?/g, ""));
export const normSchool = (s: string) => CANON.get(strip(s)) ?? s;
export const feet = (h: number) => (h ? `${Math.floor(h / 12)}-${h % 12}` : "");

export function positionFits(sport: string, a: string, b: string): boolean {
  const wide = POSITIONS[sport];
  return a === b || wide[a] === b || wide[b] === a;
}

export function features(x: Athlete, y: Athlete): Feats {
  let prev: number | null = null;
  for (const [n, o] of [[x, y], [y, x]]) {
    if (n.source === "roster" && o.source !== "roster" && n.previous_school) {
      const listed = normSchool(n.previous_school);
      if (listed === o.school) prev = 1;
      else if (JUCOS.includes(listed) === (o.source === "juco")) prev = 0;
    }
  }
  const order: Record<string, number> = { juco: 0, portal: 1, roster: 2 };
  const [early, late] = order[y.source] < order[x.source] ? [y, x] : [x, y];
  const step = CLASSES.indexOf(late.cls) - CLASSES.indexOf(early.cls);
  return {
    first: similar(normFirst(x.first), normFirst(y.first)),
    last: similar(normLast(x.last), normLast(y.last)),
    sport: Number(x.sport === y.sport),
    position: Number(x.sport === y.sport && positionFits(x.sport, x.position, y.position)),
    class: Number(step >= 0 && step <= (early.source === "juco" ? 2 : 1)),
    home_town: x.home_town && y.home_town ? Number(x.home_town === y.home_town) : null,
    height: x.height && y.height ? Number(Math.abs(x.height - y.height) <= 1) : null,
    previous_school: prev,
  };
}

export function score(f: Feats): number {
  let s = 0;
  for (const [k, v] of Object.entries(f)) s += WEIGHTS[k] * (v || 0);
  return pyRound(s, 3);
}

export function decide(f: Feats): [PairDecision, string] {
  const town = f.home_town, prev = f.previous_school;
  if ((f.last as number) < 0.6) return [NO_MATCH, "N1 different family name"];
  if ((f.first as number) < 0.6) return [NO_MATCH, "V1 same family name, different given name (brothers)"];
  if (!f.sport) return [NO_MATCH, "V2 same name in another sport"];
  if (town === 0 && prev !== 1) return [NO_MATCH, "V3 home towns differ and no school links them"];
  if (prev === 1 && f.position && town !== 0) return [MERGE, "R1 name + previous school + position"];
  if (town === 1 && f.position && f.height !== 0) return [MERGE, "R2 name + home town + position"];
  return [REVIEW, "G1 same name and sport, not enough to link"];
}

export function compare(x: Athlete, y: Athlete): Pair {
  const [a, b] = x.id < y.id ? [x, y] : [y, x];
  const f = features(a, b);
  const [decision, rule] = decide(f);
  return { a: a.id, b: b.id, feats: f, decision, rule, score: score(f) };
}

export function candidates(records: Athlete[]): [number, number][] {
  const index = new Map<string, number[]>();
  records.forEach((r, i) => {
    const last = normLast(r.last);
    for (const key of new Set(["s" + last.slice(0, 3), "e" + last.slice(-3)])) {
      const ids = index.get(key);
      if (ids) ids.push(i); else index.set(key, [i]);
    }
  });
  const out = new PairSet();
  for (const ids of index.values()) ids.forEach((i, n) => { for (const j of ids.slice(n + 1)) out.add(i, j); });
  return out.items();
}

export function agreeing(pair: Pair): string[] {
  return Object.entries(pair.feats).filter(([k, v]) => v !== null && (NAMES.includes(k) ? v >= 0.7 : v === 1)).map(([k]) => k);
}

const words = (ks: string[]) => ks.map((k) => k.replaceAll("_", " ")).join(", ");

export function heuristic(pair: Pair): Proposal {
  const ag = agreeing(pair);
  const against = Object.entries(pair.feats).filter(([, v]) => v === 0).map(([k]) => k);
  const other = against.some((k) => k !== "position");
  const linked = ag.includes("home_town") || ag.includes("previous_school");
  const verdict = linked && against.length <= 1 ? "merge" : other && !linked ? "no_merge" : "unsure";
  let reason = `agree: ${words(ag) || "none"}`;
  if (against.length) reason += `; differ: ${words(against)}`;
  return { verdict, fields: verdict === "merge" ? ag : [], reason, tier: "offline", label: "offline rule-based proposer" };
}

export function card(pair: Pair, x: Listing, y: Listing): string {
  const line = (tag: string, t: Listing) => `${tag}: ` + Object.entries(t.mask).map(([k, v]) => `${k} ${v}`).join(" | ");
  const feats = Object.entries(pair.feats).map(([k, v]) => `${k}: ` + (v === null ? "missing" : NAMES.includes(k) ? fixed(v, 2) : v ? "agree" : "differ"));
  return [line("A", x), line("B", y), ...feats].join("\n");
}

export function listing(r: Athlete): Listing {
  return {
    id: r.id, source: r.source,
    mask: {
      name: `${r.first} ${r.last}`, sport: r.sport, position: r.position, class: r.cls, "home town": r.home_town || "-",
      height: feet(r.height) || "-", "listed at": r.school, "previous school": r.previous_school || "-",
    },
  };
}

export const SPORTS: Spec = {
  kind: "sports",
  sources: ["portal", "roster", "juco"],
  priority: { roster: 0, portal: 1, juco: 2 },
  goldenFields: ["name", "sport", "position", "class", "home town", "height"],
  gate,
  system: `Are two college athlete listings the same person? JSON only: {"verdict":"merge|no_merge|unsure","fields":["supporting fields"],"reason":"max 12 words"}. Fields: ${FIELDS.join(", ")}. A name and position alone are not proof. Use unsure if the card is ambiguous.`,
  fields: FIELDS,
  card, agreeing, heuristic,
};

