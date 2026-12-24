import {
  AGENTS, CLASSES, CLASS_YEARS, COMPAT, DAYS, JUCOS, POSITIONS, SCHOOLS, SPORTS, STATES, TOWNS,
  schoolAliases, statLabel, type Sport,
} from "./domain";
import { Rng } from "./rng";
import { NICK_OF, resolve, type Candidate, type Scored } from "./resolve";
import { FEEDS, validateRow, type Feed, type RawRow } from "./pipeline";

export const SEED = 20261221;
// Hash of the generated world. The test prints the new value when the data changes; a database holding another version is filled again.
export const WORLD_VERSION = "cb57ac19ce97";

const FIRSTS = [
  "Christopher", "Matthew", "Joshua", "Nicholas", "Cameron", "Zachary", "Benjamin", "Samuel", "Jacob", "Dominic", "Elijah", "Alexander",
  "Michael", "William", "Anthony", "Jaylen", "Andrew", "Tyrese", "Malik", "DeShawn", "Caleb", "Marcus", "Andre", "Trey", "Mateo", "Isaiah",
  "Xavier", "Kofi", "Landon", "Hunter", "Brady", "Colby", "Darnell", "Emmett", "Gavin", "Jordan", "Kendrick", "Layton", "Micah", "Nolan",
  "Orlando", "Preston", "Quentin", "Rashad", "Silas", "Terrance", "Vince", "Wesley", "Zane", "Tobias", "Reggie", "Declan", "Camden", "Devin",
];
const SYL_A = ["Hal", "Brin", "Cas", "Dow", "Er", "Fen", "Gar", "Hol", "Ing", "Jor", "Kel", "Lund", "Mar", "Nor", "Oak", "Pet", "Quin", "Ras", "San", "Thor", "Und", "Vas", "Whit", "Yar", "Zel", "Bax", "Cor", "Dun", "Esk", "Fal"];
const SYL_B = ["ner", "by", "ton", "worth", "dell", "sen", "ford", "man", "stad", "well", "ley", "wick", "ard", "gren", "low", "hart", "mont", "sley", "vik", "more"];

const BASE: Record<string, [number, number]> = {
  QB: [1200, 3800], RB: [300, 1300], WR: [250, 1200], TE: [150, 700], OL: [450, 850], DL: [20, 70], LB: [30, 110], CB: [4, 18], S: [25, 90],
  PG: [60, 190], SG: [60, 190], SF: [60, 190], PF: [60, 190], C: [40, 120], RHP: [25, 110], LHP: [25, 110], IF: [20, 90], OF: [20, 90],
};

export interface AthleteRow {
  id: string; first: string; last: string; sport: string; position: string; cls: string; redshirt: boolean; elig_left: number;
  height: number; weight: number; home_town: string; home_state: string; school_id: string | null; juco_school: string | null;
  stat_label: string; stat_value: number; prod: string; agent_base: string | null; hs_school: string; decoy: string | null;
}
export interface EventRow { athlete_id: string; day: number; type: "entered" | "withdrew" | "agent_change"; agent: string | null; detail: string }
export interface RecordRow {
  id: string; feed: Feed; day: number; run_day: number; athlete_id: string | null; accepted: boolean; reject_reason: string | null;
  fields: Record<string, unknown>;
}
export interface StatRow { athlete_id: string; season: number; source: string; games: number; stat_label: string; stat_value: number }
export interface LinkRow { record_id: string; athlete_id: string; method: "rule"; score: number }
export interface ReviewRow { record_id: string; candidates: Scored[] }
export interface TruthRow { record_id: string; athlete_id: string | null; trap: string | null }
export interface ProviderRow { first: string; last: string; sport: string; position: string | null; height: number | null; agent: string | null; home_state: string | null }
export interface World {
  athletes: AthleteRow[]; events: EventRow[]; records: RecordRow[]; links: LinkRow[]; reviews: ReviewRow[]; truth: TruthRow[];
  stats: StatRow[]; provider: ProviderRow[];
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const schoolName = (id: string) => SCHOOLS.find((s) => s.id === id)!.name;

interface RawItem { feed: Feed; day: number; row: RawRow; athlete_id: string | null; truth: string | null; trap: string | null; kind: "base" | "arrival" | "bad" | "prospect" }

export function generate(seed = SEED): World {
  let r = new Rng(seed);
  const athletes: AthleteRow[] = [];
  const events: EventRow[] = [];
  const stats: StatRow[] = [];
  const used = new Set<string>();
  let nid = 0;

  const mkName = (sport?: string) => {
    for (;;) {
      const first = r.chance(0.55) ? r.pick(FIRSTS.slice(0, 18)) : r.pick(FIRSTS);
      const last = r.pick(SYL_A) + r.pick(SYL_B);
      const k = `${first} ${last}`.toLowerCase();
      if (!used.has(k)) {
        used.add(k);
        return { first, last, sport };
      }
    }
  };

  const makeAthlete = (o: { sport: Sport; position: string; schoolId: string | null; juco?: string; cls?: string; first?: string; last?: string; home?: { town: string; state: string }; decoy?: string | null }): AthleteRow => {
    const pdef = POSITIONS[o.sport].find((p) => p.pos === o.position)!;
    const nm = o.first && o.last ? { first: o.first, last: o.last } : mkName();
    if (o.first && o.last) used.add(`${o.first} ${o.last}`.toLowerCase());
    const cls = o.cls ?? r.weighted([["FR", 28], ["SO", 24], ["JR", 20], ["SR", 20], ["GR", 8]] as const);
    const redshirt = cls !== "GR" && cls !== "FR" ? r.chance(0.14) : false;
    const usedSeasons = Math.max(0, CLASS_YEARS[cls] - (redshirt ? 1 : 0));
    const left = cls === "GR" ? 1 : Math.max(0, 4 - usedSeasons);
    const state = o.home?.state ?? r.pick(Object.keys(STATES));
    const town = o.home?.town ?? r.pick(TOWNS[state]);
    const [lo, hi] = BASE[o.position];
    const sv = Math.round(lo + (hi - lo) * Math.pow(r.f(), 1.3) * (0.8 + 0.07 * Math.min(usedSeasons, 4)));
    const a: AthleteRow = {
      id: `a${String(++nid).padStart(4, "0")}`, first: nm.first, last: nm.last, sport: o.sport, position: o.position, cls, redshirt, elig_left: left,
      height: r.int(pdef.h[0], pdef.h[1]), weight: weightFor(o.sport, o.position), home_town: `${town}, ${state}`, home_state: state,
      school_id: o.schoolId, juco_school: o.juco ?? null, stat_label: statLabel(o.sport, o.position), stat_value: sv, prod: "", agent_base: r.chance(0.05) ? r.pick(AGENTS) : null,
      hs_school: `${town} High`, decoy: o.decoy ?? null,
    };
    athletes.push(a);
    return a;
  };
  const weightFor = (sport: Sport, pos: string) => {
    if (sport === "Football") return pos === "OL" ? r.int(285, 330) : pos === "DL" ? r.int(255, 295) : pos === "QB" ? r.int(195, 230) : pos === "TE" || pos === "LB" ? r.int(225, 250) : r.int(175, 215);
    if (sport === "Basketball") return pos === "C" ? r.int(225, 255) : pos === "PF" ? r.int(205, 235) : r.int(175, 210);
    return r.int(170, 225);
  };

  for (const school of SCHOOLS)
    for (const sport of SPORTS)
      for (const p of POSITIONS[sport]) {
        const n = Math.max(1, p.target + r.int(-1, 1));
        for (let i = 0; i < n; i++) makeAthlete({ sport, position: p.pos, schoolId: school.id });
      }
  const college = athletes.slice();

  const entrants: { a: AthleteRow; day: number }[] = [];
  const planted = new Set<string>();
  const plant = (n: number, ok: (a: AthleteRow) => boolean, edit: (a: AthleteRow) => void) => {
    for (const a of r.shuffle(college.filter((x) => ok(x) && !planted.has(x.id))).slice(0, n)) {
      edit(a);
      planted.add(a.id);
      entrants.push({ a, day: r.int(-8, 4) });
    }
  };
  const setHome = (a: AthleteRow, st: string) => {
    const town = r.pick(TOWNS[st]);
    a.home_state = st;
    a.home_town = `${town}, ${st}`;
    a.hs_school = `${town} High`;
  };
  const junior = (a: AthleteRow) => {
    a.cls = "JR";
    a.redshirt = false;
    a.elig_left = 1;
  };
  plant(5, (a) => a.position === "CB", (a) => { junior(a); setHome(a, "TX"); });
  plant(4, (a) => a.position === "QB" && a.school_id !== null && SCHOOLS.find((s) => s.id === a.school_id)!.conf === "c1", (a) => { a.elig_left = 2; });
  plant(4, (a) => a.sport === "Basketball" && (a.position === "PG" || a.position === "SG"), (a) => { a.agent_base = r.pick(AGENTS); });
  plant(4, (a) => a.position === "RHP" || a.position === "LHP", (a) => { a.height = r.int(76, 79); a.stat_value = Math.round(a.stat_value * 1.4); });
  const eligible = r.shuffle(college.filter((a) => a.elig_left >= 1 && !planted.has(a.id)));
  for (const a of eligible.slice(0, 186)) entrants.push({ a, day: r.int(-9, DAYS - 6) });
  for (let i = 0; i < 40; i++) {
    const sport = r.weighted([["Football", 5], ["Basketball", 2], ["Baseball", 2]] as const) as Sport;
    const pos = r.pick(POSITIONS[sport]).pos;
    const a = makeAthlete({ sport, position: pos, schoolId: null, juco: r.pick(JUCOS), cls: r.pick(["SO", "JR", "JR"]) });
    a.redshirt = false;
    a.elig_left = 2;
    entrants.push({ a, day: r.int(-9, DAYS - 4) });
  }

  const raw: RawItem[] = [];
  let rowSeq = 0;
  const rid = (feed: string) => `${feed}-${++rowSeq}`;
  const fields = (a: AthleteRow, extra: Partial<RawRow> = {}): RawRow => ({
    row_id: rid("r"), first: a.first, last: a.last, sport: a.sport, position: a.position, class: a.cls, height: a.height, weight: a.weight,
    home_town: a.home_town, home_state: a.home_state, previous_school: a.school_id ? schoolName(a.school_id) : a.juco_school, ...extra,
  });

  // The athlete row holds what the source rule picks before any transfer: the roster row, or the JUCO row for a player with no roster.
  const useFeedValues = (a: AthleteRow) => {
    const row = raw[raw.length - 1].row;
    a.height = row.height!;
    a.weight = row.weight!;
  };
  for (const a of college) {
    raw.push({ feed: "roster", day: -10, athlete_id: a.id, truth: a.id, trap: null, kind: "base", row: fields(a, { school: schoolName(a.school_id!), school_id: a.school_id, height: a.height + (r.chance(0.25) ? r.pick([-1, 1]) : 0), previous_school: null }) });
    useFeedValues(a);
    if (r.chance(0.5)) {
      const alt = COMPAT.find(([x, y]) => x === a.position || y === a.position);
      raw.push({ feed: "hs", day: 0, athlete_id: a.id, truth: a.id, trap: null, kind: "base", row: fields(a, { class: "HS", height: a.height - r.int(0, 2), weight: a.weight - r.int(5, 25), position: r.chance(0.2) && alt ? (alt[0] === a.position ? alt[1] : alt[0]) : a.position, previous_school: a.hs_school, hs_school: a.hs_school }) });
    }
  }

  const commitDest = (a: AthleteRow) => r.pick(SCHOOLS.filter((s) => s.id !== a.school_id));
  interface Plan { a: AthleteRow; entry: number; commit: number | null; dest: string | null }
  const plans: Plan[] = [];
  for (const e of entrants) {
    const a = e.a;
    const withdrew = r.chance(0.08);
    let commit: number | null = null;
    if (!withdrew && !planted.has(a.id) && r.chance(0.7)) commit = e.day + r.int(1, 16);
    if (commit !== null && commit > DAYS) commit = null;
    plans.push({ a, entry: e.day, commit, dest: commit !== null ? commitDest(a).id : null });
    events.push({ athlete_id: a.id, day: e.day, type: "entered", agent: null, detail: "" });
    if (withdrew && e.day + 3 <= DAYS) events.push({ athlete_id: a.id, day: Math.min(DAYS, e.day + r.int(2, 9)), type: "withdrew", agent: null, detail: "" });
    if (r.chance(0.14)) events.push({ athlete_id: a.id, day: Math.min(DAYS, e.day + r.int(1, 12)), type: "agent_change", agent: r.pick(AGENTS), detail: "signed" });
    else if (a.agent_base && r.chance(0.2)) events.push({ athlete_id: a.id, day: Math.min(DAYS, e.day + r.int(1, 12)), type: "agent_change", agent: null, detail: "left agent" });
    const feed: Feed = a.school_id ? "portal" : "juco";
    const rd = e.day;
    raw.push({ feed, day: rd, athlete_id: a.id, truth: a.id, trap: null, kind: "base", row: fields(a, { agent: a.agent_base, listed_day: Math.max(rd, 0), height: a.height + (r.chance(0.4) ? r.pick([-2, -1, 1]) : 0), weight: a.weight + (r.chance(0.3) ? r.pick([-5, 5, 10]) : 0) }) });
    if (feed === "juco") useFeedValues(a);
  }

  const arrivals: { plan: Plan; trap: string | null; hard: boolean }[] = [];
  const committers = plans.filter((p) => p.commit !== null);
  const trapKinds = ["brother", "other_sport", "namesake"];
  committers.forEach((p, i) => {
    const trap = i % 3 === 0 && i < 36 ? trapKinds[(i / 3) % 3] : null;
    arrivals.push({ plan: p, trap, hard: !trap && r.chance(0.2) || (trap === "namesake" && i % 2 === 0) });
  });

  for (const { plan, trap, hard } of arrivals) {
    const a = plan.a;
    const day = plan.commit!;
    const mkDecoy = (o: Parameters<typeof makeAthlete>[0]) => {
      const d = makeAthlete(o);
      d.elig_left = Math.max(1, d.elig_left);
      const eday = Math.min(plan.entry, day - 1);
      events.push({ athlete_id: d.id, day: eday, type: "entered", agent: null, detail: "" });
      plans.push({ a: d, entry: eday, commit: null, dest: null });
      raw.push({ feed: d.school_id ? "portal" : "juco", day: eday, athlete_id: d.id, truth: d.id, trap: null, kind: "base", row: fields(d, { agent: null, listed_day: Math.max(eday, 0) }) });
      return d;
    };
    if (trap === "brother") {
      const first = r.pick(FIRSTS.filter((f) => f !== a.first));
      mkDecoy({ sport: a.sport as Sport, position: a.position, schoolId: a.school_id, juco: a.juco_school ?? undefined, cls: CLASSES[Math.min(4, Math.max(0, CLASSES.indexOf(a.cls as never) + r.pick([-1, 1, 2])))], first, last: a.last, home: { town: a.home_town.split(", ")[0], state: a.home_state } });
    } else if (trap === "other_sport") {
      const os = r.pick(SPORTS.filter((s) => s !== a.sport));
      mkDecoy({ sport: os, position: r.pick(POSITIONS[os]).pos, schoolId: a.school_id ?? SCHOOLS[0].id, cls: a.cls, first: a.first, last: a.last });
    } else if (trap === "namesake") {
      const other = r.pick(SCHOOLS.filter((s) => s.id !== a.school_id && s.id !== plan.dest));
      const pos = r.pick(POSITIONS[a.sport as Sport].filter((p) => p.pos !== a.position)).pos;
      const home = r.pick(Object.keys(STATES).filter((s) => s !== a.home_state));
      mkDecoy({ sport: a.sport as Sport, position: pos, schoolId: other.id, cls: a.cls, first: a.first, last: a.last, home: { town: r.pick(TOWNS[home]), state: home } });
    }
    const usePrev = hard ? false : r.chance(0.88);
    const useTown = hard ? false : r.chance(0.85);
    const nick = NICK_OF[a.first.toLowerCase()];
    let first = a.first;
    if (hard && r.chance(0.5)) first = `${a.first[0]}.`;
    else if (nick && r.chance(hard ? 0.7 : 0.3)) first = cap(nick);
    const jitter = hard ? r.pick([-2, 2]) : r.chance(0.6) ? 0 : r.pick([-1, 1]);
    const alt = COMPAT.find(([x, y]) => x === a.position || y === a.position);
    const prevName = a.school_id ? schoolName(a.school_id) : a.juco_school!;
    const prevText = usePrev ? (a.school_id ? r.pick(schoolAliases(prevName)) : prevName) : null;
    raw.push({
      feed: "roster", day, athlete_id: null, truth: a.id, trap, kind: "arrival",
      row: fields(a, { first, height: a.height + jitter, position: r.chance(hard ? 0.4 : 0.12) && alt ? (alt[0] === a.position ? alt[1] : alt[0]) : a.position, home_town: useTown ? a.home_town : null, previous_school: prevText, school: schoolName(plan.dest!), school_id: plan.dest, agent: null, weight: null }),
    });
  }
  for (let i = 0; i < 14; i++) {
    const sport = r.pick(SPORTS) as Sport;
    const pos = r.pick(POSITIONS[sport]).pos;
    const nm = mkName();
    const sch = r.pick(SCHOOLS);
    const pr = r.pick(SCHOOLS.filter((s) => s.id !== sch.id));
    const day = r.int(-3, DAYS);
    const pdef = POSITIONS[sport].find((p) => p.pos === pos)!;
    raw.push({ feed: "roster", day, athlete_id: null, truth: null, trap: "not_in_portal", kind: "arrival", row: { row_id: rid("r"), first: nm.first, last: nm.last, sport, position: pos, class: r.pick(["FR", "SO", "JR"]), height: r.int(pdef.h[0], pdef.h[1]), weight: weightFor(sport, pos), home_town: null, previous_school: pr.name, school: sch.name, school_id: sch.id } });
  }

  for (let w = 0; w <= DAYS; w += 7)
    for (let i = 0; i < (w === 0 ? 16 : r.int(8, 14)); i++) {
      const sport = r.pick(SPORTS) as Sport;
      const pos = r.pick(POSITIONS[sport]).pos;
      const nm = mkName();
      const st = r.pick(Object.keys(STATES));
      const pdef = POSITIONS[sport].find((p) => p.pos === pos)!;
      raw.push({ feed: "hs", day: w, athlete_id: null, truth: null, trap: null, kind: "prospect", row: { row_id: rid("r"), first: nm.first, last: nm.last, sport, position: pos, class: "HS", height: r.int(pdef.h[0] - 2, pdef.h[1]), weight: weightFor(sport, pos) - 15, home_town: `${r.pick(TOWNS[st])}, ${st}`, previous_school: null } });
    }

  const groupKey = (x: { feed: string; day: number }) => `${x.feed}|${Math.max(x.day, 0)}`;
  const groups = new Map<string, RawItem[]>();
  for (const it of raw) {
    const k = groupKey(it);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(it);
  }
  const defects: ((row: RawRow, runDay: number) => void)[] = [
    (x) => { x.last = ""; }, (x) => { x.sport = "Lacrosse"; }, (x) => { x.height = r.pick([9, 190]); }, (x) => { x.class = "XX"; },
    (x, d) => { x.listed_day = d + 3; }, (x) => { x.weight = 25; }, (x) => { x.first = ""; }, (x) => { x.position = "XB"; },
  ];
  for (const feed of FEEDS)
    for (let d = 0; d <= DAYS; d++) {
      if (feed === "juco" && d % 2 === 1 && d > 0) continue;
      if (feed === "hs" && d % 7 !== 0) continue;
      const k = `${feed}|${d}`;
      const g = groups.get(k) ?? [];
      const nbad = d === 0 ? (feed === "roster" ? 34 : feed === "hs" ? 14 : 4) : feed === "hs" ? r.int(1, 3) : r.int(0, 2);
      const pool = g.length ? g : raw.filter((x) => x.feed === feed).slice(0, 5);
      for (let i = 0; i < nbad && pool.length; i++) {
        const src = r.pick(pool);
        const row = { ...src.row, row_id: rid("r") };
        if (i % 9 === 5 && g.length) row.row_id = g[g.length - 1].row.row_id;
        else defects[(i + d) % defects.length](row, d);
        const item: RawItem = { feed, day: d, athlete_id: null, truth: null, trap: null, kind: "bad", row };
        if (!groups.has(k)) groups.set(k, []);
        groups.get(k)!.push(item);
      }
    }

  // Listings the rules cannot settle and a person can get wrong. The class and the exact height tell them apart.
  // They draw from their own random stream, so the rest of the world does not depend on them.
  const main = r;
  r = new Rng(seed + 1);
  const add = (it: RawItem) => {
    raw.push(it);
    const k = groupKey(it);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(it);
  };
  const brothers: { day: number; sport: Sport; pos: string; cls: [string, string]; first: [string, string]; rightFirst: boolean }[] = [
    { day: 1, sport: "Football", pos: "LB", cls: ["JR", "SO"], first: ["Marcus", "Malik"], rightFirst: false },
    { day: 5, sport: "Basketball", pos: "SF", cls: ["SO", "FR"], first: ["Caleb", "Colby"], rightFirst: true },
    { day: 11, sport: "Baseball", pos: "OF", cls: ["JR", "SO"], first: ["Devin", "Darnell"], rightFirst: false },
    { day: 22, sport: "Football", pos: "WR", cls: ["SO", "FR"], first: ["Trey", "Terrance"], rightFirst: true },
  ];
  for (const b of brothers) {
    let last = "";
    do last = r.pick(SYL_A) + r.pick(SYL_B); while (b.first.some((f) => used.has(`${f} ${last}`.toLowerCase())));
    const school = r.pick(SCHOOLS);
    const state = r.pick(Object.keys(STATES));
    const home = { town: r.pick(TOWNS[state]), state };
    const [right, other] = b.first.map((first, i) => makeAthlete({ sport: b.sport, position: b.pos, schoolId: school.id, cls: b.cls[i], first, last, home }));
    other.height = right.height - 1;
    for (const a of [right, other]) a.elig_left = Math.max(1, a.elig_left);
    for (const a of b.rightFirst ? [right, other] : [other, right]) {
      events.push({ athlete_id: a.id, day: b.day - 3, type: "entered", agent: null, detail: "" });
      add({ feed: "portal", day: b.day - 3, athlete_id: a.id, truth: a.id, trap: null, kind: "base", row: fields(a, { agent: a.agent_base, listed_day: Math.max(b.day - 3, 0) }) });
    }
    const dest = commitDest(right);
    add({ feed: "roster", day: b.day, athlete_id: null, truth: right.id, trap: "brother_initial", kind: "arrival", row: fields(right, { first: `${right.first[0]}.`, home_town: null, weight: null, agent: null, school: dest.name, school_id: dest.id }) });
  }
  const shared = new Map<string, number>();
  for (const a of athletes) shared.set(`${a.first} ${a.last}`, (shared.get(`${a.first} ${a.last}`) ?? 0) + 1);
  const left = new Set(events.filter((e) => e.type === "withdrew").map((e) => e.athlete_id));
  const waiting = plans.filter((p) => p.commit === null && p.a.school_id && !left.has(p.a.id) && !planted.has(p.a.id) && ["FR", "SO", "JR"].includes(p.a.cls) && shared.get(`${p.a.first} ${p.a.last}`) === 1);
  const taken = new Set<string>();
  for (const day of [1, 8, 17, 30]) {
    const a = r.pick(waiting.filter((p) => p.entry < day && !taken.has(p.a.id))).a;
    taken.add(a.id);
    const dest = commitDest(a);
    add({ feed: "roster", day, athlete_id: null, truth: null, trap: "newcomer", kind: "arrival", row: fields(a, { class: CLASSES[CLASSES.indexOf(a.cls as never) + 1], height: a.height + 3, home_town: null, home_state: null, weight: null, previous_school: null, school: dest.name, school_id: dest.id }) });
  }
  r = main;

  const records: RecordRow[] = [];
  const truth: TruthRow[] = [];
  const idOf = new Map<RawItem, string>();
  let recSeq = 0;
  const accepted = new Map<RawItem, boolean>();
  for (const [k, items] of groups) {
    const [feed, rd] = k.split("|");
    const ctx = { feed: feed as Feed, day: Number(rd), seen: new Set<string>() };
    const order = items.slice().sort((a, b) => (a.kind === "bad" ? 1 : 0) - (b.kind === "bad" ? 1 : 0) || a.day - b.day);
    for (const it of order) {
      const why = validateRow(it.row, ctx);
      const id = `${feed[0]}${++recSeq}`;
      idOf.set(it, id);
      accepted.set(it, why === null);
      records.push({ id, feed: it.feed, day: it.day, run_day: Number(rd), athlete_id: it.athlete_id, accepted: why === null, reject_reason: why, fields: it.row as Record<string, unknown> });
      if (it.kind === "arrival") truth.push({ record_id: id, athlete_id: it.truth, trap: it.trap });
    }
  }

  const links: LinkRow[] = [];
  const reviews: ReviewRow[] = [];
  const linked = new Set<string>();
  const arrivalsSorted = raw.filter((x) => x.kind === "arrival" && accepted.get(x)).sort((a, b) => a.day - b.day);
  const entryDay = new Map<string, number>();
  const wd = new Map<string, number>();
  for (const e of events) {
    if (e.type === "entered") entryDay.set(e.athlete_id, e.day);
    if (e.type === "withdrew") wd.set(e.athlete_id, e.day);
  }
  const byId = new Map(athletes.map((a) => [a.id, a]));
  for (const it of arrivalsSorted) {
    const cands: Candidate[] = [];
    for (const [id, ed] of entryDay) {
      if (ed > it.day || linked.has(id)) continue;
      const w = wd.get(id);
      if (w !== undefined && w <= it.day) continue;
      const a = byId.get(id)!;
      cands.push({ athlete_id: id, first: a.first, last: a.last, sport: a.sport, position: a.position, class: a.cls, home_town: a.home_town, height: a.height, origin_school: a.school_id ? schoolName(a.school_id) : a.juco_school! });
    }
    const res = resolve({ first: String(it.row.first), last: String(it.row.last), sport: String(it.row.sport), position: it.row.position as string, class: it.row.class as string, home_town: it.row.home_town as string | null, height: it.row.height as number, previous_school: it.row.previous_school as string | null }, cands);
    const id = idOf.get(it)!;
    if (res.decision === "merge") {
      linked.add(res.athlete_id!);
      links.push({ record_id: id, athlete_id: res.athlete_id!, method: "rule", score: res.ranked[0].score });
    } else if (res.decision === "review") reviews.push({ record_id: id, candidates: res.ranked });
  }

  const provider: ProviderRow[] = [];
  for (const p of plans.filter((x) => x.a.school_id && r.chance(0.8))) {
    const a = p.a;
    const alt = COMPAT.find(([x, y]) => x === a.position || y === a.position);
    provider.push({
      first: a.first, last: a.last, sport: a.sport,
      position: r.chance(0.08) && alt ? (alt[0] === a.position ? alt[1] : alt[0]) : a.position,
      height: r.chance(0.18) ? a.height + r.pick([-2, -1, 1, 2]) : a.height,
      agent: r.chance(0.5) ? (r.chance(0.12) ? r.pick(AGENTS) : a.agent_base) : null,
      home_state: r.chance(0.9) ? a.home_state : null,
    });
  }
  for (let i = 0; i < 45; i++) {
    const sport = r.pick(SPORTS) as Sport;
    const nm = mkName();
    provider.push({ first: nm.first, last: nm.last, sport, position: r.pick(POSITIONS[sport]).pos, height: r.int(68, 82), agent: r.chance(0.3) ? r.pick(AGENTS) : null, home_state: r.pick(Object.keys(STATES)) });
  }

  for (const a of athletes) {
    const seasons = Math.min(3, Math.max(a.juco_school ? 2 : 1, CLASS_YEARS[a.cls] - (a.redshirt ? 1 : 0)));
    for (let s = 0; s < seasons; s++) {
      const f = s === 0 ? 1 : r.f() * 0.35 + 0.55 - 0.05 * s;
      stats.push({ athlete_id: a.id, season: 2025 - s, source: a.juco_school && s > 0 ? "juco" : "roster", games: r.int(6, 13), stat_label: a.stat_label, stat_value: Math.max(1, Math.round(a.stat_value * f)) });
    }
  }
  const groupsByPos = new Map<string, AthleteRow[]>();
  for (const a of athletes) {
    const k = `${a.sport}|${a.position}`;
    if (!groupsByPos.has(k)) groupsByPos.set(k, []);
    groupsByPos.get(k)!.push(a);
  }
  for (const g of groupsByPos.values()) {
    g.sort((x, y) => y.stat_value - x.stat_value);
    g.forEach((a, i) => {
      const q = i / g.length;
      a.prod = q < 0.1 ? "Elite" : q < 0.35 ? "High" : q < 0.75 ? "Solid" : "Developing";
    });
  }
  return { athletes, events, records, links, reviews, truth, stats, provider };
}
