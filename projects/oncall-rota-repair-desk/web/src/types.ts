export type Away = { from: string; to: string };
export type Engineer = {
  name: string; employment: "employee" | "contractor"; zone: string; canFix: string[]; learning: string[];
  readyFromWeek: Record<string, number>; window: string; maxWeeks: number; maxNightWeeks: number; hoursLimit: number;
  supportHours: number; projectHours: number; standbyPerWeek: number; hourlyRate: number; loadBefore: number;
  onCallWeekBefore: boolean; away: Away[];
};
export type AppCare = {
  name: string; client: string; stack: string; responseMinutes: number; dayCalls: number; nightCalls: number; hoursPerCall: number;
};
export type Pair = { primary: string | null; secondary: string | null };
export type RotaWeek = { day: Pair; night: Pair };
export type Plan = {
  start: string; weeks: number; deskZone: string; handoverTime: string; handoverZone: string; budget: number; lockedWeeks: number;
  team: Engineer[]; apps: AppCare[]; rota: RotaWeek[];
};
export type Seat = { week: number; band: number; role: number };
export type Finding = { code: string; title: string; detail: string; seats: Seat[]; holes: number };
export type PersonLoad = {
  name: string; weeks: number; nightWeeks: number; callHours: number; load: number; loadTotal: number;
  hoursUsed: number; hoursLimit: number; cost: number;
};
export type Cover = { week: number; band: number; app: string; state: "ok" | "late" | "nobody"; by: string | null };
export type Check = {
  findings: Finding[]; people: PersonLoad[]; cover: Cover[]; cost: number; budget: number; holes: number; emptySeats: number;
};
export type Change = { name: string; week: number; band: number; text: string };
export type Option = {
  goal: "LeastChange" | "Fairest" | "Cheapest"; rota: RotaWeek[]; check: Check; changes: Change[]; seatsChanged: number;
  heaviest: string; heaviestLoad: number; loadSpread: number; proven: boolean;
};
export type WayOut = {
  kind: string; label: string; why: string; oneOffCost: number; holesLeft: number; emptyLeft: number; onCallCost: number; plan: Plan;
};
export type Repair = { options: Option[]; waysOut: WayOut[] };
export type Candidate = { name: string; ok: boolean; current: boolean; problems: string[]; localHours: string };
export type Term = {
  responseMinutes: number; holes: number; extraHoles: number; emptySeats: number; cost: number; extraCost: number; broken: string[];
  waysOut: WayOut[]; plan: Plan;
};
export type NewClient = { holesToday: number; terms: Term[] };
export type Training = { name: string; app: string; hours: number; holesBefore: number; holesAfter: number; plan: Plan };
export type WeakPoints = { holesToday: number; losses: { name: string; holes: number; emptySeats: number; broken: string[] }[]; best: Training | null };
export type Absence = { name: string; from: string; to: string; quote: string; readBy: string; checks: string[] };
