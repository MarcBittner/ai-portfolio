import { compare, formatCents, isDone, isUndone } from './compare.js';
import { ALL_KINDS, KINDS, NoAnswer } from './types.js';
import type { Break, CaseResult, Click, Env, Flow, Frame, Kind, Point, PointType, Problem, Process, RunResult, Verdict, View, World } from './types.js';

const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;
const DOWN_TIME = 3 * DAY;
const LATE_BY = 2 * DAY;
const MAX_TURNS = 400;
const MAX_FAILURES = 20;
const MAX_VISITS = 14;
const DEFAULT_START = new Date('2027-03-01T15:00:00Z');

export interface Case {
  scenario: string;
  breaks: Break[];
}
export interface RunOptions {
  /** Keep the three columns at every step, not only at the end. */
  replay?: boolean;
  /** Answers a person gives after the run has settled. */
  answers?: string[];
}

const breakId = (b: Break) => `${b.point}: ${b.kind}${b.nth > 1 ? ` (time ${b.nth})` : ''}`;
export const caseId = (c: Case) => `${c.breaks.map(breakId).join(' + ') || 'no break'} [${c.scenario}]`;

export function parseCaseId(id: string): Case {
  const m = /^(.*) \[([^\]]+)\]$/.exec(id);
  if (!m) throw new Error(`Not a case: ${id}`);
  if (m[1] === 'no break') return { scenario: m[2]!, breaks: [] };
  const breaks = m[1]!.split(' + ').map((part): Break => {
    const p = /^(.+): (.+?)(?: \(time (\d+)\))?$/.exec(part);
    const kind = ALL_KINDS.find((k) => k === p?.[2]);
    if (!p || !kind) throw new Error(`Not a break: ${part}`);
    return { point: p[1]!, kind, nth: Number(p[3] ?? 1) };
  });
  return { scenario: m[2]!, breaks };
}

export const rowOf = (point: string) => point.split('/')[0]!;
export const stepOf = (point: string) => point.slice(point.indexOf('/') + 1);

const later = (a: Date, b: Date) => (a > b ? a : b);
const plus = (d: Date, ms: number) => new Date(d.getTime() + ms);

type Stop = { end: 'crashed' } | { end: 'paused' };
type End<T> = { end: 'done'; value: T } | { end: 'failed'; error: unknown } | Stop;
type Role = 'Worker' | 'Page' | 'Receiver';

interface QueuedMessage {
  name: string;
  about: string;
  at: Date;
  payload: unknown;
  tries: number;
  place: number;
}
interface Visit {
  click: Click;
  at: Date;
  visits: number;
  counts: boolean;
}

class Proc implements Process {
  private signal!: (s: Stop) => void;
  stopped!: Promise<Stop>;
  wake: (() => void) | null = null;
  body: Promise<End<unknown>> | null = null;

  constructor(
    readonly id: string,
    readonly role: Role,
    private readonly run: Run,
  ) {
    this.listen();
  }
  listen() {
    this.stopped = new Promise((resolve) => (this.signal = resolve));
  }
  now = () => this.run.now();
  note = (text: string) => this.run.mark(this.id, text);

  /** The process is over. Nothing after this line runs, not even a catch or a finally. */
  private die(): Promise<never> {
    this.signal({ end: 'crashed' });
    return new Promise<never>(() => {});
  }
  private pause(): Promise<void> {
    const woken = new Promise<void>((resolve) => (this.wake = resolve));
    this.signal({ end: 'paused' });
    return woken;
  }

  async call<T>(name: string, send: () => T | Promise<T>): Promise<T> {
    const { run, id } = this;
    const kind = run.reach('call', name);
    const step = stepOf(name);
    await run.frame(id, `${id} asks: ${step}`);
    if (kind === 'crash before the call') {
      await run.frame(id, `${id} dies before the request leaves`, true);
      return this.die();
    }
    if (kind === 'slow worker before the call') {
      await run.frame(id, `${id} stands still, just before the request leaves`, true);
      await this.pause();
      await run.frame(id, `${id} wakes up and goes on where it was`);
    }
    if (kind === 'request lost') {
      await run.frame(id, 'No answer. The request never arrived, but nobody here can know that', true);
      run.clock = plus(run.clock, 10 * SECOND);
      throw new NoAnswer(name);
    }
    let reply: T;
    try {
      reply = await send();
    } catch (error) {
      if (!(error instanceof NoAnswer)) await run.frame('Other side', `The other side says no: ${error instanceof Error ? error.message : String(error)}`);
      throw error;
    }
    await run.frame('Other side', `The other side answers: ${step}`);
    if (kind === 'crash after the call') {
      await run.frame(id, `${id} dies. The answer was never written down`, true);
      return this.die();
    }
    if (kind === 'restart after three days') {
      run.downUntil = plus(run.clock, DOWN_TIME);
      await run.frame(id, `${id} dies, and nothing of ours runs again for three days`, true);
      return this.die();
    }
    if (kind === 'slow worker after the call') {
      await run.frame(id, `${id} stands still, with the answer in its hand`, true);
      await this.pause();
      await run.frame(id, `${id} wakes up and goes on where it was`);
    }
    if (kind === 'reply lost') {
      await run.frame(id, 'The reply is lost on the way. The other side did the work', true);
      run.clock = plus(run.clock, 10 * SECOND);
      throw new NoAnswer(name);
    }
    return reply;
  }

  async saving(name: string): Promise<void> {
    if (this.run.reach('commit', name) === 'crash before the save') {
      await this.run.frame(this.id, `${this.id} dies before it saves: ${stepOf(name)}. The open transaction is rolled back`, true);
      return this.die();
    }
  }
  async saved(name: string): Promise<void> {
    await this.run.checkWords();
    await this.run.frame(this.id, `${this.id} saves: ${stepOf(name)}`, false, true);
    if (this.run.reached('commit', name) === 'crash after the save') {
      await this.run.frame(this.id, `${this.id} dies right after it saved`, true);
      return this.die();
    }
  }
  async commit<T>(name: string, save: () => T | Promise<T>): Promise<T> {
    await this.saving(name);
    const value = await save();
    await this.saved(name);
    return value;
  }
}

class Run implements Env {
  clock: Date;
  downUntil: Date;
  points: Point[] = [];
  frames: Frame[] = [];
  world!: World;
  private counts = new Map<string, number>();
  private fired = new Set<Break>();
  private messages: QueuedMessage[] = [];
  private held: QueuedMessage[] = [];
  private visits: Visit[] = [];
  private paused: Proc[] = [];
  private live = new Map<Role, Proc>();
  private born = new Map<Role, number>();
  private failures = 0;
  private sent = 0;
  private claims = new Map<string, string>();
  private problems: Problem[] = [];

  constructor(
    private readonly flow: Flow,
    private readonly which: Case,
    private readonly options: RunOptions,
  ) {
    this.clock = this.downUntil = flow.start ?? DEFAULT_START;
  }
  now = () => this.clock;
  get scenario() {
    return this.which.scenario;
  }

  /* ---- finding and firing break points ---- */

  private hit(type: PointType, name: string, nth: number, kinds?: Kind[]): Kind | null {
    const found = this.which.breaks.find((b) => b.point === name && b.nth === nth && !this.fired.has(b) && kindFits(type, b.kind) && (!kinds || kinds.includes(b.kind)));
    if (found) this.fired.add(found);
    return found?.kind ?? null;
  }
  reach(type: PointType, name: string, extra: Partial<Point> = {}): Kind | null {
    const nth = (this.counts.get(`${type} ${name}`) ?? 0) + 1;
    this.counts.set(`${type} ${name}`, nth);
    this.points.push({ type, name, nth, ...extra });
    return this.hit(type, name, nth, type === 'commit' ? ['crash before the save'] : undefined);
  }
  /** The second half of a commit point that `reach` already recorded. */
  reached(type: PointType, name: string): Kind | null {
    return this.hit(type, name, this.counts.get(`${type} ${name}`) ?? 1);
  }

  /* ---- the record of the run ---- */

  mark(who: string, text: string, broke = false, routine = false) {
    this.frames.push({ at: this.clock.toISOString(), who, text, broke, ...(routine ? { routine } : {}) });
  }
  async frame(who: string, text: string, broke = false, routine = false) {
    this.mark(who, text, broke, routine);
    if (this.options.replay) this.frames.at(-1)!.view = await this.world.view();
  }
  /** After every commit: may the page say what it says? */
  async checkWords() {
    const { told, theirs } = await (this.world.glance?.() ?? this.world.view());
    this.hearWords(told, theirs);
  }
  private hearWords(told: View['told'], theirs: View['theirs']) {
    if (!told.done || this.claims.get(told.done) === told.text) return;
    this.claims.set(told.done, told.text);
    if (!theirs.some((r) => r.reference === told.done && isDone(r.status))) {
      this.problems.push({ verdict: 'false "done"', says: `The page said "${told.text}" before their list did.`, about: [told.done] });
    }
  }

  /* ---- what the companies use ---- */

  send(message: { name: string; about: string; at: Date; payload: unknown }) {
    const m: QueuedMessage = { ...message, tries: 0, place: ++this.sent };
    const kind = this.reach('message', m.name, { about: m.about });
    const step = stepOf(m.name);
    if (kind === 'message never comes') {
      this.mark('Other side', `The message "${step}" will never arrive`, true);
      return;
    }
    if (kind === 'wrong order') {
      this.mark('Other side', `The message "${step}" will be overtaken by the next one`, true);
      this.held.push(m);
      return;
    }
    if (kind === 'message late') {
      this.mark('Other side', `The message "${step}" will be two days late`, true);
      m.at = plus(m.at, LATE_BY);
    }
    if (kind === 'message twice') {
      this.mark('Other side', `The message "${step}" will arrive twice`, true);
      this.messages.push({ ...m, at: plus(m.at, MINUTE) });
    }
    this.messages.push(m);
  }
  refusesLater(name: string): boolean {
    const yes = this.reach('outcome', name) === 'refused later';
    if (yes) this.mark('Other side', `Accepted for now. Later the other side will say: ${stepOf(name)}`, true);
    return yes;
  }

  /* ---- processes ---- */

  private process(role: Role): Proc {
    let p = this.live.get(role);
    if (!p) {
      const n = (this.born.get(role) ?? 0) + 1;
      this.born.set(role, n);
      p = new Proc(role === 'Worker' ? `Worker ${n}` : role === 'Page' ? 'The page' : 'The receiver', role, this);
      this.live.set(role, p);
      if (role === 'Worker' && n > 1) this.mark(p.id, `${p.id} starts. It knows only what is in the database`);
    }
    return p;
  }
  private async within<T>(p: Proc, body: (p: Process) => Promise<T>): Promise<End<T>> {
    const work: Promise<End<T>> = body(p).then(
      (value) => ({ end: 'done', value }),
      (error: unknown) => ({ end: 'failed', error }),
    );
    p.body = work;
    const end = await Promise.race([work, p.stopped]);
    if (end.end === 'crashed') await this.gone(p);
    if (end.end === 'paused') {
      this.paused.push(p);
      this.live.delete(p.role);
    }
    return end;
  }
  private async gone(p: Proc) {
    if (this.live.get(p.role) === p) this.live.delete(p.role);
    await this.world.drop?.(p);
  }
  private async wakeSlow() {
    for (const p of this.paused.splice(0)) {
      p.listen();
      p.wake?.();
      const end = await Promise.race([p.body!, p.stopped]);
      if (end.end === 'paused') this.paused.push(p);
      else await this.gone(p);
    }
  }

  /* ---- the loop ---- */

  private async work(): Promise<void> {
    const p = this.process('Worker');
    const end = await this.within(p, (w) => this.world.work(w));
    if (end.end === 'failed') {
      this.failures++;
      this.mark(p.id, `${p.id} stops on an error: ${end.error instanceof Error ? end.error.message.split('\n').at(-1) : String(end.error)}`);
      this.clock = plus(this.clock, SECOND);
    } else if (end.end === 'done') {
      this.failures = 0;
      if (end.value && this.paused.length) await this.wakeSlow();
    }
  }

  private async deliver(m: QueuedMessage) {
    const p = this.process('Receiver');
    await this.frame('Other side', `Message: ${stepOf(m.name)}`);
    const end = await this.within(p, async (r) => (await this.world.receive?.(r, m.payload)) !== false);
    const taken = end.end === 'done' && end.value;
    if (!taken && m.tries < 5) this.messages.push({ ...m, tries: m.tries + 1, at: plus(this.clock, end.end === 'crashed' ? 5 * MINUTE : HOUR) });
    if (!taken) return;
    const i = this.held.findIndex((h) => h.about === m.about && h.place < m.place);
    if (i >= 0) await this.deliver(this.held.splice(i, 1)[0]!);
  }

  private async visit(v: Visit) {
    const p = this.process('Page');
    const early = v.click.tooEarly && this.clock <= v.click.tooEarly;
    await this.frame('Student side', `Click: ${stepOf(v.click.name)}${early ? ' (too early)' : ''}`);
    const end = await this.within(p, async (page) => (await v.click.do(page)) !== false);
    if (!v.counts) return;
    if (end.end === 'crashed') this.visits.push({ ...v, at: plus(this.clock, MINUTE) });
    else if (end.end !== 'done' || !end.value) {
      if (v.visits < MAX_VISITS) this.visits.push({ ...v, visits: v.visits + 1, at: plus(this.clock, DAY) });
      else this.givenUp.push(v);
    }
  }
  private givenUp: Visit[] = [];

  private async settle() {
    const stopAt = this.frames.length + 4000;
    for (let turn = 0; turn < MAX_TURNS && this.failures < MAX_FAILURES && this.frames.length < stopAt; turn++) {
      const due = await this.world.due();
      const soonest = <T extends { at: Date }>(list: T[]) => list.reduce<T | null>((a, b) => (!a || b.at < a.at ? b : a), null);
      const message = soonest(this.messages);
      const visit = soonest(this.visits);
      const workAt = due && later(due, this.downUntil);
      // After a stop, messages and people come back a little later than the worker does.
      const messageAt = message && (message.at < this.downUntil ? plus(this.downUntil, 10 * MINUTE) : message.at);
      const visitAt = visit && (visit.at < this.downUntil ? plus(this.downUntil, HOUR) : visit.at);
      const next = Math.min(...[workAt, messageAt, visitAt].map((d) => d?.getTime() ?? Infinity));
      if (next === Infinity) {
        if (this.paused.length) await this.wakeSlow();
        else if (this.held.length) await this.deliver(this.held.shift()!);
        else return;
        continue;
      }
      this.clock = later(this.clock, new Date(next));
      if (workAt?.getTime() === next) await this.work();
      else if (message && messageAt?.getTime() === next) {
        this.messages.splice(this.messages.indexOf(message), 1);
        await this.deliver(message);
      } else if (visit) {
        this.visits.splice(this.visits.indexOf(visit), 1);
        await this.visit(visit);
      }
    }
    this.problems.push({ verdict: 'stuck', says: 'The run never comes to rest: it does the same thing again and again.' });
  }

  async go(): Promise<RunResult> {
    this.world = await this.flow.open(this);
    try {
      for (const click of this.world.clicks ?? []) {
        const kind = this.reach('click', click.name, { hasTooEarly: click.tooEarly !== undefined });
        const visit: Visit = { click, at: click.at, visits: 1, counts: true };
        this.visits.push(visit);
        if (kind === 'second click') {
          this.mark('Student side', `"${stepOf(click.name)}" will be clicked twice`, true);
          this.visits.push({ ...visit, at: plus(click.at, SECOND), counts: false });
        }
        if (kind === 'click too early' && click.tooEarly) {
          this.mark('Student side', `"${stepOf(click.name)}" will also be clicked too early`, true);
          this.visits.push({ ...visit, at: click.tooEarly, counts: false });
        }
      }
      await this.settle();
      for (const answer of this.options.answers ?? []) {
        const [key, action] = [answer.slice(0, answer.lastIndexOf('=')), answer.slice(answer.lastIndexOf('=') + 1)];
        const label = (await this.world.view()).questions.find((q) => q.key === key)?.actions.find((a) => a.id === action)?.label;
        await this.frame('Person', `A person answers: ${label ?? answer}`);
        const end = await this.within(this.process('Page'), (page) => this.world.answer!(page, answer));
        if (end.end === 'failed') throw end.error;
        for (const v of this.givenUp.splice(0)) this.visits.push({ ...v, visits: 1, at: plus(this.clock, DAY) });
        await this.settle();
      }
      const end = await this.world.view();
      const problems = await this.judge(end);
      await this.frame('End', problems.length ? 'The run is over, and it went wrong' : end.questions.length ? 'The run is over. One question waits for a person' : 'The run is over. Everything agrees');
      return {
        id: caseId(this.which),
        scenario: this.scenario,
        breaks: this.which.breaks,
        verdict: problems[0]?.verdict ?? (end.questions.length ? 'asks a person' : 'fine'),
        problems,
        reached: this.fired.size === this.which.breaks.length,
        points: this.withOvertaking(),
        frames: this.frames,
        end,
      };
    } finally {
      for (const p of this.paused) await this.world.drop?.(p);
      await this.world.close?.();
    }
  }
  private withOvertaking(): Point[] {
    const about = new Map<string, number>();
    this.points.forEach((p, i) => p.about && about.set(p.about, i));
    return this.points.map((p, i) => (p.about && about.get(p.about)! > i ? { ...p, overtakable: true } : p));
  }

  /* ---- what must hold ---- */

  private async judge(end: View): Promise<Problem[]> {
    this.hearWords(end.told, end.theirs);
    const problems = [...this.problems];
    const broken = new Set<string>();
    for (const [reference, text] of this.claims) {
      const rows = end.theirs.filter((r) => r.reference === reference);
      if (rows.some((r) => isDone(r.status))) continue;
      broken.add(reference);
      problems.push({ verdict: 'false "done"', says: `The page said "${text}", but their list says ${rows.at(-1)?.status ?? 'nothing'}.`, about: [reference] });
    }
    const standing = end.theirs.filter((r) => !isUndone(r.status));
    for (const reference of new Set(standing.map((r) => r.reference))) {
      const rows = standing.filter((r) => r.reference === reference);
      if (rows.length < 2) continue;
      const mine = end.ours.filter((r) => r.reference === reference && !isUndone(r.status));
      const sum = (list: typeof rows) => formatCents(list.reduce((n, r) => n + r.cents, 0));
      problems.push({
        verdict: 'twice',
        about: [reference],
        says: rows[0]!.cents ? `${reference}: their list shows ${sum(rows)}, our records show ${sum(mine)}.` : `${reference}: they have it ${rows.length} times, we know of ${mine.length}.`,
      });
    }
    for (const f of compare(end.ours, end.theirs).findings) {
      const about = [f.reference];
      const row = (f.there[0] ?? f.here[0])!;
      const what = `${f.reference}${row.cents ? ` (${formatCents(row.cents)})` : ''}`;
      if (f.outcome === 'only there') problems.push({ verdict: 'lost', says: `${what} is in their list but not in our records.`, about });
      if (f.outcome === 'only here') problems.push({ verdict: 'lost', says: `${what} is in our records but not in their list.`, about });
      if (f.outcome === 'different amount') problems.push({ verdict: 'lost', says: `${f.reference}: we say ${formatCents(f.here[0]!.cents)}, they say ${formatCents(row.cents)}.`, about });
      if (f.outcome === 'twice' && f.here.length) problems.push({ verdict: 'twice', says: `${what} is in our records once too often.`, about });
      if (f.outcome === 'different status' && !broken.has(f.reference)) problems.push({ verdict: 'lost', says: `${what}: we say ${f.here[0]!.status}, they say ${row.status}.`, about });
    }
    problems.push(...((await this.world.rules?.()) ?? []));
    if (!end.finished && !end.questions.length && !problems.some((p) => p.verdict === 'stuck')) {
      problems.push({ verdict: 'stuck', says: `Nothing more will happen, and nobody was asked. The page still says "${end.told.text}"` });
    }
    const weight: Verdict[] = ['twice', 'false "done"', 'lost', 'stuck'];
    return problems.sort((a, b) => weight.indexOf(a.verdict) - weight.indexOf(b.verdict));
  }
}

const kindFits = (type: PointType, kind: Kind) => kindsOf(type).includes(kind);
const kindsOf = (type: PointType): readonly Kind[] => KINDS[type];

/** A process that nobody breaks: what a flow gets in production. */
export const plainProcess = (id: string): Process => ({
  id,
  now: () => new Date(),
  call: async (_name, send) => send(),
  commit: async (_name, save) => save(),
  saving: async () => {},
  saved: async () => {},
  note: () => {},
});

export const breaksAt = (p: Point): Break[] =>
  kindsOf(p.type)
    .filter((k) => (k !== 'wrong order' || p.overtakable) && (k !== 'click too early' || p.hasTooEarly))
    .map((kind) => ({ point: p.name, nth: p.nth, kind }));

export const runCase = (flow: Flow, which: Case, options: RunOptions = {}): Promise<RunResult> => new Run(flow, which, options).go();
export const summary = ({ id, scenario, breaks, verdict, problems, reached }: RunResult): CaseResult => ({ id, scenario, breaks, verdict, problems, reached });
