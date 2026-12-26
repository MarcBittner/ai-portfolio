import { HORIZON, INTERVIEW_WEEKS, NOTICE_WEEKS, type Commitment, type Plan, type Start } from "./model";
import { fewestSharedHours } from "./time";

export interface Forecast {
  id: string;
  due: number;
  /** Week in which the work ends, or null when it does not end before the horizon. */
  finish: number | null;
  /** The same work if a start counted as a full engineer on day one. */
  sheetFinish: number | null;
}

export interface Week {
  reports: number;
  room: number;
  newPeople: number;
  /** Seniors able to be a buddy that week, times the people each may take. */
  buddyRoom: number;
  /** Where the engineer-weeks go: heads less the next four is what the team can put into promised work. */
  heads: number;
  learning: number;
  buddying: number;
  interviews: number;
  upkeep: number;
}

export interface TeamRun {
  buddies: Record<string, string>;
  noBuddy: string[];
  overWeeks: number;
  weeks: Week[];
  forecasts: Forecast[];
}

interface Mentor {
  id: string;
  place: string;
  from: number;
  until: number;
}

const byWeek = (a: Start, b: Start) => a.week - b.week || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

export function mentorsOf(plan: Plan, team: string, starts: Start[]): Mentor[] {
  const found: Mentor[] = [];
  for (const p of plan.people)
    if (p.team === team && p.role === "engineer" && p.level === "senior") found.push({ id: p.id, place: p.place, from: 0, until: p.leaves ?? Infinity });
  for (const s of starts)
    if (s.team === team && s.role === "engineer" && s.level === "senior")
      found.push({ id: s.id, place: s.place, from: s.week + plan.rules.rampWeeks, until: Infinity });
  return found;
}

/** Patterns kept for a team with up to six kinds of buddy; fewer for more, since free buddies are then easier to find. */
const STATES = 400;
/** Work done by pairBuddies since the page's last reset of it, in seats looked at. */
export const effort = { seats: 0 };

/**
 * Pairs new people with buddies so that the fewest go without. Starts are taken in date order;
 * after each one, every distinct pattern of "who is busy until when" is kept with its best score.
 * With very many seniors only the best patterns are kept. Null when more than `most` would go without.
 */
export function pairBuddies(
  plan: Plan, team: string, starts: Start[], most = Infinity,
): { buddies: Record<string, string>; noBuddy: string[] } | null {
  const { buddyWeeks, perBuddy, sharedHours } = plan.rules;
  const kind = (m: Mentor) => `${m.place}|${m.from}|${m.until}`;
  const mentors = mentorsOf(plan, team, starts).sort((a, b) => (kind(a) < kind(b) ? -1 : kind(a) > kind(b) ? 1 : 0));
  const seats = mentors.flatMap((_, i) => Array.from({ length: perBuddy }, () => i));
  // Seats of the same kind are interchangeable; `firsts` marks where each kind begins.
  const firsts = seats.flatMap((m, i) => (i === 0 || kind(mentors[m]) !== kind(mentors[seats[i - 1]]) ? [i] : []));
  const limit = Math.max(10, Math.floor(STATES * Math.min(1, 6 / Math.max(1, firsts.length)) ** 3));
  const newcomers = starts.filter((s) => s.team === team && s.role === "engineer").sort(byWeek);
  type State = { free: number[]; missed: number; seat: number; before: State | null };
  const pattern = (free: number[]) =>
    firsts.length === free.length ? free.join() : firsts.map((from, i) => free.slice(from, firsts[i + 1]).sort((a, b) => a - b).join()).join(";");
  let states: State[] = [{ free: seats.map(() => 0), missed: 0, seat: -1, before: null }];
  for (const s of newcomers) {
    const fits = mentors.map(
      (m) =>
        m.id !== s.id && s.week >= m.from && s.week + buddyWeeks <= m.until &&
        fewestSharedHours(m.place, s.place, plan.monday, s.week, buddyWeeks) >= sharedHours,
    );
    const next = new Map<string, State>();
    const keep = (state: State) => {
      if (state.missed > most) return;
      const key = pattern(state.free);
      const old = next.get(key);
      if (old && old.missed <= state.missed) return;
      // Removed first, so that the order does not depend on patterns that `most` cuts off.
      next.delete(key);
      next.set(key, state);
    };
    effort.seats += states.length * seats.length;
    for (const before of states) {
      const free = before.free.map((f) => (f <= s.week ? 0 : f));
      firsts.forEach((from, i) => {
        for (let seat = from; seat < (firsts[i + 1] ?? seats.length); seat++) {
          if (free[seat] !== 0 || !fits[seats[seat]]) continue;
          const taken = free.slice();
          taken[seat] = s.week + buddyWeeks;
          keep({ free: taken, missed: before.missed, seat, before });
          break;
        }
      });
      keep({ free, missed: before.missed + 1, seat: -1, before });
    }
    states = [...next.values()].sort((a, b) => a.missed - b.missed);
    if (!states.length) return null;
    if (states.length > limit) states.length = limit;
  }
  const buddies: Record<string, string> = {};
  const noBuddy: string[] = [];
  let at: State | null = states[0];
  for (let i = newcomers.length - 1; i >= 0 && at; i--, at = at.before) {
    if (at.seat < 0) noBuddy.unshift(newcomers[i].id);
    else buddies[newcomers[i].id] = mentors[seats[at.seat]].id;
  }
  return { buddies, noBuddy };
}

/** Runs the team's weeks one by one with these starts. */
export function runTeam(plan: Plan, team: string, starts: Start[]): TeamRun {
  return runUnlessWorse(plan, team, starts, null)!;
}

/** The same, but gives up with null as soon as more people lack a buddy or a manager than in `now`. */
export function runUnlessWorse(plan: Plan, team: string, allStarts: Start[], now: TeamRun | null): TeamRun | null {
  const r = plan.rules;
  const starts = allStarts.filter((s) => s.team === team);
  const people = plan.people.filter((p) => p.team === team);
  const engineers = people.filter((p) => p.role === "engineer");
  const managers = people.filter((p) => p.role === "manager");
  const newEngineers = starts.filter((s) => s.role === "engineer");
  const newManagers = starts.filter((s) => s.role === "manager");
  const upkeep = plan.teams.find((t) => t.name === team)?.upkeep ?? 0;
  const pairs = pairBuddies(plan, team, starts, now?.noBuddy.length);
  if (!pairs) return null;
  const { buddies, noBuddy } = pairs;
  const mentors = mentorsOf(plan, team, starts);
  const work = plan.commitments.filter((c) => c.team === team).sort((a, b) => a.due - b.due || (a.id < b.id ? -1 : 1));

  const clearedFrom = new Map<string, number>();
  for (const p of engineers) clearedFrom.set(p.id, p.cleared ? 0 : Infinity);
  for (const s of newEngineers) clearedFrom.set(s.id, s.cleared ? s.week : s.week + r.clearanceWeeks);

  const real = ledger(work);
  const sheet = ledger(work);
  const weeks: Week[] = [];
  let overWeeks = 0;

  for (let t = 0; t < HORIZON; t++) {
    const pool = { cleared: 0, open: 0 };
    const give = (id: string, amount: number) => {
      if (t >= clearedFrom.get(id)!) pool.cleared += amount;
      else pool.open += amount;
    };
    let shared = upkeep;
    let reports = 0;
    let sheetHeads = 0;
    let newPeople = 0;
    let learning = 0;
    let interviews = 0;
    for (const p of engineers) {
      if (p.leaves !== null && t >= p.leaves) continue;
      give(p.id, 1);
      reports++;
      sheetHeads++;
    }
    for (const s of newEngineers) {
      const age = t - s.week;
      if (age < 0) continue;
      reports++;
      sheetHeads++;
      const buddy = buddies[s.id];
      const step = (buddy ? r.rampWeeks : r.rampWeeks * r.noBuddyStretch) / 4;
      const part = step > 0 ? Math.min(4, Math.floor(age / step)) / 4 : 1;
      give(s.id, part);
      learning += 1 - part;
      if (age < r.buddyWeeks) {
        newPeople++;
        if (buddy) give(buddy, -r.buddyShare);
        else shared += r.buddyShare;
      }
    }
    for (const s of starts) {
      const from = s.week - NOTICE_WEEKS - INTERVIEW_WEEKS;
      if (!s.signed && t >= from && t < from + INTERVIEW_WEEKS) interviews += r.interviewLoad / INTERVIEW_WEEKS;
    }
    shared += interviews;
    const total = pool.cleared + pool.open;
    const left = total > shared ? (total - shared) / total : 0;
    real.spend(t, pool.cleared * left, pool.open * left);
    sheet.spend(t, Math.max(0, sheetHeads - upkeep), 0);

    const seated =
      managers.filter((m) => m.leaves === null || t < m.leaves).length +
      newManagers.filter((s) => t >= s.week + r.managerSettles).length;
    const room = seated * r.reports;
    overWeeks += Math.max(0, reports - room);
    if (now && overWeeks > now.overWeeks) return null;
    const buddyRoom = mentors.filter((m) => t >= m.from && t < m.until).length * r.perBuddy;
    weeks.push({ reports, room, newPeople, buddyRoom, heads: sheetHeads, learning, buddying: newPeople * r.buddyShare, interviews, upkeep });
  }
  const forecasts = work.map((c, i) => ({ id: c.id, due: c.due, finish: real.finish[i], sheetFinish: sheet.finish[i] }));
  return { buddies, noBuddy, overWeeks, weeks, forecasts };
}

function ledger(work: Commitment[]) {
  const left = work.map((c) => c.effort);
  const finish: (number | null)[] = work.map(() => null);
  return {
    finish,
    spend(week: number, cleared: number, open: number) {
      work.forEach((c, i) => {
        if (finish[i] !== null) return;
        if (!c.cleared) {
          const used = Math.min(open, left[i]);
          open -= used;
          left[i] -= used;
        }
        const used = Math.min(cleared, left[i]);
        cleared -= used;
        left[i] -= used;
        if (left[i] < 1e-9) finish[i] = week;
      });
    },
  };
}

/** Weeks past the due week; Infinity when the work does not end. */
export const slip = (f: Forecast) => (f.finish === null ? Infinity : Math.max(0, f.finish - f.due));
