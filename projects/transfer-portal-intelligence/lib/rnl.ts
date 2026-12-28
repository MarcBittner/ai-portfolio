// Reads a coach's sentence about real players by rules, and lists the words it could not use.
import type { RFilters, RTeam } from "./real";
import type { SportKey } from "./ui";

export type Find = RFilters & { years?: number; started?: boolean };
export interface Parsed { f: Find; notes: string[]; unused: string[] }

const STATES: Record<string, string> = Object.fromEntries(("AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,DC District of Columbia,FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,RI Rhode Island,SC South Carolina,SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,WI Wisconsin,WY Wyoming").split(",").map((s) => [s.slice(0, 2), s.slice(3)]));
export const STATE_NAMES = STATES;

// words, positions, what to say when our data is coarser than the word
type Word = [RegExp, string[], string?];
const FOOTBALL: Word[] = [
  [/\b(left|right) (tackles?|guards?)\b/, ["OL"], "Our data says offensive line, not $&."],
  [/\b(offensive (tackles?|guards?|line(men|man)?)|o-?line(men|man)?|ol)\b/, ["OL"]],
  [/\bdefensive (tackles?|ends?)\b/, ["DL"], "Our data says defensive line, not $&."],
  [/\b(edge( rushers?)?|pass rushers?|nose (tackles?|guards?))\b/, ["DL"], "Our data says defensive line, not $&."],
  [/\b(defensive line(men|man)?|d-?line(men|man)?|dl)\b/, ["DL"]],
  [/\b(tackles?|guards?|centers?)\b/, ["OL"], "Our data says offensive line, not $&."],
  [/\bline(men|man)\b/, ["OL", "DL"], "Read linemen as both offensive and defensive line."],
  [/\b(quarterbacks?|qbs?)\b/, ["QB"]],
  [/\b(running ?backs?|rbs?|tail ?backs?)\b/, ["RB"]],
  [/\b((wide )?receivers?|wrs?|wide ?outs?)\b/, ["WR"]],
  [/\b(tight ?ends?)\b/, ["TE"]],
  [/\b(line ?backers?|lbs)\b/, ["LB"]],
  [/\b(corner ?backs?|corners?|cbs?)\b/, ["CB"]],
  [/\b(safet(y|ies))\b/, ["S"]],
  [/\b(defensive backs?|dbs?)\b/, ["CB", "S"]],
  [/\b(long snappers?)\b/, ["LS"]],
  [/\b(kickers?)\b/, ["K"]],
  [/\b(punters?)\b/, ["P"]],
];
const BASKETBALL: Word[] = [
  [/\b(point|shooting|combo) guards?\b/, ["G"], "Our data says guard, not $&."],
  [/\bguards?\b/, ["G"]],
  [/\b(small|power) forwards?\b/, ["F"], "Our data says forward, not $&."],
  [/\b(forwards?|wings?)\b/, ["F"]],
  [/\b(big (men|man)|bigs)\b/, ["F", "C"], "Read big men as forwards and centers."],
  [/\bcenters?\b/, ["C"]],
];
const CLASSES: [RegExp, string][] = [[/\bfresh(man|men)\b/, "FR"], [/\bsophomores?\b/, "SO"], [/\bjuniors?\b/, "JR"], [/\bseniors?\b/, "SR"], [/\b(grad(uate)?( students?| transfers?)?|grads)\b/, "GR"]];
const LEVEL_WORDS: [RegExp, string][] = [
  [/\b(power (four|4)|p4)\b/, "Power Four"], [/\b(group of (six|6|five|5)|g6|g5)\b/, "Group of Six"], [/\bfcs\b/, "FCS"],
  [/\bhigh[- ]majors?\b/, "High major"], [/\bmid[- ]majors?\b/, "Mid major"], [/\blow[- ]majors?\b/, "Low major"],
];
const CONF_ALIAS: [RegExp, string][] = [
  [/\bsec\b/, "SEC"], [/\bacc\b/, "ACC"], [/\bbig (ten|10)\b/, "Big Ten"], [/\bbig (12|twelve)\b/, "Big 12"], [/\bbig east\b/, "Big East"],
  [/\bpac[- ]?(12|twelve)\b/, "Pac-12"], [/\bsun belt\b/, "Sun Belt"], [/\bmountain west\b/, "Mountain West"],
  [/\bivy( league)?\b/, "Ivy"], [/\bwcc\b/, "WCC"], [/\b(atlantic 10|a-?10)\b/, "A-10"], [/\bswac\b/, "SWAC"], [/\bmeac\b/, "MEAC"],
];
const BY_SPORT_CONF: Record<SportKey, [RegExp, string][]> = {
  football: [[/\b(the american|american (athletic|conference))\b/, "American Athletic"], [/\b(mac|mid[- ]american)\b/, "Mid-American"], [/\b(cusa|conference usa|c-usa)\b/, "Conference USA"]],
  basketball: [[/\b(the american|american (athletic|conference))\b/, "American"], [/\b(mac|mid[- ]american)\b/, "MAC"], [/\b(cusa|conference usa|c-usa)\b/, "CUSA"]],
};
const HELD_BACK: [RegExp, string][] = [
  [/\b(injur\w*|healthy|health)\b/, "We hold nothing on injuries."],
  [/\b(gpa|grades|academics?)\b/, "We hold nothing on grades."],
  [/\b(nil|salary|pay|money|price|cheap|affordable)\b/, "We hold nothing on pay."],
  [/\b(agents?|represented)\b/, "We hold nothing on agents."],
  [/\b(film|speed|fast|forty|40[- ]yard|strength|athletic|talented|good|great|elite|pass protect\w*|blocking)\b/, "We do not grade real players, and hold no film or test times."],
];
const FILLER = new Set("a an the from in at of on for to and or with who whom is are was were be been has have had show me find list give get need needs we i our us my any all some best top available player players athlete athletes guy guys kid kids who's that this than still can could there please looking want someone somebody conference school college team state home portal transfer transfers year years season pounds pound lbs lb tall weigh weighing weighs".split(" "));

const feetIn = (a: string, b?: string) => Number(a) * 12 + Number(b ?? 0);
const HEIGHT = "([5-7])\\s*(?:'|’|-|ft\\.?|foot|feet)\\s*(1[01]|\\d)?\\s*(?:\"|”|in(?:ches)?)?";

export function parseReal(sentence: string, sport: SportKey, teams: Pick<RTeam, "id" | "name" | "conference">[] = []): Parsed {
  let text = ` ${sentence.slice(0, 300).toLowerCase()} `;
  const f: Find = {}, notes: string[] = [], unused: string[] = [];
  const eat = (re: RegExp, fn: (m: RegExpMatchArray) => void) => {
    const m = text.match(re);
    if (m) { fn(m); text = text.replace(re, " "); }
    return !!m;
  };
  const add = <K extends "pos" | "cls" | "level" | "state">(k: K, v: string) => { f[k] = Array.from(new Set([...(f[k] ?? []), v])); };

  for (const [re, note] of HELD_BACK) eat(re, () => notes.push(note));
  eat(new RegExp(`(?:under|below|shorter than|no taller than|at most)\\s+${HEIGHT}`), (m) => { f.height_max = feetIn(m[1], m[2]); });
  eat(new RegExp(`(?:over|above|at least|taller than)\\s+${HEIGHT}|${HEIGHT}\\s*(?:\\+|or taller|and up)`), (m) => { f.height_min = m[1] ? feetIn(m[1], m[2]) : feetIn(m[3], m[4]); });
  eat(/(?:under|below|lighter than|less than|at most)\s+(\d{3})\s*(?:pounds?|lbs?)?/, (m) => { f.weight_max = Number(m[1]); });
  eat(/(?:over|above|at least|more than|heavier than)\s+(\d{3})\s*\+?\s*(?:pounds?|lbs?)?|(\d{3})\s*(?:\+|(?:pounds?|lbs?)\s*(?:\+|or more|and up|plus))/, (m) => { f.weight_min = Number(m[1] ?? m[2]); });
  eat(new RegExp(`(?<![\\d])${HEIGHT}(?![\\d])`), (m) => { f.height_min = feetIn(m[1], m[2]); });
  eat(/(?:at least\s+)?\b(one|two|three|four|[1-4])\+?\s+(?:more\s+)?(?:years?|seasons?)(?:\s+of)?(?:\s+eligibility)?\s*(?:left|remaining|to play)?/, (m) => { f.years = { one: 1, two: 2, three: 3, four: 4 }[m[1]] ?? Number(m[1]); });
  eat(/\b(never (moved|transferred)( before)?|no (moves|transfers|previous transfers?)|first[- ]time(rs)?)\b/, () => { f.moves_max = 0; });
  eat(/\b(moved|transferred) (only )?once\b|\bone (move|transfer)\b/, () => { f.moves_min = 1; f.moves_max = 1; });
  eat(/\b(moved|transferred) (twice|two times)\b|\btwo (moves|transfers)\b/, () => { f.moves_min = 2; f.moves_max = 2; });
  eat(/\b(moved|transferred)( before)?\b/, () => { f.moves_min = 1; });
  eat(/\b(started (games )?(last|this) (season|year)|starters?|has started|with starts)\b/, () => { f.started = true; });
  eat(/\b(newest|latest|most recent(ly)?|recently( entered)?|just entered)\b/, () => { f.sort = "newest"; });
  eat(/\b(this week|last (7|seven) days|past week)\b/, () => { f.days = 7; f.sort = "newest"; });
  eat(/\b(today|since yesterday)\b/, () => { f.days = 1; f.sort = "newest"; });
  eat(/\b(available|uncommitted|unsigned|in the (transfer )?portal|reported( for the (transfer )?portal)?|still open|we can get|can we get|portal)\b/, () => { f.status = ["portal"]; });
  eat(/\b(rostered|on (a )?rosters?)\b/, () => { f.status = ["rostered"]; });
  eat(/\bheaviest\b/, () => { f.sort = "heaviest"; });
  eat(/\btallest\b/, () => { f.sort = "tallest"; });
  for (const [re, lv] of LEVEL_WORDS) eat(re, () => add("level", lv));
  for (const [re, c] of [...BY_SPORT_CONF[sport], ...CONF_ALIAS]) if (!f.conference) eat(re, () => { f.conference = c; });
  for (const c of new Set(teams.map((t) => t.conference ?? ""))) {
    if (c && !f.conference) eat(new RegExp(`\\b${c.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`), () => { f.conference = c; });
  }
  // Longest names first, so "Texas State" is not read as Texas. A name that is also a state is his home state unless "at" says otherwise.
  const stateNames = new Set(Object.values(STATES).map((s) => s.toLowerCase()));
  for (const t of [...teams].sort((a, b) => b.name.length - a.name.length)) {
    const n = t.name.toLowerCase();
    if (n.length < 3 || f.team) continue;
    const esc = n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    eat(new RegExp(stateNames.has(n) ? `\\b(?:at|university of) ${esc}(?![\\w&])` : `(?<![\\w&])${esc}(?![\\w&])`), () => { f.team = t.id; });
  }
  for (const [code, name] of Object.entries(STATES).sort((a, b) => b[1].length - a[1].length)) eat(new RegExp(`\\b${name.toLowerCase()}\\b`), () => add("state", code));
  for (const m of sentence.match(/\b[A-Z]{2}\b/g) ?? []) if (STATES[m] && eat(new RegExp(`\\b${m.toLowerCase()}\\b`), () => add("state", m))) continue;
  for (const [re, cl] of CLASSES) eat(re, () => add("cls", cl));
  for (const [re, pos, note] of sport === "football" ? FOOTBALL : BASKETBALL) {
    eat(re, (m) => {
      f.pos = Array.from(new Set([...(f.pos ?? []), ...pos]));
      if (note) notes.push(note.replace("$&", m[0].replace(/s$/, "")));
    });
  }
  for (const w of text.split(/[^a-z0-9'’\-]+/)) if (w && !FILLER.has(w) && !unused.includes(w)) unused.push(w);
  return { f, notes: Array.from(new Set(notes)), unused: unused.slice(0, 8) };
}
