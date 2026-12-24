import type { Answer, Choices, Plan, Status, Wanted, Work } from "./api";

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function day(iso: string): string {
  const d = new Date(`${iso}T00:00:00Z`);
  return `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}

export const hours = (h: number) => `${Math.round(h * 10) / 10} h`;
export const dollars = (n: number) => `$${Math.round(n).toLocaleString("en-US")}`;

export const STATUS: Record<Status, string> = {
  "on time": "On time", agreed: "New date agreed", moved: "Moves", late: "Late", nobody: "No room", stopped: "Stopped",
};
export const SET_BY: Record<Work["set_by"], string> = {
  incident: "Open incident", law: "Law or audit", contract: "Contract", us: "Our own",
};

const broken = (s: Status) => s === "late" || s === "nobody";

/** What a new answer did to the rest of the plan, the bad news first. */
export function changes(before: Plan, after: Plan): string[] {
  const was = new Map(before.work.map((w) => [w.id, w]));
  const bad: string[] = [], dates: string[] = [], hands: string[] = [];
  for (const w of after.work) {
    const old = was.get(w.id), name = `${w.college}, ${w.work}`;
    if (!old) { dates.push(`${name}: new in the plan, with ${w.person || "nobody"}.`); continue; }
    if (old.status !== w.status || (old.finish !== w.finish && broken(w.status))) {
      if (w.status === "late") bad.push(`${name}: misses ${day(w.due)}, done ${day(w.finish!)}.`);
      else if (w.status === "nobody") bad.push(`${name}: no room in these four weeks.`);
      else if (w.status === "moved") dates.push(`${name}: moves to ${day(w.by!)}.`);
      else if (w.status === "agreed") dates.push(`${name}: now due ${day(w.by!)}.`);
      else if (w.status === "stopped") dates.push(`${name}: stopped.`);
      else dates.push(`${name}: back on ${day(w.due)}.`);
    }
    if (old.person !== w.person && w.person && old.person) hands.push(`${name}: from ${old.person} to ${w.person}.`);
  }
  return [...bad, ...dates, ...hands];
}

export interface Given { label: string; without: Choices }

/** Every answer given so far, each with the choices that remain when it is taken back. */
export function given(choices: Choices, work: Work[]): Given[] {
  const items = new Map(work.map((w) => [w.id, w]));
  const drop = <T,>(o: Record<string, T>, key: string) =>
    Object.fromEntries(Object.entries(o).filter(([k]) => k !== key)) as Record<string, T>;
  const out: Given[] = [];
  for (const [id, a] of Object.entries(choices.dates)) {
    const w = items.get(id);
    if (!w) continue;
    const what = { keep: "date stays", agreed: "new date agreed", ask: "ask as a favour", stop: "stopped" }[a];
    out.push({ label: `${w.college}, ${w.work}: ${what}`, without: { ...choices, dates: drop(choices.dates, id) } });
  }
  for (const [id, p] of Object.entries(choices.people)) {
    const w = items.get(id);
    if (w) out.push({ label: `${w.college}, ${w.work}: ${p}`, without: { ...choices, people: drop(choices.people, id) } });
  }
  for (const [c, a] of Object.entries(choices.funding)) {
    out.push({ label: `${c}: more hours ${a === "yes" ? "approved" : "refused"}`,
               without: { ...choices, funding: drop(choices.funding, c) } });
  }
  if (choices.budget) out.push({ label: `Outside help up to ${dollars(choices.budget)}`, without: { ...choices, budget: 0 } });
  if (choices.extra_hours) {
    out.push({ label: `Up to ${choices.extra_hours} extra hours each a week`, without: { ...choices, extra_hours: 0 } });
  }
  return out;
}

/** The work table with the promised work as a new last row, in the column order and separator the table already uses. */
export function withPromise(table: string, wanted: Wanted, answer: Answer): string {
  const head = table.split(/\r?\n/, 1)[0];
  const separator = head.split("\t").length > head.split(",").length ? "\t" : ",";
  const cells: Record<string, string> = {
    id: answer.id, college: wanted.college, work: wanted.work, needs: wanted.needs, hours: String(wanted.hours),
    due: answer.date ?? wanted.by, "set by": "contract", risk: "medium",
  };
  const row = head.split(separator).map((name) => {
    const cell = cells[name.trim().replace(/^"|"$/g, "").toLowerCase()] ?? "";
    return /[",\t\n]/.test(cell) ? `"${cell.replace(/"/g, '""').replace(/\s+/g, " ")}"` : cell;
  });
  return `${table.trimEnd()}\n${row.join(separator)}\n`;
}
