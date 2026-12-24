import type { Forecast, Level, Move, Option, Outcome, Person, Slot, Task, Team } from "./types";

export const HORIZON = 130;
export const RUNS = 500;
export const LEARNER_FACTOR = 1.5;
export const PAIR_DAYS = 3;
export const MIN_HISTORY = 8;

/** A fixed number between 0 and 1 for a run and a task, so two plans are compared under the same luck. */
function luck(run: number, id: string): number {
  let h = 2166136261 ^ Math.imul(run + 1, 2654435761);
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 15), 2246822519); h = Math.imul(h ^ (h >>> 13), 3266489917);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

export const ratios = (t: Team) => t.history.filter((h) => h.estimate > 0 && h.actual > 0).map((h) => h.actual / h.estimate).sort((a, b) => a - b);

export const free = (p: Person, meetings: number) => Math.max(0, 1 - meetings - p.support);
const away = (p: Person, day: number) => day >= p.awayFrom && day < p.awayFrom + p.awayDays;

/** Longest chain of estimated days from a task to the end: the longer, the sooner it should start. */
function tails(tasks: Task[]): Map<string, number> {
  const next = new Map<string, Task[]>();
  for (const t of tasks) for (const n of t.needs) next.set(n, [...(next.get(n) ?? []), t]);
  const out = new Map<string, number>();
  const walk = (t: Task, seen: Set<string>): number => {
    const known = out.get(t.id);
    if (known !== undefined) return known;
    if (seen.has(t.id)) return 0;
    seen.add(t.id);
    const n = t.days + Math.max(0, ...(next.get(t.id) ?? []).map((x) => walk(x, seen)));
    out.set(t.id, n);
    return n;
  };
  tasks.forEach((t) => walk(t, new Set()));
  return out;
}

/** Plays the plan day by day: the most important ready task goes to the best person who is free. */
export function schedule(team: Team, ratio: (id: string) => number): Slot[] {
  const { tasks, meetings } = team, people = team.people;
  const rank = new Map(team.projects.map((p, i) => [p.id, i]));
  const tail = tails(tasks);
  const queue = [...tasks].sort((a, b) => rank.get(a.project)! - rank.get(b.project)! || tail.get(b.id)! - tail.get(a.id)! || (a.id < b.id ? -1 : 1));
  const ids = new Set(queue.map((t) => t.id));
  const pace = people.map((p) => free(p, meetings));
  const taught = new Map(queue.filter((t) => t.teach).map((t) => [`${t.teach!.learner}/${t.skill}`, t.id]));
  const end = new Map<string, number>();
  const busy: ({ slot: Slot; left: number; owns: boolean } | null)[] = people.map(() => null);
  const lastOf: (string | null)[] = people.map(() => null);
  const slots: Slot[] = [];
  let waiting = queue.map((t) => ({ t, needs: t.needs.filter((n) => ids.has(n)) }));

  const open = (i: number, day: number) => !busy[i] && !away(people[i], day) && pace[i] > 0;
  function levelOf(i: number, skill: string): Level | undefined {
    const level = people[i].skills[skill];
    const lesson = level === "learning" ? taught.get(`${people[i].name}/${skill}`) : undefined;
    return lesson && !end.has(lesson) ? undefined : level;
  }

  for (let day = 0; day < HORIZON && (waiting.length || busy.some(Boolean)); day++) {
    waiting = waiting.filter(({ t, needs }) => {
      if (needs.some((n) => !(end.get(n)! <= day))) return true;
      let best = -1, bestLevel: Level | undefined, helper = -1;
      if (t.teach) {
        best = people.findIndex((p) => p.name === t.teach!.teacher);
        helper = people.findIndex((p) => p.name === t.teach!.learner);
        if (best < 0 || helper < 0 || !open(best, day) || !open(helper, day)) return true;
      } else {
        people.forEach((p, i) => {
          if (!open(i, day)) return;
          const level = levelOf(i, t.skill);
          if (level && (best < 0 || (level !== bestLevel ? level === "can" : skillCount(p) < skillCount(people[best])))) { best = i; bestLevel = level; }
        });
        if (best < 0) return true;
      }
      const ready = Math.max(0, ...needs.map((n) => end.get(n)!));
      // Only work that ended after this task was ready held it up. Any other wait is leave.
      const held = [best, helper].map((i) => lastOf[i]).filter((x): x is string => !!x && end.get(x)! > ready).sort((a, b) => end.get(b)! - end.get(a)!)[0];
      const slot: Slot = {
        task: t.id, person: people[best].name, helper: helper < 0 ? null : people[helper].name, ready, start: day, end: HORIZON,
        after: needs.find((n) => ready > 0 && end.get(n) === ready) ?? null, waitedFor: held ?? null,
      };
      slots.push(slot);
      busy[best] = { slot, left: t.days * (t.teach ? 1 : ratio(t.id)) * (bestLevel === "learning" ? LEARNER_FACTOR : 1), owns: true };
      if (helper >= 0) busy[helper] = { slot, left: Infinity, owns: false };
      return false;
    });
    for (let i = 0; i < people.length; i++) {
      const b = busy[i];
      if (!b?.owns || away(people[i], day)) continue;
      b.left -= pace[i];
      if (b.left > 1e-9) continue;
      b.slot.end = day + 1;
      end.set(b.slot.task, day + 1);
      for (let j = 0; j < people.length; j++) if (busy[j]?.slot === b.slot) { lastOf[j] = b.slot.task; busy[j] = null; }
    }
  }
  return slots;
}

const skillCount = (p: Person) => Object.keys(p.skills).length;

/** The people whose work or queue the last task of a project sat behind. */
export function path(slots: Slot[], tasks: Task[], project: string): Slot[] {
  const byId = new Map(slots.map((s) => [s.task, s]));
  let at = tasks.filter((t) => t.project === project && !t.teach).map((t) => byId.get(t.id)).filter((s): s is Slot => !!s).sort((a, b) => b.end - a.end)[0];
  const out: Slot[] = [];
  while (at && !out.includes(at)) {
    out.push(at);
    const before: string | null = at.waitedFor ?? at.after;
    at = byId.get(before ?? "")!;
  }
  return out.reverse();
}

/** good: the wanted chance, which the date to offer has to reach. */
export function forecast(team: Team, good = 0.8, runs = RUNS): Forecast {
  const past = ratios(team);
  const ends: Record<string, number[]> = Object.fromEntries(team.projects.map((p) => [p.id, []]));
  const blame: Record<string, Map<string, number>> = Object.fromEntries(team.projects.map((p) => [p.id, new Map()]));
  for (let run = 0; run < runs; run++) {
    const slots = schedule(team, (id) => past[Math.floor(luck(run, id) * past.length)] ?? 1);
    const end = new Map(slots.map((s) => [s.task, s.end]));
    for (const p of team.projects) {
      ends[p.id].push(Math.max(0, ...team.tasks.filter((t) => t.project === p.id && !t.teach).map((t) => end.get(t.id) ?? HORIZON)));
      for (const name of new Set(path(slots, team.tasks, p.id).map((s) => s.person))) blame[p.id].set(name, (blame[p.id].get(name) ?? 0) + 1);
    }
  }
  const byProject: Record<string, Outcome> = {};
  for (const p of team.projects) {
    const sorted = [...ends[p.id]].sort((a, b) => a - b);
    const cut = (q: number) => sorted[Math.min(sorted.length - 1, Math.ceil(sorted.length * q) - 1)];
    byProject[p.id] = {
      chance: p.promised === null ? null : sorted.filter((d) => d < HORIZON && d <= p.promised!).length / runs, likely: cut(0.5), late: cut(0.85), offer: cut(good),
      blockers: [...blame[p.id]].map(([person, n]) => ({ person, runs: n })).sort((a, b) => b.runs - a.runs || (a.person < b.person ? -1 : 1)),
    };
  }
  const middle = schedule(team, () => past[Math.floor(past.length / 2)] ?? 1);
  const done = new Set(middle.filter((s) => s.end < HORIZON).map((s) => s.task));
  return { byProject, middle, stuck: team.tasks.filter((t) => !done.has(t.id)).map((t) => t.id) };
}

export const chanceOf = (f: Forecast, id: string) => f.byProject[id].chance ?? 1;

/** Each change a lead could make on Monday without hiring. */
export function moves(team: Team): Move[] {
  const out: Move[] = [];
  const add = (id: string, label: string, why: string, change: (t: Team) => void) => {
    const next = structuredClone(team);
    change(next);
    out.push({ id, label, why, team: next });
  };
  const nameOf = (id: string) => team.projects.find((p) => p.id === id)!.name;
  team.projects.forEach((p, i) => {
    const more = new Set(team.projects.slice(0, i).map((x) => x.id));
    const held = team.tasks.find((x) => more.has(x.project) && x.needs.some((n) => team.tasks.find((y) => y.id === n)!.project === p.id));
    const early = held && team.tasks.find((y) => y.project === p.id && held.needs.includes(y.id));
    if (i > 0) add(`first:${p.id}`, `Put "${p.name}" first`, `Free people take its tasks before those of the other projects.${held && early ? ` "${held.title}" in "${nameOf(held.project)}" waits for its "${early.title}".` : ""}`, (t) => { t.projects.unshift(...t.projects.splice(i, 1)); });
    if (team.projects.length > 1) add(`pause:${p.id}`, `Stop "${p.name}" for now`, p.promised === null ? "It has no promised date." : `Breaks the promise to: ${p.to || "whoever was told the date"}.`, (t) => {
      const needed = needs(t, (x) => x.project !== p.id);
      t.tasks = t.tasks.filter((x) => x.project !== p.id || needed.has(x.id));
      const home = t.projects.find((x) => x.id !== p.id)!.id;
      t.tasks.forEach((x) => { if (x.project === p.id) x.project = t.tasks.find((y) => y.needs.includes(x.id) && y.project !== p.id)?.project ?? home; });
      t.projects = t.projects.filter((x) => x.id !== p.id);
    });
  });
  const order = new Map(team.projects.map((p, i) => [p.id, i]));
  for (const t of team.tasks) {
    const user = team.tasks.filter((x) => x.needs.includes(t.id) && order.get(x.project)! < order.get(t.project)!).sort((a, b) => order.get(a.project)! - order.get(b.project)!)[0];
    if (user) add(`pull:${t.id}`, `Treat "${t.title}" as part of "${nameOf(user.project)}"`, `"${user.title}" cannot start without it, but it waits its turn in "${nameOf(t.project)}".`, (n) => { n.tasks.find((x) => x.id === t.id)!.project = user.project; });
    if (t.optional) add(`drop:${t.id}`, `Leave out "${t.title}"`, `Marked as optional in "${nameOf(t.project)}".`, (n) => {
      n.tasks = n.tasks.filter((x) => x.id !== t.id);
      n.tasks.forEach((x) => { if (x.needs.includes(t.id)) x.needs = [...new Set([...x.needs.filter((y) => y !== t.id), ...t.needs])]; });
    });
  }
  for (const from of team.people) {
    if (from.support <= 0) continue;
    for (const to of team.people) {
      if (to === from || to.skills[from.supportSkill] !== "can" || to.support + from.support > 0.5) continue;
      if (to.support > 0 && to.supportSkill !== from.supportSkill) continue;
      add(`support:${from.name}:${to.name}`, `Hand ${from.name}'s support work to ${to.name}`, `${Math.round(from.support * 100)}% of each day, in ${from.supportSkill}.`, (t) => {
        const a = t.people.find((p) => p.name === from.name)!, b = t.people.find((p) => p.name === to.name)!;
        b.support = Math.round((b.support + a.support) * 100) / 100; b.supportSkill = a.supportSkill; a.support = 0; a.supportSkill = "";
      });
    }
  }
  const wanted = new Set(team.tasks.map((t) => t.skill));
  for (const skill of wanted) {
    const holders = team.people.filter((p) => p.skills[skill] === "can");
    if (holders.length !== 1) continue;
    for (const p of team.people.filter((x) => !x.skills[skill] && x.role === holders[0].role)) {
      const id = `pair-${p.name}-${skill}`;
      if (team.tasks.some((t) => t.id === id)) continue;
      add(`pair:${p.name}:${skill}`, `Have ${p.name} learn ${skill} from ${holders[0].name}`,
        `${holders[0].name} is the only one who can do it. Costs both ${PAIR_DAYS} days of work first; after that ${p.name} takes half as long again as ${holders[0].name}.${p.goal === skill ? ` It is also what ${p.name} asked to learn.` : ""}`, (t) => {
          const me = t.people.find((x) => x.name === p.name)!, teacher = holders[0];
          me.skills[skill] = "learning";
          t.tasks.push({ id, project: t.projects[0].id, title: `${teacher.name} teaches ${p.name} ${skill}`, skill, days: PAIR_DAYS, needs: [], optional: false, teach: { teacher: teacher.name, learner: p.name } });
        });
    }
  }
  return out;
}

function needs(t: Team, from: (x: Task) => boolean): Set<string> {
  const byId = new Map(t.tasks.map((x) => [x.id, x]));
  const out = new Set<string>();
  const walk = (x: Task) => x.needs.forEach((n) => { const y = byId.get(n); if (y && !out.has(n)) { out.add(n); walk(y); } });
  t.tasks.filter(from).forEach(walk);
  return out;
}

/** Best first: most promises at or above the wanted chance, then the best weakest promise. */
export function rank(team: Team, good: number, runs = RUNS): Option[] {
  const promised = team.projects.filter((p) => p.promised !== null).map((p) => p.id);
  return moves(team).map((m) => {
    const f = forecast(m.team, good, runs);
    const chances = promised.map((id) => (f.byProject[id] ? chanceOf(f, id) : 0));
    return { ...m, forecast: f, safe: chances.filter((c) => c >= good).length, worst: Math.min(1, ...chances) };
  }).sort((a, b) => b.safe - a.safe || b.worst - a.worst || (a.id < b.id ? -1 : 1));
}

export function apply(team: Team, ids: string[]): { team: Team; labels: string[]; dropped: string[] } {
  const labels: string[] = [], dropped: string[] = [];
  let now = team;
  for (const id of ids) {
    const move = moves(now).find((m) => m.id === id);
    if (move) { now = move.team; labels.push(move.label); } else dropped.push(id);
  }
  return { team: now, labels, dropped };
}

/** Never says 0% or 100% unless each run agreed. */
export function percent(c: number): string {
  const n = Math.round(c * 100);
  return n === 0 && c > 0 ? "<1%" : n === 100 && c < 1 ? ">99%" : `${n}%`;
}

/** What gets worse from one plan to the next: 3 points of chance, or 2 days where nothing was promised. */
export function costs(team: Team, was: Forecast, now: Forecast): { project: string; text: string }[] {
  return team.projects.flatMap((p) => {
    const a = was.byProject[p.id], b = now.byProject[p.id];
    if (!a) return [];
    if (!b) return [{ project: p.name, text: p.promised === null ? "stops" : "stops, so this promise breaks" }];
    if (a.chance !== null && b.chance !== null) return b.chance <= a.chance - 0.03 ? [{ project: p.name, text: `chance falls from ${percent(a.chance)} to ${percent(b.chance)}` }] : [];
    if (b.likely >= HORIZON) return a.likely < HORIZON ? [{ project: p.name, text: "gets no end date" }] : [];
    return b.likely >= a.likely + 2 ? [{ project: p.name, text: `ends about ${b.likely - a.likely} working days later` }] : [];
  });
}

export function soloSkills(team: Team): { skill: string; person: string; tasks: number; days: number }[] {
  return [...new Set(team.tasks.map((t) => t.skill))].flatMap((skill) => {
    const who = team.people.filter((p) => p.skills[skill]);
    const work = team.tasks.filter((t) => t.skill === skill && !t.teach);
    return who.length === 1 && work.length ? [{ skill, person: who[0].name, tasks: work.length, days: work.reduce((n, t) => n + t.days, 0) }] : [];
  }).sort((a, b) => b.days - a.days);
}
