/** Reads the three tables. A faulty cell is named with its table and line. */
import type { Effect } from "./delivery";
import { type Item, MAX_EFFECTS, MAX_ITEMS, type Member, type Quarter, SKILLS, type Skill } from "./plan";

export class BadTable extends Error {}

/** CSV or cells copied from a spreadsheet, with quotes. Returns each filled row with its line number. */
export function rows(title: string, text: string): { line: number; cells: string[] }[] {
  const tab = text.split("\n", 1)[0].includes("\t");
  const out: { line: number; cells: string[] }[] = [];
  let cell = "", cells: string[] = [], quoted = false, line = 1, start = 1;
  const endRow = () => { cells.push(cell.trim()); cell = ""; if (cells.some(Boolean)) out.push({ line: start, cells }); cells = []; };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (c === '"') quoted = false;
      else { cell += c; if (c === "\n") line++; }
    } else if (c === '"' && !cell.trim()) { quoted = true; cell = ""; }
    else if (c === (tab ? "\t" : ",")) { cells.push(cell.trim()); cell = ""; }
    else if (c === "\n") { endRow(); start = ++line; }
    else if (c !== "\r") cell += c;
  }
  if (quoted) throw new BadTable(`${title}, line ${start}: a quote is opened and not closed.`);
  endRow();
  if (!out.length) throw new BadTable(`${title}: the table is empty.`);
  return out;
}

function table(title: string, text: string, columns: string[]) {
  const [head, ...rest] = rows(title, text);
  const names = head.cells.map((c) => c.toLowerCase());
  const lacks = columns.find((c) => !names.includes(c));
  if (lacks) throw new BadTable(`${title}, line ${head.line}: the column "${lacks}" is missing. Needed: ${columns.join(", ")}.`);
  return rest.map(({ line, cells }) => {
    if (cells.length > names.length) throw new BadTable(`${title}, line ${line}: ${cells.length} cells, but the head has ${names.length}.`);
    return { line, get: (c: string) => cells[names.indexOf(c)] ?? "" };
  });
}

function number(title: string, line: number, column: string, cell: string, least: number, most: number): number {
  const n = Number(cell);
  if (cell === "" || !Number.isFinite(n)) throw new BadTable(`${title}, line ${line}: "${cell.slice(0, 30)}" in ${column} is not a number.`);
  if (n < least || n > most) throw new BadTable(`${title}, line ${line}: ${column} must lie between ${least} and ${most}, not ${n}.`);
  return n;
}

const RANGE: Record<string, [number, number]> = {
  "people of the largest customer": [1, 5e6], "people in a storm that hits several customers": [1, 2e7], "routine messages waiting at noon": [0, 1e8],
  "recipients looked up per second": [1, 1e6], "texts per second": [1, 1e6], "calls per second": [1, 1e6], "push messages per second": [1, 1e6],
  "share with a mobile number": [0, 100], "share with the app": [0, 100], "share with a landline": [0, 100],
  "second provider: texts per second": [1, 1e6], "seconds until somebody switches by hand": [0, 3600], "seconds until the system switches": [0, 3600],
  "capacity left after losing a zone": [1, 100], "contractor: weeks of work this quarter": [0, 13], "contractor: cost this quarter": [0, 1e4],
  "new hire: weeks of work this quarter": [0, 13], "new hire: cost this quarter": [0, 1e4],
};
const EFFECTS: Record<string, [number, number]> = {
  lookup: [1, 1e6], sms: [1, 1e6], push: [1, 1e6], voice: [1, 1e6], secondRate: [1, 1e6], lane: [1, 1], second: [1, 1], watch: [1, 1], spare: [1, 1],
};

function effect(line: number, cell: string): Effect {
  const out: Record<string, number> = {};
  for (const part of cell.split(";").map((x) => x.trim()).filter(Boolean)) {
    const [key, value = ""] = part.split("=").map((x) => x.trim());
    if (!Object.hasOwn(EFFECTS, key)) throw new BadTable(`Work, line ${line}: "${key.slice(0, 30)}" is no known effect. Known: ${Object.keys(EFFECTS).join(", ")}.`);
    out[key] = number("Work", line, `effect ${key}`, value, ...EFFECTS[key]);
  }
  return out;
}

export function readQuarter(settings: string, work: string, team: string): Quarter {
  const s: Record<string, number> = {};
  for (const r of table("Settings", settings, ["setting", "value"])) {
    const key = r.get("setting").toLowerCase();
    if (!Object.hasOwn(RANGE, key)) throw new BadTable(`Settings, line ${r.line}: "${key.slice(0, 40)}" is no known setting.`);
    s[key] = number("Settings", r.line, key, r.get("value"), ...RANGE[key]);
  }
  const absent = Object.keys(RANGE).find((k) => !(k in s));
  if (absent) throw new BadTable(`Settings: "${absent}" is missing.`);

  const items: Item[] = table("Work", work, ["id", "work", "revenue", "signed", ...SKILLS, "cost", "effect"]).map((r) => {
    const id = r.get("id").slice(0, 20), signed = r.get("signed").toLowerCase();
    if (!id) throw new BadTable(`Work, line ${r.line}: the id is empty.`);
    if (!["yes", "no", ""].includes(signed)) throw new BadTable(`Work, line ${r.line}: signed must be yes or no, not "${signed.slice(0, 30)}".`);
    const n = (c: string, most: number) => number("Work", r.line, c, r.get(c) || "0", 0, most);
    return {
      id, name: r.get("work").slice(0, 80) || id, value: n("revenue", 1e6), signed: signed === "yes", cost: n("cost", 1e6),
      weeks: { backend: n("backend", 500), cloud: n("cloud", 500), mobile: n("mobile", 500), qa: n("qa", 500) }, effect: effect(r.line, r.get("effect")),
    };
  });
  const twice = items.find((i, k) => items.findIndex((x) => x.id === i.id) !== k);
  if (twice) throw new BadTable(`Work: the id ${twice.id} is there twice.`);
  if (!items.length || items.length > MAX_ITEMS) throw new BadTable(`Work: ${items.length} rows. The planner takes 1 to ${MAX_ITEMS}, because it tries all combinations.`);

  const works = items.filter((i) => Object.keys(i.effect).length > 0).length;
  if (works > MAX_EFFECTS) throw new BadTable(`Work: ${works} rows have an effect. The planner takes ${MAX_EFFECTS}, because it plays each combination on each bad day.`);

  const members: Member[] = table("Team", team, ["name", "skill", "weeks"]).map((r) => {
    const skill = r.get("skill").toLowerCase() as Skill;
    if (!SKILLS.includes(skill)) throw new BadTable(`Team, line ${r.line}: skill must be ${SKILLS.join(", ")}, not "${skill.slice(0, 30)}".`);
    return { name: r.get("name").slice(0, 40) || "?", skill, weeks: number("Team", r.line, "weeks", r.get("weeks"), 0, 13) };
  });
  if (!members.length || members.length > 100) throw new BadTable(`Team: ${members.length} rows. The planner takes 1 to 100.`);

  const people = s["people of the largest customer"];
  const storm = s["people in a storm that hits several customers"];
  const calm = { people, routine: 0, smsDown: false, zoneLost: false };
  return {
    items, team: members, share: 90, minutes: 5, support: 25,
    platform: {
      lookup: s["recipients looked up per second"], sms: s["texts per second"], push: s["push messages per second"], voice: s["calls per second"],
      smsShare: s["share with a mobile number"] / 100, pushShare: s["share with the app"] / 100, voiceShare: s["share with a landline"] / 100,
      lane: 0, second: 0, watch: 0, spare: 0, secondRate: s["second provider: texts per second"],
      manualSwitch: s["seconds until somebody switches by hand"], watchSwitch: s["seconds until the system switches"],
      zoneShare: s["capacity left after losing a zone"] / 100,
    },
    days: [
      { ...calm, id: "calm", name: "An ordinary day" },
      { ...calm, id: "noon", name: "A warning at noon, behind the newsletters", routine: s["routine messages waiting at noon"] },
      { ...calm, id: "storm", name: "One storm, several customers at once", people: storm },
      { ...calm, id: "down", name: "The text provider is down", smsDown: true },
      { ...calm, id: "zone", name: "A cloud zone is lost", zoneLost: true },
    ],
    contractorWeeks: s["contractor: weeks of work this quarter"], contractorCost: s["contractor: cost this quarter"],
    hireWeeks: s["new hire: weeks of work this quarter"], hireCost: s["new hire: cost this quarter"],
  };
}
