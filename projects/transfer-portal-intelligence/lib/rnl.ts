// Reads a coach's sentence about real players by rules, and lists the words it could not use.
import type { RFilters, RTeam } from "./real";
import { WINDOWS } from "./law";
import type { SportKey } from "./ui";

/** `starts`: games started at least. `who`: a name. `like`: the id of a player whose years left count, and who is left out himself. */
export type Find = RFilters & { years?: number; started?: boolean; starts?: number; who?: string; like?: string };
export interface Person { id: string; sport: SportKey; name: string; last: string; pos: string | null; cls: string | null; height: number | null; weight: number | null; team_id: string }
export interface Parsed {
  f: Find; notes: string[]; unused: string[];
  /** The school was read where a home state has the same name. */
  instead?: { state: string; name: string; loose?: boolean };
  who?: { text: string; how: "full" | "close" | "last" | "none"; other: (Person & { school: string })[] };
  likeName?: string;
}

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
const NO = "(?:(?:no|not|without|never) )?";
const held = (words: string, note: (word: string) => string): [RegExp, (word: string) => string] => [new RegExp(`\\b${NO}(?:${words})\\b`), note];
const HELD_BACK = [
  held("injur\\w*|healthy|health", () => "We hold nothing on injuries."),
  held("gpa|grades|academics?", () => "We hold nothing on grades."),
  held("nil|salary|pay|money|price|cheap|affordable", () => "We hold nothing on pay."),
  held("agents?|represented", () => "We hold nothing on agents."),
  held("(?:left|right)[- ](?:footed|handed)", (w) => `We don't know which foot or hand he uses, so "${w}" is not used.`),
  held("(?:five|four|three|two|[2-5])[- ]stars?|blue[- ]chip|highly (?:rated|ranked)|top[- ]rated", (w) => `We hold no recruiting ratings, so "${w}" is not used.`),
  held("speed|speedy|fast|faster|fastest|quick|forty|40[- ]yard(?: dash)?", (w) => `We hold no speeds or test times, so "${w}" is not used.`),
  held("film|strength|athletic|pass protect\\w*|blocking", (w) => `We hold no film or test results, so "${w}" is not used.`),
  held("talented|good|great|elite", (w) => `We do not grade real players, so "${w}" is not used.`),
  held("ages?|young|younger|older|years? old", (w) => `Ages are not in our data, so "${w}" is not used. Ask for a class, such as freshmen.`),
  held("juco|junior colleges?", (w) => `This search does not go by "${w}".`),
];
/** What a sentence has to ask for before "started" or "experienced" counts. */
export const ENOUGH_STARTS = 6;
const PLAYED = /\b(start(?:ed|er|ers|ing)(?: games?| experience)?(?: (?:last|this) (?:season|year))?|(?:with|has|have) starts|(?:game |playing )?experienced?|veterans?|play(?:ed|s) (?:a lot|often|every game)|lots? of (?:playing time|snaps|games)|(?:can |could )?(?:play|start|contribute|help) (?:right away|immediately|at once|now)|right away|immediately|proven)\b/;
const NUMBERS = /\b(?:(?:most|\d[\d,]*\+?|leading in|leads in) )(?:career )?(tackles)\b|\b(?:(?:most|more than|over|at least|with|leading in|leads in) )*(?:\d[\d,]*\+? )?(?:career |passing |rushing |receiving )*(sacks|yards|touchdowns|tds|catches|receptions|interceptions|points|rebounds|assists|steals)(?: a game)?\b/;
const FILLER = new Set("a an the from in at of on for to and or with who whom is are was were be been has have had show me find list give get need needs we i our us my any all some best top available player players athlete athletes guy guys kid kids who's that this than still can could there please looking want someone somebody conference school college team state home portal roster rosters enter enters entered entering report reports reported former currently now really very also but he his him they play plays about just another like other one ones out leave position positions game games portal transfer transfers year years season pounds pound lbs lb tall weigh weighing weighs".split(" "));

const feetIn = (a: string, b?: string) => Number(a) * 12 + Number(b ?? 0);
const HEIGHT = "([5-7])\\s*(?:'|’|-|ft\\.?|foot|feet)\\s*(1[01]|\\d)?\\s*(?:\"|”|in(?:ches)?)?";

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const AT = "(?:at|leav(?:e|es|ing)|left|exiting|departing|out of|play(?:s|ed|ing)? for|transferr(?:ed|ing) from|coming from)";
const HOME = "(?:home ?states?(?: of| is| in)?|(?:in |from )?the state of|state of|hometown in|born in|raised in|natives? of|(?:kids|recruits) from|in)";
const NOT_ALONE = "(?!\\s+(?:state|tech|a&m|southern|atlantic|international|central|valley)\\b)(?![\\w&])";

export function parseReal(sentence: string, sport: SportKey, teams: Pick<RTeam, "id" | "name" | "conference">[] = []): Parsed {
  let text = ` ${sentence.slice(0, 300).toLowerCase()} `;
  const f: Find = {}, notes: string[] = [], unused: string[] = [];
  let instead: Parsed["instead"];
  const eat = (re: RegExp, fn: (m: RegExpMatchArray) => void) => {
    const m = text.match(re);
    if (m) { fn(m); text = text.replace(re, " "); }
    return !!m;
  };
  const add = <K extends "pos" | "cls" | "level" | "state">(k: K, v: string) => { f[k] = Array.from(new Set([...(f[k] ?? []), v])); };

  for (const [re, note] of HELD_BACK) eat(re, (m) => notes.push(note(m[0].trim())));
  eat(/\btop \d+\b/, () => {});
  eat(/\bbetween (\d{3}) and (\d{3})(?: ?(?:pounds?|lbs?))?|\b(\d{3}) ?(?:to|-) ?(\d{3})(?: ?(?:pounds?|lbs?))?/, (m) => { f.weight_min = Number(m[1] ?? m[3]); f.weight_max = Number(m[2] ?? m[4]); });
  eat(new RegExp(`(?:under|below|shorter than|(?:no|not) taller than|at most)\\s+${HEIGHT}`), (m) => { f.height_max = feetIn(m[1], m[2]); });
  eat(new RegExp(`(?:over|above|at least|taller than)\\s+${HEIGHT}|${HEIGHT}\\s*(?:\\+|or taller|and up)`), (m) => { f.height_min = m[1] ? feetIn(m[1], m[2]) : feetIn(m[3], m[4]); });
  eat(/(?:under|below|lighter than|less than|(?:no|not) (?:more|heavier) than|at most)\s+(\d{3})\s*(?:pounds?|lbs?)?/, (m) => { f.weight_max = Number(m[1]); });
  eat(/(?:over|above|at least|more than|heavier than)\s+(\d{3})\s*\+?\s*(?:pounds?|lbs?)?|(\d{3})\s*(?:\+|(?:pounds?|lbs?)\s*(?:\+|or more|and up|plus))/, (m) => { f.weight_min = Number(m[1] ?? m[2]); });
  eat(new RegExp(`(?<![\\d])${HEIGHT}(?![\\d])`), (m) => { f.height_min = feetIn(m[1], m[2]); });
  eat(/(?:at least\s+)?\b(one|two|three|four|[1-4])\+?\s+(?:more\s+)?(?:years?|seasons?)(?:\s+of)?(?:\s+eligibility)?\s*(?:left|remaining|to play)?/, (m) => { f.years = { one: 1, two: 2, three: 3, four: 4 }[m[1]] ?? Number(m[1]); });
  eat(/\b((never|not|hasn't|haven't|hasn’t|haven’t)( yet)? (moved|transferred)( before)?|no (moves|transfers|previous transfers?)|first[- ]time(rs)?)\b/, () => { f.moves_max = 0; });
  eat(/\b(moved|transferred) (only )?once\b|\bone (move|transfer)\b/, () => { f.moves_min = 1; f.moves_max = 1; });
  eat(/\b(moved|transferred) (twice|two times)\b|\btwo (moves|transfers)\b/, () => { f.moves_min = 2; f.moves_max = 2; });
  eat(/\b(moved|transferred)( before)?\b/, () => { f.moves_min = 1; });
  eat(/\b(never started|no starts|not started|without (?:a )?starts?)\b/, (m) => notes.push(`We can't leave players out yet, so "${m[0]}" is not used.`));
  eat(/\b(?:at least |over )?(\d{1,2})\+? (?:or more )?(?:starts|games started)\b|\bstarted (?:at least )?(\d{1,2})\+?(?: or more)? games?(?: or more)?\b/, (m) => { f.starts = Number(m[1] ?? m[2]); });
  while (eat(PLAYED, () => { f.starts ??= ENOUGH_STARTS; }));
  eat(/\b(newest|latest|most recent(ly)?|recently( entered)?|just entered)\b/, () => { f.sort = "newest"; });
  eat(/\b(this week|last (7|seven) days|past week)\b/, () => { f.days = 7; f.sort = "newest"; });
  eat(/\b(today|since yesterday)\b/, () => { f.days = 1; f.sort = "newest"; });
  eat(/\b(rostered|(?:still )?(?:on|in) (?:(?:a|the|their|his|our) )?rosters?|not in the (?:transfer )?portal|roster players?)\b/, () => { f.status = ["rostered"]; });
  eat(/\b(available|uncommitted|unsigned|in the (transfer )?portal|reported( for the (transfer )?portal)?|still open|we can get|can we get|portal)\b/, () => { f.status = ["portal"]; });
  eat(/\bheaviest\b/, () => { f.sort = "heaviest"; });
  eat(/\btallest\b/, () => { f.sort = "tallest"; });
  eat(/\b(?:not|except|excluding|besides)\b(?:\s+[^\s,]+){1,3}/, (m) => notes.push(`We can't leave players out yet, so "${m[0].trim()}" is not used.`));
  for (const [re, lv] of LEVEL_WORDS) eat(re, () => add("level", lv));
  for (const [re, c] of [...BY_SPORT_CONF[sport], ...CONF_ALIAS]) if (!f.conference) eat(re, () => { f.conference = c; });
  for (const c of new Set(teams.map((t) => t.conference ?? ""))) {
    if (c && !f.conference) eat(new RegExp(`\\b${c.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`), () => { f.conference = c; });
  }
  // Longest names first, so "Texas State" is not read as Texas. Where a school and a state share the name, "from Texas" is the school, and the page offers the state.
  const leaving = /\b(leaving|departing|exiting)\b/.test(text);
  const byName = Object.entries(STATES).map(([code, name]) => [code, name.toLowerCase()]).sort((a, b) => b[1].length - a[1].length);
  const stateOf = new Map(byName.map(([code, name]) => [name, code]));
  for (const [code, n] of byName) eat(new RegExp(`\\b(?:${HOME} ${n}${NOT_ALONE}|${n} (?:natives?|kids|recruits|high schools?))\\b`), () => add("state", code));
  const schools = [...teams].filter((t) => t.name.length > 2).sort((a, b) => b.name.length - a.name.length);
  for (const t of schools) {
    const n = t.name.toLowerCase(), strong = `${AT} (?:the )?(?:university of )?`;
    eat(new RegExp(stateOf.has(n) ? `\\b(?:${strong}|(?:from )?(?:the )?university of )${esc(n)}(?![\\w&])` : `(?<![\\w&])(?:${strong}|from )?${esc(n)}(?![\\w&])`), () => {
      if (f.team) return void notes.push(`One school at a time, so ${t.name} is not used.`);
      f.team = t.id;
      if (stateOf.has(n)) instead = { state: stateOf.get(n)!, name: t.name };
    });
  }
  const alone = f.team || f.state ? [] : schools.filter((t) => stateOf.has(t.name.toLowerCase()) && new RegExp(`\\b${esc(t.name.toLowerCase())}${NOT_ALONE}`).test(text.replace(/\bwest virginia\b/, t.name === "Virginia" ? "" : "$&")));
  if (alone.length === 1) {
    const n = alone[0].name.toLowerCase();
    eat(new RegExp(`\\b(?:from )?${esc(n)}${NOT_ALONE}`), () => { f.team = alone[0].id; instead = { state: stateOf.get(n)!, name: alone[0].name, loose: true }; });
  }
  if (f.team) for (const t of schools) if (stateOf.has(t.name.toLowerCase())) eat(new RegExp(`\\b(?:or|and) (?:at |from )?${esc(t.name.toLowerCase())}${NOT_ALONE}`), () => notes.push(`One school at a time, so ${t.name} is not used.`));
  for (const [code, n] of byName) eat(new RegExp(`\\b(?:from )?${n}\\b`), () => add("state", code));
  if (leaving) {
    text = text.replace(/\b(leaving|departing|exiting)\b/g, " ");
    if (sport === "football") f.status ??= ["portal"];
    else notes.push(`Nobody is reported as leaving in basketball today. The next window is ${WINDOWS.basketball.text}. These players are on rosters.`);
  }
  for (const m of sentence.match(/\b[A-Z]{2}\b/g) ?? []) if (STATES[m] && eat(new RegExp(`\\b${m.toLowerCase()}\\b`), () => add("state", m))) continue;
  for (const [re, cl] of CLASSES) eat(re, () => add("cls", cl));
  eat(NUMBERS, (m) => notes.push(`This search does not go by ${m[1] ?? m[2]}. Open a player to see his numbers.`));
  for (const [re, pos, note] of sport === "football" ? FOOTBALL : BASKETBALL) {
    eat(re, (m) => {
      f.pos = Array.from(new Set([...(f.pos ?? []), ...pos]));
      if (note) notes.push(note.replace("$&", m[0].replace(/s$/, "")));
    });
  }
  const order = (re: RegExp, sort: "tallest" | "heaviest") => { while (eat(re, (m) => { if (f.sort && f.sort !== sort) notes.push(`One order at a time, so "${m[0]}" is not used.`); else f.sort = sort; })); };
  order(/\b(big|bigger|biggest|heavy|huge|large|massive)\b/, "heaviest");
  if (!f.height_min && !f.height_max) order(/\b(tall|lengthy|long)\b/, "tallest");
  if (sport === "football" && f.starts && f.cls?.join() === "FR") {
    delete f.starts;
    notes.push("Starts of 2026 are not in our source, so a freshman's playing time is not used.");
  }
  for (const w of text.split(/[^a-z0-9'’\-]+/)) if (/[a-z0-9]/.test(w) && w !== sport && !FILLER.has(w) && !unused.includes(w)) unused.push(w);
  return { f, notes: Array.from(new Set(notes)), unused: unused.slice(0, 8), instead };
}

/** A name without accents, dots, apostrophes and "Jr.", for comparing. */
export const nameKey = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f'’.]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").replace(/ (jr|sr|ii|iii|iv|v)$/, "").trim();
export const bareName = (s: string) => s.replace(/,?\s+(Jr\.?|Sr\.?|II|III|IV|V)$/, "");
/** True for the whole name, and for the last name alone. */
export function fitsName(full: string, who: string): boolean {
  const a = nameKey(full), b = nameKey(who), parts = a.split(" ");
  return a === b || parts.slice(1).join(" ") === b || parts[parts.length - 1] === b;
}

const NAME = "[\\p{L}][\\p{L}'’.\\-]*";
/** Where a name may stand in the sentence: after "like", as two capitalized words, or as the whole question. */
export function nameSpots(sentence: string, p: Parsed): { like: string[]; phrase: string; inside: string[]; whole: string; bare: boolean } {
  const t = sentence.slice(0, 300).replace(/[?!]+/g, " ").replace(/['’]s\b/g, "").replace(/\s+/g, " ").trim();
  const m = t.match(new RegExp(`\\b(?:like|similar to|comparable to|another|the next)\\s+(${NAME}(?:\\s+${NAME}){0,2})(?=(.?))`, "iu"));
  const after = m ? m[1].split(" ") : [];
  const like = !m || FILLER.has(after[0].toLowerCase()) ? [] : after.map((_, i) => after.slice(0, after.length - i)).filter((w) => w.length > 1 || /^\p{Lu}/u.test(w[0]) || t.endsWith(` ${w[0]}`)).map((w) => w.join(" "));
  const inside: string[] = [];
  for (const run of t.match(/\p{Lu}[\p{L}'’.\-]+(?: \p{Lu}[\p{L}'’.\-]+)+/gu) ?? []) {
    const w = run.split(" ");
    for (const n of [3, 2]) for (let i = 0; i + n <= w.length; i++) inside.push(w.slice(i, i + n).join(" "));
  }
  const whole = t.replace(/^(?:who is|who|where is|is|show me|find me|find|search for|look up|tell me about|pull up|open|stats (?:for|on)|player)\s+/i, "").replace(/\s+(?:still )?(?:(?:in|on) the (?:transfer )?(?:portal|roster)|stats|available|page|profile)$/i, "").trim();
  const words = whole.split(" ").length, plain = new RegExp(`^${NAME}(?: ${NAME}){0,3}$`, "u").test(whole), bare = whole === t;
  return { like, phrase: m?.[0] ?? "", inside: inside.slice(0, 8), whole: plain && (words > 1 ? p.unused.length > 0 : !Object.keys(p.f).length && ((bare && !p.notes.length) || /^\p{Lu}/u.test(whole))) ? whole : "", bare };
}
