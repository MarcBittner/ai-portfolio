import { ChangeDetectionStrategy, Component, ElementRef, computed, inject, signal } from '@angular/core';
import { Board, Detail, Fab, Note, Option, call } from './api';
import { ScoreChart, TraceChart } from './charts';
import { OwnScores } from './own-scores';
import { KINDS, Settings, choose, days, fresh, restore, typed } from './view';

const SAVED = 'rollout-desk';
const FIRST = 'corran';

@Component({
  selector: 'app-root',
  imports: [TraceChart, ScoreChart, OwnScores],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.html',
})
export class App {
  private host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private turn = 0;
  settings = signal<Settings>(restore(this.saved()));
  board = signal<Board | null>(null);
  detail = signal<Detail | null>(null);
  picked = signal(FIRST);
  error = signal('');
  wrong = signal('');
  busy = signal(false);
  note = signal<Note | null>(null);
  copied = signal('');
  writing = signal(false);
  kinds = KINDS;
  days = days;
  wrapEng = (n: number) => ({ eng: n });
  wrapDs = (n: number) => ({ ds: n });
  onNow = computed(() => this.count(f => f.now.decision === 'on'));
  onAfter = computed(() => this.count(f => f.after.decision === 'on'));
  planTicked = computed(() => {
    const b = this.board(), work = this.settings().work;
    return !!b && b.plan.work.length === work.length && b.plan.work.every(w => work.includes(w));
  });
  ticked = computed(() => this.board()?.items.filter(i => i.ticked) ?? []);

  constructor() {
    const fromAddress = () => {
      const id = location.hash.replace('#fab=', '') || FIRST;
      if (id === this.picked() && this.detail()) return;
      this.picked.set(id);
      this.load();
    };
    addEventListener('hashchange', fromAddress);
    fromAddress();
  }

  private saved() {
    try { return sessionStorage.getItem(SAVED); } catch { return null; }
  }

  private count(test: (f: Fab) => boolean) {
    return this.board()?.fabs.filter(test).length ?? 0;
  }

  /** Only the newest answer is shown, whatever order the answers arrive in. */
  async load() {
    const turn = ++this.turn, s = this.settings();
    this.busy.set(true);
    this.note.set(null);
    try {
      const board = await call<Board>('api/board', s);
      if (!board.fabs.some(f => f.id === this.picked())) this.picked.set(FIRST);
      const detail = await call<Detail>('api/fabs/' + this.picked(), s);
      if (turn !== this.turn) return;
      this.board.set(board);
      this.detail.set(detail);
      this.error.set('');
    } catch (e) {
      if (turn === this.turn) this.error.set((e as Error).message);
    } finally {
      if (turn === this.turn) this.busy.set(false);
    }
  }

  change(part: Partial<Settings>) {
    this.wrong.set('');
    this.settings.update(s => ({ ...s, ...part }));
    try { sessionStorage.setItem(SAVED, JSON.stringify(this.settings())); } catch { /* private window: keep it in memory */ }
    this.load();
  }

  /** Reads a number field. A wrong entry is named and the last good value is put back. */
  number(event: Event, max: number, name: string, use: (n: number) => Partial<Settings>, before: number) {
    const field = event.target as HTMLInputElement, n = typed(field.value, max);
    if (n === null) {
      const message = `${name} must be a number from 0 to ${max}. Your entry was not used.`;
      this.wrong.set(message);
      // It lies over the page, so it leaves by itself.
      setTimeout(() => { if (this.wrong() === message) this.wrong.set(''); }, 8000);
      field.value = String(before);
      return;
    }
    this.change(use(n));
  }

  cost(event: Event, kind: string, place: 0 | 1, name: string) {
    const costs = this.settings().costs, before = costs[kind][place];
    this.number(event, 200, name, n => {
      const pair: [number, number] = [...costs[kind]];
      pair[place] = n;
      return { costs: { ...costs, [kind]: pair } };
    }, before);
  }

  limit(event: Event, f: Fab) {
    this.number(event, 100, `False alarms accepted at ${f.name}`, n => ({ max_false: { ...this.settings().max_false, [f.id]: n } }), f.max);
  }

  promise(f: Fab) {
    const p = this.settings().promised;
    this.change({ promised: p.includes(f.id) ? p.filter(x => x !== f.id) : [...p, f.id] });
  }

  look(f: { id: string }) {
    if (f.id !== this.picked()) location.hash = 'fab=' + f.id;
    this.scrollTo('inside');
  }

  scrollTo(id: string) {
    this.host.querySelector('#' + id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  replayPlan() {
    this.change({ work: [...this.board()!.plan.work] });
  }

  untick(id: string) {
    this.change({ work: this.settings().work.filter(w => w !== id) });
  }

  use(o: Option, d: Detail) {
    const shared = d.options.some(x => x.work.includes('window'));
    this.change({ work: choose(this.settings().work, d.id, o.work, shared) });
  }

  reset() {
    try { sessionStorage.removeItem(SAVED); } catch { /* nothing was saved */ }
    this.wrong.set('');
    this.settings.set(fresh());
    this.picked.set(FIRST);
    history.replaceState(null, '', location.pathname);
    this.load();
  }

  async draft() {
    const turn = this.turn;
    this.busy.set(true);
    this.writing.set(true);
    try {
      const note = await call<Note>(`api/fabs/${this.picked()}/note`, this.settings());
      if (turn === this.turn) this.note.set(note);
      this.copied.set('');
    } catch (e) {
      this.error.set((e as Error).message);
    } finally {
      this.writing.set(false);
      if (turn === this.turn) this.busy.set(false);
    }
  }

  async copy() {
    try {
      await navigator.clipboard.writeText(this.note()!.text);
      this.copied.set('Copied.');
    } catch {
      this.copied.set('The browser did not allow copying. Select the text and copy it.');
    }
  }
}
