import type { Item, Patch, System, Workspace } from "./types";

const DAY = 86_400_000;
const at = (iso: string) => Date.parse(`${iso}T00:00:00Z`);

export const usd = (n: number) => `${n < 0 ? "−" : ""}$${Math.abs(Math.round(n)).toLocaleString("en-US")}`;
export const change = (n: number) => (n === 0 ? "same" : n > 0 ? `+${usd(n)}` : usd(n));
export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
export const days = (from: string, to: string) => Math.round((at(to) - at(from)) / DAY);
export const addDays = (iso: string, n: number) => new Date(at(iso) + n * DAY).toISOString().slice(0, 10);
export const monday = (iso: string) => addDays(iso, -((new Date(at(iso)).getUTCDay() + 6) % 7));

export function fmt(iso: string, year = true): string {
  return new Date(at(iso)).toLocaleDateString("en-GB", {
    day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}), timeZone: "UTC",
  });
}

export function applyPatch(ws: Workspace, patch: Patch): Workspace {
  return { ...ws, ...patch.set, systems: ws.systems.map((s) => ({ ...s, ...patch.systems?.[s.id] })) };
}

/** Removing a system must also remove every mention of it, or the plan would point at nothing. */
export function removeSystem(ws: Workspace, id: string): Workspace {
  return {
    ...ws,
    systems: ws.systems.filter((s) => s.id !== id).map((s) => ({ ...s, needs: s.needs.filter((n) => n !== id) })),
    protect: ws.protect.filter((p) => p !== id),
    decisions: Object.fromEntries(Object.entries(ws.decisions).filter(([, v]) => v !== id)),
  };
}

export function newSystem(ws: Workspace, name = "", people = 0, clinics = 0): System {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 30) || "system";
  let id = base;
  for (let n = 2; ws.systems.some((s) => s.id === id); n++) id = `${base}-${n}`;
  return {
    id, name, side: "B", function: "", annual_cost: 0, contract_end: addDays(ws.as_of, 365), notice_days: 30,
    term_months: 12, seats: people, clinics, mfa: false, patient_data: true, baa: false, records: 0,
    records_archived: 0, move_hours: 0, wait_days: 0, needs: [], repoint_hours: 0, status: "live", notice: "none",
    bridge_months: 0, repoint_early: false,
  };
}

/** The sign-in export knew this name but had no system for it; once added, its counts belong to the system. */
export function addSystem(ws: Workspace, s: System): Workspace {
  const log = ws.sign_ins;
  const known = log?.unlisted.find((u) => u.name.toLowerCase() === s.name.toLowerCase());
  return {
    ...ws, systems: [...ws.systems, s],
    sign_ins: log && known
      ? { ...log, unlisted: log.unlisted.filter((u) => u !== known), systems: { ...log.systems, [s.id]: known } }
      : log,
  };
}

export type Bar = { id: string; work: [number, number]; wait: [number, number]; end: number | null; notice: number | null };

/** Positions in weeks from the first Monday, one bar for each system in the order of work. */
export function timeline(asOf: string, order: string[], items: Record<string, Item>): { weeks: string[]; bars: Bar[] } {
  const start = monday(asOf);
  const week = (iso: string, after = 0) => (days(start, iso) + after) / 7;
  const last = Math.max(0, ...order.map((id) => week(items[id].off)));
  const count = Math.min(80, Math.max(8, Math.ceil(last) + 2));
  const inside = (w: number) => (w >= 0 && w <= count ? w : null);
  let from = week(asOf);
  const bars = order.map((id) => {
    const it = items[id];
    const done = Math.max(from, week(it.work_done, 1));
    const bar: Bar = {
      id, work: [it.hours ? from : done, done], wait: [done, Math.max(done, week(it.off, 1))],
      end: inside(week(it.contract_end, 1)), notice: inside(week(it.notice_by, 1)),
    };
    from = it.hours ? done : from;
    return bar;
  });
  return { weeks: Array.from({ length: count }, (_, n) => addDays(start, n * 7)), bars };
}
