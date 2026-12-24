import { place } from "./place";
import { ORDER_WEIGHT, SALES_WEIGHT } from "./standards";
import { SLOTS, type DayResult, type Placed, type Reason, type Shift, type Standards, type Store, type Task, type WeekResult } from "./types";

const MEAL_FROM = 12; // a shift of six hours or more has an unpaid half-hour meal
const MAX_AT_ONCE = 3;

export const paidSlots = (s: { start: number; end: number }) => s.end - s.start - (s.end - s.start >= MEAL_FROM ? 1 : 0);
export const paidHours = (shifts: Shift[]) => shifts.reduce((h, s) => h + (s.people * paidSlots(s)) / 2, 0);

export function hoursOf(store: Store, day: number): { open: number; close: number } | null {
  return day === 6 ? store.sunday : { open: store.open, close: store.close };
}

/** People in the store in each half hour, after meals. */
export function onShift(shifts: Shift[], day: number, cover: number[]): number[] {
  const n: number[] = new Array(SLOTS).fill(0);
  const today = shifts.filter((s) => s.day === day);
  for (const s of today) for (let i = s.start; i < s.end; i++) n[i] += s.people;
  // A manager sends people to eat when the floor can spare them: each meal goes into the
  // half hour near the middle of the shift with the most people above selling cover.
  for (const s of today) {
    if (s.end - s.start < MEAL_FROM) continue;
    const middle = Math.floor((s.start + s.end) / 2);
    for (let p = 0; p < s.people; p++) {
      let at = middle;
      for (const i of [middle - 1, middle + 1, middle - 2, middle + 2, middle - 3]) if (n[i] - cover[i] > n[at] - cover[at]) at = i;
      n[at]--;
    }
  }
  return n;
}

export function sellingCover(store: Store, std: Standards, day: number): number[] {
  const cover: number[] = new Array(SLOTS).fill(0);
  const hours = hoursOf(store, day);
  if (!hours) return cover;
  const length = hours.close - hours.open;
  // Traffic builds until early afternoon, peaks, then eases off before closing.
  const weight = (s: number) => {
    const part = (s - hours.open + 0.5) / length;
    return part < 0.2 ? 0.5 : part < 0.45 ? 1 : part < 0.8 ? 1.4 : 0.8;
  };
  let sum = 0;
  for (let s = hours.open; s < hours.close; s++) sum += weight(s);
  for (let s = hours.open; s < hours.close; s++) {
    const visitors = (store.visitors * SALES_WEIGHT[day] * weight(s)) / sum;
    cover[s] = Math.max(std.minCover, Math.ceil(visitors / (std.visitorsPerAssociate / 2) - 1e-9));
  }
  return cover;
}

const halfHours = (minutes: number) => Math.ceil(minutes / 30 - 1e-9);

/** The day's work in the order in which it is protected when not everything fits. */
export function dayTasks(store: Store, std: Standards, day: number): Task[] {
  const hours = hoursOf(store, day);
  if (!hours) return [];
  const { open, close } = hours;
  const refill = (share: number) => halfHours(store.unitsSold * SALES_WEIGHT[day] * share * std.refillMin * store.stockroom);
  const delivery = store.deliveryDays[day] ? store.deliveryUnits : 0;
  const deliveryAt = Math.max(store.deliveryAt, store.access);
  const tasks: Task[] = [
    { id: "open", need: 2, from: Math.max(store.access, open - 2), to: open, atOnce: 2, reader: false },
    { id: "close", need: 2, from: close - 1, to: store.lastOut, atOnce: 2, reader: false },
    { id: "orders", need: halfHours(store.onlineOrders * ORDER_WEIGHT[day] * std.orderMin), from: store.access, to: Math.min(store.cutoff, close), atOnce: MAX_AT_ONCE, reader: false },
    { id: "count", need: store.countDays[day] ? halfHours((store.unitsOnHand / std.countUnitsPerHour) * 60) : 0, from: store.access, to: open, atOnce: store.readers, reader: true },
    { id: "receive", need: halfHours(delivery * std.receiveMin), from: deliveryAt, to: Math.min(deliveryAt + 8, close), atOnce: 2, reader: true },
    { id: "refillAm", need: refill(0.6), from: store.access, to: open + 2, atOnce: MAX_AT_ONCE, reader: false, after: "count" },
    { id: "refillPm", need: refill(0.4), from: Math.max(28, open), to: Math.min(36, close), atOnce: MAX_AT_ONCE, reader: false },
    { id: "putaway", need: halfHours(delivery * std.putawayMin), from: deliveryAt, to: close, atOnce: 2, reader: false, after: "receive" },
    { id: "tags", need: 1, from: Math.max(open, close - 6), to: close, atOnce: 1, reader: false },
  ];
  return tasks.filter((t) => t.need > 0);
}

export function runDay(store: Store, std: Standards, day: number, shifts: Shift[]): DayResult {
  const cover = sellingCover(store, std, day);
  const shift = onShift(shifts, day, cover);
  const free = shift.map((n, s) => Math.max(0, n - cover[s]));
  const tasks = place(dayTasks(store, std, day), free, store.readers);
  const placed = tasks.reduce((n, t) => n + t.placed, 0);
  return {
    closed: hoursOf(store, day) === null,
    onShift: shift,
    cover,
    coverShort: cover.reduce((n, c, s) => n + Math.max(0, c - shift[s]), 0),
    tasks,
    spare: free.reduce((a, b) => a + b, 0) - placed,
  };
}

/** Runs the same day again with one limit lifted at a time, and names the limit that decides. */
export function reasonFor(store: Store, std: Standards, day: number, shifts: Shift[], task: Placed): Reason {
  const cover = sellingCover(store, std, day);
  const now = onShift(shifts, day, cover).map((n, s) => Math.max(0, n - cover[s]));
  const plenty: number[] = new Array(SLOTS).fill(99);
  const fits = (people: number[], readers: number) => {
    const tasks = dayTasks({ ...store, readers }, std, day);
    const t = place(tasks, people, readers).find((x) => x.id === task.id);
    return !t || t.placed === t.need;
  };
  const people = fits(plenty, store.readers);
  const reader = fits(now, store.readers + 1);
  if (people || reader) return people && reader ? "either" : people ? "people" : "reader";
  if (fits(plenty, store.readers + 1)) return "both";
  return "window";
}

export function runWeek(store: Store, std: Standards, shifts: Shift[], day = (d: number) => runDay(store, std, d, shifts)): WeekResult {
  const days = Array.from({ length: 7 }, (_, d) => day(d));
  const short = (d: number, id: string) => {
    const t = days[d].tasks.find((x) => x.id === id);
    return t ? t.need - t.placed : 0;
  };
  const counted = days.map((r) => r.tasks.some((t) => t.id === "count" && t.placed === t.need));
  const accuracy = days.map((_, d) => 100 - store.drift * daysSinceCount(days, counted, d));

  let shortOrders = 0;
  let floor = 0;
  let unpicked = 0;
  let missedRefills = 0;
  let late = 0;
  let tags = 0;
  days.forEach((r, d) => {
    if (r.closed) return;
    const points = 100 - accuracy[d];
    const orders = store.onlineOrders * ORDER_WEIGHT[d];
    const dropped = Math.min(orders, (short(d, "orders") * 30) / std.orderMin);
    unpicked += dropped;
    shortOrders += Math.min(orders - dropped, (orders - dropped) * points * (std.shortPctPerPoint / 100));
    floor += store.unitsSold * SALES_WEIGHT[d] * std.marginPerUnit * Math.min(1, points * (std.salesLostPctPerPoint / 100));
    const perUnit = std.refillMin * store.stockroom;
    missedRefills += Math.min(store.unitsSold * SALES_WEIGHT[d], ((short(d, "refillAm") + short(d, "refillPm")) * 30) / perUnit);
    late += Math.min(store.deliveryUnits, (short(d, "receive") * 30) / std.receiveMin + (short(d, "putaway") * 30) / std.putawayMin);
    tags += short(d, "tags");
  });
  const loss = {
    accuracy: shortOrders * std.costPerShort + floor,
    orders: unpicked * std.costPerShort,
    refills: missedRefills * (std.refillLostPct / 100) * std.marginPerUnit,
    late: late * std.lateUnitCost,
    tags: tags * std.tagCheckCost,
    total: 0,
  };
  loss.total = loss.accuracy + loss.orders + loss.refills + loss.late + loss.tags;
  return {
    days,
    paidHours: paidHours(shifts),
    loss,
    shortOrders: shortOrders + unpicked,
    missedRefills,
    skippedCounts: days.reduce((n, _, d) => n + (short(d, "count") > 0 ? 1 : 0), 0),
    accuracy,
    hardShort: days.reduce((n, r, d) => n + r.coverShort + short(d, "open") + short(d, "close"), 0),
    brokenDays: days.flatMap((r, d) => (r.coverShort > 0 || r.tasks.some((t) => t.placed < t.need) ? [d] : [])),
  };
}

/** Trading days since the last finished count. The routine repeats, so Monday looks back to last week. */
function daysSinceCount(days: DayResult[], counted: boolean[], day: number): number {
  let n = 0;
  for (let back = 0; back < 7; back++) {
    const d = (day - back + 7) % 7;
    if (counted[d]) return n;
    if (!days[d].closed) n++;
  }
  return n;
}
