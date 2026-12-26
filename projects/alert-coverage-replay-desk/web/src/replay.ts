import { DAY, SEVERITIES, offset, type Alert, type Desk, type Log, type Severity } from "./model";

/** Days replayed after the log ends, so that its last alerts get their turn. */
const TAIL = 4;

/** People free to take alerts in each minute of the log, plus the tail. */
export function headcount(desk: Desk, log: Log): Int16Array {
  const total = (log.days + TAIL) * DAY;
  const out = new Int16Array(total);
  const firstDay = new Date(log.start + "T00:00:00Z").getUTCDay();
  for (const site of desk.sites) {
    const ahead = offset(site.zone, desk.clocks);
    const here = new Int16Array(total);
    const add = (day: number, start: number, length: number, people: number) => {
      const from = day * DAY + start - ahead;
      for (let m = Math.max(0, from); m < Math.min(total, from + length); m++) here[m] += people;
    };
    const weekend = (day: number) => [0, 6].includes((((firstDay + day) % 7) + 7) % 7);
    for (let day = -2; day <= log.days + TAIL; day++) {
      for (const s of desk.shifts) if (s.site === site.name) add(day, s.start, s.length, weekend(day) ? s.weekend : s.weekday);
    }
    const onShift = here.slice();
    for (let day = -2; day <= log.days + TAIL; day++) {
      for (const w of desk.work) if (w.site === site.name && (w.weekend || !weekend(day))) add(day, w.start, w.length, -w.people);
    }
    for (let m = 0; m < total; m++) out[m] += Math.max(0, Math.min(here[m], onShift[m]));
  }
  return out;
}

export interface Replay {
  /** Minutes until an analyst opened each alert; -1 when the agent closed it. */
  waits: number[];
  count: Record<Severity, number>;
  late: Record<Severity, number>;
  closed: number;
  /** Real alerts among those the agent closed. */
  missed: number;
  byPeople: number;
  /** Minutes of the log with nobody on the queue. */
  empty: number;
  /** Minutes of analyst work in the log. */
  work: number;
  people: Int16Array;
}

export const agentMayClose = (a: Alert, rules: string[]) => a.agent === "harmless" && a.severity !== "critical" && rules.includes(a.rule);

/** Runs the log through the roster minute by minute: most severe first, then oldest, and work in hand is finished. */
export function replay(desk: Desk, log: Log): Replay {
  const { alerts } = log;
  const people = headcount(desk, log);
  const waits = new Array<number>(alerts.length).fill(-1);
  const zero = () => ({ critical: 0, high: 0, medium: 0, low: 0 });
  const count = zero(), late = zero();
  const queues: number[][] = [[], [], [], []];
  const heads = [0, 0, 0, 0];
  const done = new Int16Array(people.length + 2000);
  const verdicts = new Map<string, number>();
  let next = 0, busy = 0, waiting = 0, closed = 0, missed = 0, work = 0;
  for (let m = 0; m < people.length; m++) {
    busy -= done[m];
    while (next < alerts.length && alerts[next].at <= m) {
      const a = alerts[next];
      let toPerson = true;
      if (agentMayClose(a, desk.agentRules)) {
        const nth = (verdicts.get(a.rule) ?? 0) + 1;
        verdicts.set(a.rule, nth);
        toPerson = nth % desk.sample === 0;
      }
      if (toPerson) {
        queues[SEVERITIES.indexOf(a.severity)].push(next);
        waiting++;
        count[a.severity]++;
        work += a.minutes;
      } else {
        closed++;
        if (a.real) missed++;
      }
      next++;
    }
    while (waiting > 0 && busy < people[m]) {
      const q = queues.findIndex((x, i) => heads[i] < x.length);
      const i = queues[q][heads[q]++];
      waiting--;
      busy++;
      waits[i] = m - alerts[i].at;
      done[m + alerts[i].minutes]++;
      if (waits[i] > desk.limits[alerts[i].severity]) late[alerts[i].severity]++;
    }
    if (next === alerts.length && !waiting) break;
  }
  // Never opened, even in the days after the log.
  queues.forEach((q, k) => q.slice(heads[k]).forEach((i) => {
    waits[i] = people.length - alerts[i].at;
    late[SEVERITIES[k]]++;
  }));
  const empty = people.subarray(0, log.days * DAY).reduce((n, p) => n + (p === 0 ? 1 : 0), 0);
  return { waits, count, late, closed, missed, work, people, empty, byPeople: alerts.length - closed };
}

export const onTime = (r: Replay, s: Severity) => (r.count[s] ? 1 - r.late[s] / r.count[s] : 1);
export const meets = (r: Replay, d: Desk) => SEVERITIES.every((s) => onTime(r, s) >= d.target[s]);
