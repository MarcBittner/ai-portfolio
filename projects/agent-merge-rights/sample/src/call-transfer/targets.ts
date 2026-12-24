export interface Desk {
  name: string;
  number: string;
  skills: string[];
  openCalls: number;
  capacity: number;
  lastCallEndedAt: number;
}

export const WRAP_UP_MS = 15_000;

export function hasRoom(desk: Desk): boolean {
  return desk.openCalls < desk.capacity;
}

export function isRested(desk: Desk, now: number): boolean {
  return now - desk.lastCallEndedAt >= WRAP_UP_MS;
}

export function load(desk: Desk): number {
  if (desk.capacity === 0) return 1;
  return desk.openCalls / desk.capacity;
}

export function chooseDesk(desks: Desk[], skill: string, now: number): Desk | null {
  let best: Desk | null = null;
  for (const desk of desks) {
    if (!desk.skills.includes(skill)) continue;
    if (!hasRoom(desk) || !isRested(desk, now)) continue;
    if (best === null || load(desk) < load(best)) best = desk;
  }
  return best;
}

export function freeSlots(desks: Desk[], skill: string): number {
  let free = 0;
  for (const desk of desks) {
    if (desk.skills.includes(skill)) free += desk.capacity - desk.openCalls;
  }
  return free;
}
