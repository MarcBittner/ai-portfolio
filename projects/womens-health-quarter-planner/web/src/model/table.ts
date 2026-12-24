import { DESKS, type Desk, type Launch, type Quarter, type Team } from "./types";

export type Sheets = { launches: string; teams: string; desks: string };
export const MAX = { launches: 20, teams: 8 };

const LAUNCH_HEAD = [
  "launch", "team", "must ship", "health weeks", "ordinary weeks", "science hours", "clinical hours", "privacy hours",
  "regulatory hours", "needs", "wording", "narrower wording", "narrower keeps %", "ruling", "outcome", "reach",
  "planned lift", "worth lift", "beta members", "beta helped", "control members", "control helped",
];
const TEAM_HEAD = ["team", "engineers", "live support", "smallest", "finished before", "finished with agents", "failed % before", "failed % with agents"];

const cell = (v: string | number) => (/[",\n\t]/.test(String(v)) ? `"${String(v).replaceAll('"', '""')}"` : String(v));
const sheet = (head: string[], rows: (string | number)[][]) => [head, ...rows].map((r) => r.map(cell).join(",")).join("\n");

export function toText(q: Quarter): Sheets {
  return {
    launches: sheet(LAUNCH_HEAD, q.launches.map((l) => [
      l.name, l.team, l.must ? "yes" : "no", l.healthWeeks, l.ordinaryWeeks, ...DESKS.map((d) => l.review[d]),
      q.launches.find((x) => x.id === l.needs)?.name ?? l.needs, l.claim, l.narrowClaim, l.narrowKeeps, l.ruling, l.outcome, l.reach, l.plannedLift, l.worthLift,
      ...(l.beta ? [l.beta.members, l.beta.helped, l.beta.controlMembers, l.beta.controlHelped] : ["", "", "", ""]),
    ])),
    teams: sheet(TEAM_HEAD, q.teams.map((t) => [t.id, t.engineers, t.live, t.smallest, t.finishedBefore, t.finishedWith, t.failedBefore, t.failedWith])),
    desks: sheet(["desk", "hours a week"], DESKS.map((d) => [d, q.hours[d]])),
  };
}

type Line = { line: number; cells: string[] };

function split(text: string): Line[] {
  const sep = text.split("\n", 1)[0].includes("\t") ? "\t" : ",";
  const out: Line[] = [];
  let cells: string[] = [];
  let cur = "";
  let quoted = false;
  let line = 1;
  let start = 1;
  const end = () => {
    cells.push(cur.trim());
    if (cells.some(Boolean)) out.push({ line: start, cells });
    cells = [];
    cur = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n") line++;
    if (quoted) {
      if (c !== '"') cur += c;
      else if (text[i + 1] === '"') { cur += '"'; i++; } else quoted = false;
    } else if (c === '"' && !cur.trim()) { quoted = true; cur = ""; }
    else if (c === sep) { cells.push(cur.trim()); cur = ""; }
    else if (c === "\n") { end(); start = line; }
    else if (c !== "\r") cur += c;
  }
  end();
  return out;
}

class Reader {
  constructor(private title: string, private errors: string[]) {}

  rows(text: string, head: string[]) {
    const [first, ...rest] = split(text);
    if (!first || !rest.length) {
      this.errors.push(`${this.title}: empty, or only one line. It needs a header line and at least one row under it.`);
      return [];
    }
    const at = head.map((h) => first.cells.findIndex((c) => c.toLowerCase() === h));
    const missing = head.filter((_, i) => at[i] < 0);
    if (missing.length) {
      this.errors.push(`${this.title}: missing column ${missing.map((m) => `"${m}"`).join(", ")}.`);
      return [];
    }
    return rest.map(({ line, cells }) => {
      const say = (m: string) => { this.errors.push(`${this.title}, line ${line}: ${m}`); };
      const text = (h: string, max = 300) => {
        const v = cells[at[head.indexOf(h)]] ?? "";
        if (v.length > max) say(`${h} is longer than ${max} characters`);
        return v;
      };
      const num = (h: string, max: number, o: { min?: number; whole?: boolean } = {}) => {
        const v = text(h);
        const n = v === "" ? NaN : Number(v);
        const min = o.min ?? 0;
        if (!Number.isFinite(n) || n < min || n > max || (o.whole && !Number.isInteger(n))) {
          say(`${h} is "${v}", but must be a ${o.whole ? "whole " : ""}number from ${min} to ${max}`);
          return min;
        }
        return n;
      };
      return { say, text, num };
    });
  }
}

const twice = (names: string[]) => names.find((n, i) => names.indexOf(n) !== i);

export function fromText(s: Sheets, settings: Quarter): { quarter: Quarter | null; errors: string[] } {
  const errors: string[] = [];
  const teams: Team[] = new Reader("Teams", errors).rows(s.teams, TEAM_HEAD).map((r) => {
    const id = r.text("team", 60);
    if (!id) r.say("team has no name");
    return {
      id, engineers: r.num("engineers", 200, { whole: true }), live: r.num("live support", 200), smallest: r.num("smallest", 200, { whole: true }),
      finishedBefore: r.num("finished before", 1000, { min: 0.1 }), finishedWith: r.num("finished with agents", 1000, { min: 0.1 }),
      failedBefore: r.num("failed % before", 100), failedWith: r.num("failed % with agents", 100),
    };
  });

  const hours: Record<Desk, number> = { science: 0, clinical: 0, privacy: 0, regulatory: 0 };
  const seen = new Set<string>();
  for (const r of new Reader("Review desks", errors).rows(s.desks, ["desk", "hours a week"])) {
    const d = r.text("desk").toLowerCase() as Desk;
    if (!DESKS.includes(d)) { r.say(`desk "${d}" is not one of ${DESKS.join(", ")}`); continue; }
    if (seen.has(d)) r.say(`${d} is listed twice`);
    seen.add(d);
    hours[d] = r.num("hours a week", 2000);
  }
  if (seen.size) for (const d of DESKS) if (!seen.has(d)) errors.push(`Review desks: ${d} is missing.`);

  const launches: Launch[] = new Reader("Launches", errors).rows(s.launches, LAUNCH_HEAD).map((r) => {
    const name = r.text("launch", 60);
    if (!name) r.say("launch has no name");
    const team = r.text("team");
    if (teams.length && !teams.some((t) => t.id === team)) r.say(`team "${team}" is not in the Teams sheet`);
    const must = r.text("must ship").toLowerCase();
    if (!["yes", "no", ""].includes(must)) r.say(`must ship is "${must}", but must be yes or no`);
    const ruling = r.text("ruling").toLowerCase();
    if (!["", "wellness", "medical"].includes(ruling)) r.say(`ruling is "${ruling}", but must be empty, wellness or medical`);
    const betaCols = ["beta members", "beta helped", "control members", "control helped"];
    const given = betaCols.filter((c) => r.text(c) !== "").length;
    let beta: Launch["beta"] = null;
    if (given === 4) {
      const n = (c: string, min: number) => r.num(c, 1e9, { whole: true, min });
      beta = { members: n("beta members", 1), helped: n("beta helped", 0), controlMembers: n("control members", 1), controlHelped: n("control helped", 0) };
      if (beta.helped > beta.members) r.say("beta helped is more than beta members");
      if (beta.controlHelped > beta.controlMembers) r.say("control helped is more than control members");
    } else if (given) r.say("fill in all four beta columns, or none");
    return {
      id: name, name, team, must: must === "yes",
      healthWeeks: r.num("health weeks", 500), ordinaryWeeks: r.num("ordinary weeks", 500),
      review: { science: r.num("science hours", 5000), clinical: r.num("clinical hours", 5000), privacy: r.num("privacy hours", 5000), regulatory: r.num("regulatory hours", 5000) },
      needs: r.text("needs"), claim: r.text("wording"), narrowClaim: r.text("narrower wording"), narrowKeeps: r.num("narrower keeps %", 100),
      ruling: ruling as Launch["ruling"], outcome: r.text("outcome"), reach: r.num("reach", 1e9),
      plannedLift: r.num("planned lift", 100), worthLift: r.num("worth lift", 100), beta,
    };
  });

  const dupTeam = twice(teams.map((t) => t.id));
  if (dupTeam) errors.push(`Teams: "${dupTeam}" is listed twice.`);
  const dup = twice(launches.map((l) => l.id));
  if (dup) errors.push(`Launches: "${dup}" is listed twice.`);
  if (launches.length > MAX.launches) errors.push(`Launches: ${launches.length} rows. The planner takes ${MAX.launches}.`);
  if (teams.length > MAX.teams) errors.push(`Teams: ${teams.length} rows. The planner takes ${MAX.teams}.`);
  for (const l of launches) if (l.needs && !launches.some((x) => x.id === l.needs)) errors.push(`Launches: ${l.name} needs "${l.needs}", which is not in the list.`);
  for (const l of launches) {
    let at: Launch | undefined = l;
    for (let i = 0; at?.needs && i <= launches.length; i++) at = launches.find((x) => x.id === at!.needs);
    if (at?.needs) {
      errors.push(`Launches: ${l.name} is part of a circle of launches that need each other.`);
      break;
    }
  }
  return errors.length ? { quarter: null, errors } : { quarter: { ...settings, hours, teams, launches }, errors };
}
