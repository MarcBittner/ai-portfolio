import type { Db } from "./db.ts";

export const SPRINT_DAYS = 10;
export const CURRENT_DAY = 5;

export interface Item {
  id: number;
  title: string;
  points: number;
  status: "todo" | "doing" | "done";
  done_day: number | null;
}

export interface Forecast {
  committed: number;
  done: number;
  remaining: number;
  daysLeft: number;
  velocity: number;
  projected: number;
  status: "on_track" | "at_risk";
  note: string;
}

export function forecast(items: Pick<Item, "points" | "status">[], day = CURRENT_DAY, length = SPRINT_DAYS): Forecast {
  const committed = items.reduce((a, i) => a + i.points, 0);
  const done = items.filter((i) => i.status === "done").reduce((a, i) => a + i.points, 0);
  const velocity = day > 0 ? done / day : 0;
  const daysLeft = length - day;
  const projected = Math.round((done + velocity * daysLeft) * 10) / 10;
  const remaining = committed - done;
  const atRisk = projected < committed;
  return {
    committed, done, remaining, daysLeft, velocity: Math.round(velocity * 100) / 100, projected,
    status: atRisk ? "at_risk" : "on_track",
    note: atRisk
      ? `At ${velocity.toFixed(1)} points a day the sprint lands ${projected} of ${committed}. Cut ${Math.ceil(committed - projected)} point(s) or swap scope now.`
      : `${remaining} point(s) left at ${velocity.toFixed(1)} a day: the commitment holds.`,
  };
}

export function listItems(db: Db): Item[] {
  return db.prepare("SELECT id, title, points, status, done_day FROM sprint_items ORDER BY id").all() as unknown as Item[];
}

export function setStatus(db: Db, id: number, status: Item["status"]): boolean {
  const r = db.prepare("UPDATE sprint_items SET status = ?, done_day = ? WHERE id = ?").run(status, status === "done" ? CURRENT_DAY : null, id);
  return r.changes > 0;
}

export function addItem(db: Db, title: string, points: number): number {
  return Number(db.prepare("INSERT INTO sprint_items(title, points, status) VALUES (?,?, 'todo')").run(title, points).lastInsertRowid);
}
