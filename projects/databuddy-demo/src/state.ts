import { eq } from "drizzle-orm";
import { orm, flagsT, dropAfter, writeBatch } from "./db.ts";
import { FLAG_KEY, HOUR, NOW0 } from "./model.ts";
import { generateHour, type FlagState } from "./gen.ts";

export const clock = { now: NOW0 };
export const MAX_ADVANCE = 48;

export function getFlag(): FlagState & { key: string; note: string } {
  const f = orm.select().from(flagsT).where(eq(flagsT.key, FLAG_KEY)).get()!;
  return { key: f.key, note: f.note, on: !!f.on, excludeDevices: f.excludeDevices ? f.excludeDevices.split(",") : [] };
}
export function setFlag(on: boolean, excludeDevices: string[]) {
  orm.update(flagsT).set({ on: on ? 1 : 0, excludeDevices: excludeDevices.join(",") }).where(eq(flagsT.key, FLAG_KEY)).run();
}
export function advance(hours: number): number {
  const room = NOW0 + MAX_ADVANCE * HOUR - clock.now;
  const n = Math.max(0, Math.min(hours, Math.floor(room / HOUR)));
  for (let i = 0; i < n; i++) {
    const rows = generateHour(clock.now, getFlag());
    rows.sort((a, b) => a.ts - b.ts);
    writeBatch(rows);
    clock.now += HOUR;
  }
  return n;
}
export function resetDemo() {
  dropAfter(NOW0);
  clock.now = NOW0;
  setFlag(true, []);
}
