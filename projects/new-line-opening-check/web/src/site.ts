export type List = "doors" | "network";
export type Person = { name: string; cleared: string[]; work: string[] };
export type Way = { id: string; list: List; name: string; from: string; to: string; who: string[]; uses: number; needs: string[] };
export type Fix = { name: string; closes: string[]; keeps: string[]; owner: string; days: number; once: number; weekly: number; seconds: number; controls: string };
export type Site = { people: Person[]; things: string[]; ways: Way[]; fixes: Fix[] };
export const START = "Outside";
const LIMIT = { people: 14, things: 8, ways: 90, fixes: 24 };
const COLUMNS = { people: 3, things: 1, ways: 8, fixes: 9 };
type Part = keyof typeof LIMIT;
/** The columns that hold one name each. The other columns hold lists or numbers. */
const NAMES: Record<Part, number[]> = { people: [0], things: [0], ways: [0, 2, 3, 4], fixes: [0, 3, 8] };

/** Reads the site text: four parts, one line per entry, columns parted by "|", names in a column by ";". */
export function readSite(text: string): { site: Site | null; problems: string[] } {
  const problems: string[] = [], at: Record<Part, { line: number; cells: string[] }[]> = { people: [], things: [], ways: [], fixes: [] };
  const say = (line: number, what: string) => problems.push(`Line ${line}: ${what}`);
  let part: Part | null = null;
  text.split(/\r?\n/).forEach((raw, i) => {
    const l = raw.trim();
    if (!l || l.startsWith("#")) return;
    const head = /^\[(\w+)\]$/.exec(l)?.[1].toLowerCase();
    if (head) { if (head in LIMIT) part = head as Part; else { say(i + 1, `[${head.slice(0, 30)}] is not a part of the site text.`); part = null; } return; }
    if (!part) { if (!problems.length) say(i + 1, "stands before the first part. The parts are [people], [things], [ways] and [fixes]."); return; }
    const cells = l.split("|").map((c) => c.trim()), named = NAMES[part].map((k) => cells[k] ?? "");
    if (cells.length !== COLUMNS[part]) say(i + 1, `needs ${COLUMNS[part]} columns, has ${cells.length}.`);
    else if (!cells[0]) say(i + 1, "the first column is empty.");
    else if (named.some((c) => c.length > 90)) say(i + 1, "a name is longer than 90 characters.");
    else if (part !== "fixes" && NAMES[part].some((k) => k !== 2 && cells[k].includes(";"))) say(i + 1, `a name cannot contain ";", which parts the names in a list.`);
    else if (part === "things" && cells[0] === START) say(i + 1, `"${START}" is where each route starts, so it cannot be protected.`);
    else at[part].push({ line: i + 1, cells });
  });
  for (const p of Object.keys(LIMIT) as Part[]) {
    if (p !== "fixes" && !at[p].length && !problems.length) problems.push(`The part [${p}] is missing or empty. The text needs [people], [things], [ways] and [fixes].`);
    if (at[p].length > LIMIT[p]) problems.push(`[${p}] has ${at[p].length} lines. This page takes up to ${LIMIT[p]}.`);
  }
  if (problems.length) return { site: null, problems };

  const names = (c: string) => (c === "-" ? [] : [...new Set(c.split(";").map((x) => x.trim()).filter(Boolean))]);
  const once = (rows: { line: number; cells: string[] }[]) => { const seen = new Set<string>(); for (const r of rows) { if (seen.has(r.cells[0])) say(r.line, `"${r.cells[0]}" is used twice.`); seen.add(r.cells[0]); } return seen; };
  const people = once(at.people), things = once(at.things), ids = once(at.ways);
  once(at.fixes);
  const places = new Set([START, ...at.ways.map((w) => w.cells[4])]);
  const known = (line: number, c: string, set: Set<string>, wrong: (x: string) => string) => names(c).filter((x) => set.has(x) || (say(line, wrong(x)), false));
  const place = (x: string) => `nothing leads to "${x}". Check the spelling against [ways].`;
  const who = (line: number, c: string) => (c.toLowerCase() === "anyone" ? [...people] : known(line, c, people, (x) => `"${x}" is not in [people].`));
  const number = (line: number, c: string, what: string, max: number) => {
    const n = c === "-" ? 0 : /^\$?\d[\d,]*(\.\d+)?$/.test(c) ? Number(c.replace(/[$,]/g, "")) : NaN;
    if (!(n <= max)) say(line, `"${c}" is not a number of ${what} from 0 to ${max.toLocaleString("en-US")}.`);
    return n;
  };
  const site: Site = {
    people: at.people.map(({ line, cells: c }) => ({ name: c[0], cleared: known(line, c[1], things, (x) => `"${x}" is not in [things].`), work: known(line, c[2], places, place) })),
    things: [...things],
    ways: at.ways.map(({ line, cells: c }) => {
      if (c[1] !== "doors" && c[1] !== "network") say(line, `"${c[1]}" must be doors or network.`);
      return { id: c[0], list: c[1] as List, name: c[2], from: known(line, c[3], places, place)[0] ?? "", to: c[4], who: who(line, c[5]), uses: number(line, c[6], "uses in a shift", 100000), needs: known(line, c[7], places, place) };
    }),
    fixes: at.fixes.map(({ line, cells: c }) => ({
      name: c[0], closes: known(line, c[1], ids, (x) => `there is no way "${x}" in [ways].`), keeps: c[2] === "-" ? [] : who(line, c[2]), owner: c[3],
      days: number(line, c[4], "days", 730), once: number(line, c[5], "dollars", 1e8), weekly: number(line, c[6], "dollars", 1e7), seconds: number(line, c[7], "seconds", 86400), controls: c[8] === "-" ? "" : c[8],
    })),
  };
  at.ways.forEach(({ line, cells: c }) => { if (!c[3] || !c[4] || names(c[3]).length > 1) say(line, "needs one place to come from and one to go to."); });
  at.things.forEach(({ line, cells: c }) => { if (!places.has(c[0])) say(line, place(c[0])); });
  return problems.length ? { site: null, problems } : { site, problems };
}

export function writeSite(s: Site): string {
  const list = (x: string[]) => x.join("; ") || "-", who = (x: string[]) => (x.length === s.people.length ? "anyone" : list(x));
  return ["# People | cleared for | must still reach for their work", "[people]", ...s.people.map((p) => [p.name, list(p.cleared), list(p.work)].join(" | ")),
    "", "# What must be protected", "[things]", ...s.things,
    "", "# Id | doors or network | name | from | to | who | uses in a shift | also needs", "[ways]", ...s.ways.map((w) => [w.id, w.list, w.name, w.from, w.to, who(w.who), w.uses, list(w.needs)].join(" | ")),
    "", "# Name | closes | still lets through | owner | days until in place | $ once | $ a week | seconds added to each use | NIST SP 800-171 r2", "[fixes]",
    ...s.fixes.map((f) => [f.name, list(f.closes), who(f.keeps), f.owner, f.days, f.once, f.weekly, f.seconds, f.controls || "-"].join(" | "))].join("\n");
}
