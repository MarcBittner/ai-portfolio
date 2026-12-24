export const DAYS = 40;
export const DAY1 = Date.UTC(2026, 11, 1);
export function dayDate(day: number): string {
  return new Date(DAY1 + (day - 1) * 86400000).toISOString().slice(0, 10);
}

export const SPORTS = ["Football", "Basketball", "Baseball"] as const;
export type Sport = (typeof SPORTS)[number];

export const POSITIONS: Record<Sport, { pos: string; target: number; h: [number, number] }[]> = {
  Football: [
    { pos: "QB", target: 3, h: [73, 78] },
    { pos: "RB", target: 4, h: [68, 73] },
    { pos: "WR", target: 6, h: [70, 77] },
    { pos: "TE", target: 3, h: [75, 79] },
    { pos: "OL", target: 8, h: [74, 80] },
    { pos: "DL", target: 8, h: [73, 79] },
    { pos: "LB", target: 5, h: [72, 76] },
    { pos: "CB", target: 4, h: [69, 74] },
    { pos: "S", target: 4, h: [70, 75] },
  ],
  Basketball: [
    { pos: "PG", target: 2, h: [72, 77] },
    { pos: "SG", target: 3, h: [75, 79] },
    { pos: "SF", target: 3, h: [77, 81] },
    { pos: "PF", target: 3, h: [79, 83] },
    { pos: "C", target: 2, h: [81, 86] },
  ],
  Baseball: [
    { pos: "RHP", target: 6, h: [72, 78] },
    { pos: "LHP", target: 3, h: [71, 77] },
    { pos: "C", target: 3, h: [69, 74] },
    { pos: "IF", target: 7, h: [68, 74] },
    { pos: "OF", target: 5, h: [69, 75] },
  ],
};
export const ALL_POSITIONS = Array.from(new Set(SPORTS.flatMap((s) => POSITIONS[s].map((p) => p.pos))));
export const SPORT_OF_POS = (pos: string): Sport[] => SPORTS.filter((s) => POSITIONS[s].some((p) => p.pos === pos));

export const COMPAT: [string, string][] = [
  ["CB", "S"], ["WR", "RB"], ["OL", "DL"], ["LB", "DL"], ["QB", "WR"], ["WR", "TE"],
  ["PG", "SG"], ["SG", "SF"], ["SF", "PF"], ["PF", "C"], ["RHP", "LHP"], ["IF", "OF"],
];
export const compatible = (a: string, b: string) => COMPAT.some(([x, y]) => (x === a && y === b) || (x === b && y === a));

export const CLASSES = ["FR", "SO", "JR", "SR", "GR"] as const;
export const CLASS_YEARS: Record<string, number> = { FR: 1, SO: 2, JR: 3, SR: 4, GR: 5 };
export const STATUSES = ["rostered", "portal", "committed"] as const;

export function statLabel(sport: string, pos: string): string {
  if (sport === "Basketball") return pos === "C" ? "rebounds a game" : "points a game";
  if (sport === "Baseball") return pos === "RHP" || pos === "LHP" ? "strikeouts" : "hits";
  return ({ QB: "pass yds", RB: "rush yds", WR: "rec yds", TE: "rec yds", OL: "snaps", DL: "tackles", LB: "tackles", CB: "pass breakups", S: "tackles" } as Record<string, string>)[pos] ?? "stat";
}

// Per-game figures are stored in tenths, so every stat is a whole number.
export const statText = (value: number, label: string) => `${label.endsWith(" a game") ? (value / 10).toFixed(1) : value} ${label}`;

export const STATES: Record<string, string> = {
  TX: "Texas", FL: "Florida", GA: "Georgia", CA: "California", OH: "Ohio", AL: "Alabama", LA: "Louisiana", NC: "North Carolina",
  IL: "Illinois", IN: "Indiana", MI: "Michigan", NJ: "New Jersey", CO: "Colorado", WA: "Washington", TN: "Tennessee", OK: "Oklahoma",
  AZ: "Arizona", MO: "Missouri", VA: "Virginia", SC: "South Carolina",
};
export const TOWNS: Record<string, string[]> = {
  TX: ["Tyler", "Waco", "Odessa"], FL: ["Ocala", "Tampa Heights", "Pensacola"], GA: ["Macon", "Valdosta", "Albany"],
  CA: ["Fresno", "Modesto", "Bakersfield"], OH: ["Dayton", "Toledo", "Akron"], AL: ["Mobile", "Dothan", "Huntsville"],
  LA: ["Shreveport", "Lafayette", "Monroe"], NC: ["Durham", "Fayetteville", "Wilmington"], IL: ["Peoria", "Rockford", "Joliet"],
  IN: ["Gary", "Muncie", "Evansville"], MI: ["Flint", "Saginaw", "Kalamazoo"], NJ: ["Camden", "Trenton", "Paterson"],
  CO: ["Pueblo", "Greeley", "Grand Junction"], WA: ["Tacoma", "Spokane", "Yakima"], TN: ["Memphis", "Jackson", "Knoxville"],
  OK: ["Lawton", "Enid", "Norman Heights"], AZ: ["Yuma", "Tucson", "Mesa Park"], MO: ["Joplin", "Springfield", "Columbia Mills"],
  VA: ["Roanoke", "Norfolk", "Lynchburg"], SC: ["Florence", "Greenville", "Sumter"],
};

export const CONFERENCES = [
  { id: "c1", name: "Tri-River Conference" },
  { id: "c2", name: "Northern Plains League" },
  { id: "c3", name: "Bayou Coast Conference" },
  { id: "c4", name: "Summit Athletic Union" },
] as const;

export const SCHOOLS: { id: string; name: string; conf: string }[] = [
  ["Lakeshore State", "c1"], ["Carver Tech", "c1"], ["Ironwood College", "c1"], ["Millbrook State", "c1"], ["Stonebridge University", "c1"], ["Alder Creek University", "c1"],
  ["Northern Prairie", "c2"], ["Great Basin Tech", "c2"], ["Highland Plains", "c2"], ["Westbrook State", "c2"], ["Quarry Hill State", "c2"], ["Harlan University", "c2"],
  ["Bayou Central", "c3"], ["Coastal Piedmont", "c3"], ["Tidewater A&T", "c3"], ["Saltmarsh University", "c3"], ["Pinecrest State", "c3"], ["Eastgate Tech", "c3"],
  ["Summit Valley State", "c4"], ["Red Mesa State", "c4"], ["Fort Ellison", "c4"], ["Marlow University", "c4"], ["Bellwether College", "c4"], ["Cedar Hollow Tech", "c4"],
].map(([name, conf], i) => ({ id: `s${i + 1}`, name, conf }));

export const JUCOS = ["Copper Ridge CC", "Delta Plains CC", "Sandhill JC", "Pine Belt CC", "Mesa Verde JC", "Harbor Point CC"];

export const AGENTS = [
  "Brightwater Group", "Keel & Ash Management", "Fairlane Partners", "Oakmoor Athlete Services", "Northgate Representation",
  "Silverleaf Sports Group", "Cobalt Row Agency", "Meridian Lane Talent", "Halyard Athlete Partners", "Redwater Management",
];

export const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();

export function schoolAliases(name: string): string[] {
  const a = new Set<string>([name]);
  a.add(name.replace(/\bState\b/, "St."));
  a.add(name.replace(/\bUniversity\b/, "Univ."));
  a.add(name.replace(/^Fort\b/, "Ft."));
  a.add(name.replace(/\bTech\b/, "Tech.").replace(/\bCollege\b/, "Coll."));
  a.add(name.split(" ").map((w, i, arr) => (i < arr.length - 1 ? w.slice(0, 4) + "." : w)).join(" "));
  return Array.from(a);
}
