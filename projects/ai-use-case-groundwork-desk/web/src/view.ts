import type { Plan, Slot, Status, Workbook } from "./types";

export const money = (n: number): string => `${n < 0 ? "-" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;

const STRICT: Record<Status, number> = { allowed: 0, approval: 1, not_mentioned: 2, prohibited: 3 };
export const looser = (mine: Status, read: Status): boolean => STRICT[mine] < STRICT[read];

export const nameOf = (wb: Workbook, id: string): string => wb.requests.find((r) => r.id === id)?.name ?? id;

const hire = (p: Plan) => p.levers.filter((l) => l.key.startsWith("role:") && l.net > 0).map((l) => l.name);

/** What moved between two plans, in sentences. Requests that exist in only one of them are not compared. */
export function changes(wb: Workbook, before: Plan, after: Plan): string[] {
  const out: string[] = [];
  for (const row of after.requests) {
    const old = before.requests.find((r) => r.id === row.id);
    if (!old) continue;
    const name = nameOf(wb, row.id);
    if (row.finish !== null && old.finish === null) out.push(`${name} can now be promised for week ${row.finish}.`);
    else if (row.finish === null && old.finish !== null) out.push(`${name} drops out. ${row.why}`);
    else if (row.finish !== null && old.finish !== null && row.finish !== old.finish) {
      const by = Math.abs(row.finish - old.finish);
      out.push(`${name} moves ${by} week${by === 1 ? "" : "s"} ${row.finish > old.finish ? "later" : "earlier"}, to week ${row.finish}.`);
    }
  }
  for (const g of after.in_progress) {
    const old = before.in_progress.find((x) => x.id === g.id);
    if (old?.needed && !g.needed) out.push(`${g.name}: no promise needs it any more.`);
    if (old && !old.needed && g.needed) out.push(`${g.name}: a promise now needs it.`);
  }
  for (const n of hire(after).filter((x) => !hire(before).includes(x))) out.push(`${n} would now pay for itself this year.`);
  for (const n of hire(before).filter((x) => !hire(after).includes(x))) out.push(`${n} would no longer pay for itself this year.`);
  const delta = after.value - before.value;
  if (delta) out.push(`Value by year end goes ${delta > 0 ? "up" : "down"} by ${money(Math.abs(delta))}.`);
  return out;
}

export interface Lane { label: string; slots: Slot[] }

export function lanes(p: Plan, wb: Workbook): Lane[] {
  const out: Lane[] = [];
  for (const t of wb.team) {
    for (let n = 1; n <= t.people; n++) {
      out.push({ label: t.people > 1 ? `${t.role} ${n}` : t.role, slots: p.schedule.filter((s) => s.role === t.role && s.person === n) });
    }
  }
  for (const w of p.schedule.filter((s) => s.kind === "wait" && s.end > s.start)) out.push({ label: "Signature", slots: [w] });
  return out;
}
